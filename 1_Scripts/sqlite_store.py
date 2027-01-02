"""SQLite adapter for the Phase 0 storage contract (PRD FR-10).

The database lives at ``2_Data\\sandwich.db`` by default (git-ignored) and every
business row carries ``restaurant_id``. Each method opens a short-lived
connection so persistence survives Streamlit reruns and process restarts.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, timezone
import json
import math
import os
import sqlite3
from typing import Any, Iterable, Iterator

import pandas as pd

import crm as crm_rules
from expenses import _spread_mode
from storage import DEFAULT_RESTAURANT_ID, DEFAULT_RESTAURANT_NAME, Storage

EXPENSE_COLUMNS: list[str] = [
    "id", "date", "category", "detail", "amount", "spread", "note",
]

_CUSTOMER_SELECT = """
    SELECT c.*,
           d.id AS discount_id,
           d.code AS discount_code,
           d.offer_label AS discount_label,
           d.discount_percent AS discount_percent,
           d.status AS discount_status,
           d.issued_at AS discount_issued_at,
           d.redeemed_at AS discount_redeemed_at,
           d.redeemed_by AS discount_redeemed_by
    FROM customers c
    LEFT JOIN discount_codes d
      ON d.id = (
          SELECT dc.id
          FROM discount_codes dc
          WHERE dc.restaurant_id = c.restaurant_id
            AND dc.customer_id = c.id
          ORDER BY dc.id DESC
          LIMIT 1
      )
"""


def _customer_dict(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["consent"] = bool(data.get("consent"))
    data["tags"] = crm_rules.tags_from_json(data.get("tags"))
    return data


def _discount_dict(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _iso_date(value: Any) -> str | None:
    """Convert a date-like value to ISO YYYY-MM-DD, preserving None."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    stamp = pd.Timestamp(value)
    if pd.isna(stamp):
        return None
    return stamp.date().isoformat()


def _optional_float(value: Any, *, field: str, allow_none: bool = True) -> float | None:
    if value is None:
        if allow_none:
            return None
        raise ValueError(f"{field} is required")
    try:
        if pd.isna(value):
            if allow_none:
                return None
            raise ValueError(f"{field} is required")
    except (TypeError, ValueError):
        pass
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if math.isnan(number) or math.isinf(number):
        if allow_none:
            return None
        raise ValueError(f"{field} must be a finite number")
    if number < 0:
        raise ValueError(f"{field} must be >= 0")
    return number


class SqliteStore(Storage):
    """Local SQLite implementation of :class:`storage.Storage`."""

    def __init__(
        self,
        db_path: str,
        restaurant_id: str = DEFAULT_RESTAURANT_ID,
        restaurant_name: str = DEFAULT_RESTAURANT_NAME,
        restaurant_slug: str | None = None,
    ) -> None:
        self.db_path = os.path.abspath(db_path)
        self.restaurant_id = restaurant_id
        parent = os.path.dirname(self.db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._init_schema()
        slug = crm_rules.slugify(restaurant_slug or restaurant_name)
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO restaurant (id, name, created_at, slug)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                       name = excluded.name,
                       slug = CASE
                           WHEN ? IS NOT NULL THEN excluded.slug
                           WHEN restaurant.slug IS NULL OR restaurant.slug = '' THEN excluded.slug
                           ELSE restaurant.slug
                       END""",
                (restaurant_id, restaurant_name, _now(), slug, restaurant_slug),
            )

    # ---- Connection / schema -------------------------------------------------

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS restaurant (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    slug TEXT
                );

                CREATE TABLE IF NOT EXISTS uploads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    restaurant_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    period_start TEXT,
                    period_end TEXT,
                    status TEXT NOT NULL DEFAULT 'active',
                    superseded_by INTEGER,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    restaurant_id TEXT NOT NULL,
                    upload_id INTEGER,
                    sale_date TEXT NOT NULL,
                    sale_time TEXT,
                    receipt INTEGER,
                    receipt_key TEXT NOT NULL,
                    payment TEXT,
                    item_no INTEGER,
                    item_name TEXT NOT NULL,
                    category TEXT,
                    dish TEXT,
                    size_code TEXT,
                    size_meaning TEXT,
                    qty REAL NOT NULL,
                    unit_price REAL NOT NULL,
                    line_total REAL NOT NULL,
                    hour INTEGER,
                    daypart TEXT,
                    FOREIGN KEY (upload_id) REFERENCES uploads(id)
                );

                CREATE TABLE IF NOT EXISTS menu_items (
                    restaurant_id TEXT NOT NULL,
                    item_name TEXT NOT NULL,
                    dish TEXT,
                    size_code TEXT,
                    category TEXT,
                    PRIMARY KEY (restaurant_id, item_name)
                );

                CREATE TABLE IF NOT EXISTS menu_costs (
                    restaurant_id TEXT NOT NULL,
                    item_name TEXT NOT NULL,
                    unit_cost REAL,
                    note TEXT,
                    updated_at TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1,
                    PRIMARY KEY (restaurant_id, item_name)
                );

                CREATE TABLE IF NOT EXISTS cost_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    restaurant_id TEXT NOT NULL,
                    item_name TEXT NOT NULL,
                    old_value REAL,
                    new_value REAL,
                    changed_at TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'edit'
                );

                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    restaurant_id TEXT NOT NULL,
                    expense_date TEXT,
                    category TEXT,
                    detail TEXT,
                    amount REAL,
                    spread TEXT NOT NULL DEFAULT 'day',
                    note TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS expense_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    restaurant_id TEXT NOT NULL,
                    expense_id INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    old_value TEXT,
                    new_value TEXT,
                    changed_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    restaurant_id TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT,
                    PRIMARY KEY (restaurant_id, key)
                );

                CREATE TABLE IF NOT EXISTS customers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    restaurant_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    phone_normalized TEXT NOT NULL,
                    email TEXT NOT NULL,
                    birthday TEXT,
                    consent INTEGER NOT NULL DEFAULT 1,
                    consent_at TEXT,
                    notes TEXT NOT NULL DEFAULT '',
                    tags TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE (restaurant_id, phone_normalized),
                    FOREIGN KEY (restaurant_id) REFERENCES restaurant(id)
                );

                CREATE TABLE IF NOT EXISTS discount_codes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    restaurant_id TEXT NOT NULL,
                    customer_id INTEGER NOT NULL,
                    code TEXT NOT NULL,
                    offer_label TEXT NOT NULL,
                    discount_percent REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'issued'
                        CHECK (status IN ('issued', 'redeemed', 'void')),
                    issued_at TEXT NOT NULL,
                    redeemed_at TEXT,
                    redeemed_by TEXT,
                    UNIQUE (restaurant_id, code),
                    FOREIGN KEY (restaurant_id) REFERENCES restaurant(id),
                    FOREIGN KEY (customer_id) REFERENCES customers(id)
                );

                CREATE TABLE IF NOT EXISTS customer_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    restaurant_id TEXT NOT NULL,
                    customer_id INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    old_value TEXT,
                    new_value TEXT,
                    changed_at TEXT NOT NULL,
                    FOREIGN KEY (restaurant_id) REFERENCES restaurant(id),
                    FOREIGN KEY (customer_id) REFERENCES customers(id)
                );

                CREATE TABLE IF NOT EXISTS message_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    restaurant_id TEXT NOT NULL,
                    customer_id INTEGER,
                    channel TEXT NOT NULL,
                    template_key TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    status TEXT NOT NULL
                        CHECK (status IN ('sent', 'failed', 'skipped')),
                    provider_id TEXT,
                    error TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (restaurant_id) REFERENCES restaurant(id),
                    FOREIGN KEY (customer_id) REFERENCES customers(id)
                );

                CREATE TABLE IF NOT EXISTS transaction_attributions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    restaurant_id TEXT NOT NULL,
                    customer_id INTEGER NOT NULL,
                    receipt_key TEXT NOT NULL,
                    receipt_no TEXT,
                    sale_date TEXT,
                    receipt_total REAL,
                    method TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'matched'
                        CHECK (status IN ('matched', 'unmatched', 'reversed')),
                    note TEXT NOT NULL DEFAULT '',
                    attributed_by TEXT NOT NULL DEFAULT '',
                    attributed_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (restaurant_id) REFERENCES restaurant(id),
                    FOREIGN KEY (customer_id) REFERENCES customers(id)
                );

                CREATE INDEX IF NOT EXISTS idx_menu_costs_restaurant
                    ON menu_costs (restaurant_id);
                CREATE INDEX IF NOT EXISTS idx_cost_history_item
                    ON cost_history (restaurant_id, item_name);
                CREATE INDEX IF NOT EXISTS idx_expenses_restaurant
                    ON expenses (restaurant_id);
                CREATE INDEX IF NOT EXISTS idx_customers_restaurant
                    ON customers (restaurant_id);
                CREATE INDEX IF NOT EXISTS idx_discount_codes_restaurant
                    ON discount_codes (restaurant_id, customer_id);
                CREATE INDEX IF NOT EXISTS idx_customer_history_restaurant
                    ON customer_history (restaurant_id, customer_id);
                CREATE INDEX IF NOT EXISTS idx_message_log_restaurant
                    ON message_log (restaurant_id, id);
                CREATE INDEX IF NOT EXISTS idx_tx_attr_restaurant
                    ON transaction_attributions (restaurant_id, status, attributed_at);
                CREATE INDEX IF NOT EXISTS idx_tx_attr_customer
                    ON transaction_attributions (restaurant_id, customer_id, status);
                CREATE UNIQUE INDEX IF NOT EXISTS idx_tx_attr_active_receipt
                    ON transaction_attributions (restaurant_id, receipt_key)
                    WHERE status = 'matched';
                """
            )
            # Lightweight migration for databases created before the CRM layer.
            restaurant_cols = {
                row["name"] for row in conn.execute("PRAGMA table_info(restaurant)").fetchall()
            }
            if "slug" not in restaurant_cols:
                conn.execute("ALTER TABLE restaurant ADD COLUMN slug TEXT")
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_restaurant_slug ON restaurant (slug)"
            )

    # ---- Cost book -----------------------------------------------------------

    def get_cost_map(self) -> dict[str, float]:
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT item_name, unit_cost FROM menu_costs
                   WHERE restaurant_id = ? AND unit_cost IS NOT NULL""",
                (self.restaurant_id,),
            ).fetchall()
        return {str(row["item_name"]): float(row["unit_cost"]) for row in rows}

    def list_costs(self) -> pd.DataFrame:
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT c.item_name,
                          COALESCE(i.dish, '') AS dish,
                          COALESCE(i.size_code, '') AS size_code,
                          COALESCE(i.category, '') AS category,
                          c.unit_cost,
                          COALESCE(c.note, '') AS note,
                          c.updated_at,
                          c.version
                   FROM menu_costs c
                   LEFT JOIN menu_items i
                     ON i.restaurant_id = c.restaurant_id
                    AND i.item_name = c.item_name
                   WHERE c.restaurant_id = ?
                   ORDER BY c.item_name""",
                (self.restaurant_id,),
            ).fetchall()
        columns = [
            "item_name", "dish", "size_code", "category",
            "unit_cost", "note", "updated_at", "version",
        ]
        data = [dict(row) for row in rows]
        if not data:
            return pd.DataFrame(columns=columns)
        return pd.DataFrame(data, columns=columns)

    def _ensure_item_conn(self, conn: sqlite3.Connection, item_name: str, meta: dict[str, Any] | None = None) -> None:
        meta = meta or {}
        now = _now()
        conn.execute(
            """INSERT OR IGNORE INTO menu_items
               (restaurant_id, item_name, dish, size_code, category)
               VALUES (?, ?, ?, ?, ?)""",
            (
                self.restaurant_id,
                item_name,
                meta.get("dish"),
                meta.get("size_code"),
                meta.get("category"),
            ),
        )
        if any(meta.get(k) not in (None, "") for k in ("dish", "size_code", "category")):
            conn.execute(
                """UPDATE menu_items
                   SET dish = COALESCE(NULLIF(?, ''), dish),
                       size_code = COALESCE(NULLIF(?, ''), size_code),
                       category = COALESCE(NULLIF(?, ''), category)
                   WHERE restaurant_id = ? AND item_name = ?""",
                (
                    meta.get("dish") or "",
                    meta.get("size_code") or "",
                    meta.get("category") or "",
                    self.restaurant_id,
                    item_name,
                ),
            )
        conn.execute(
            """INSERT OR IGNORE INTO menu_costs
               (restaurant_id, item_name, unit_cost, note, updated_at, version)
               VALUES (?, ?, NULL, ?, ?, 1)""",
            (self.restaurant_id, item_name, meta.get("note", ""), now),
        )

    def ensure_menu_items(self, items: pd.DataFrame | Iterable[dict[str, Any]]) -> int:
        records: list[dict[str, Any]]
        if isinstance(items, pd.DataFrame):
            records = items.to_dict("records")
        else:
            records = [dict(item) for item in items]
        inserted = 0
        with self._connect() as conn:
            existing = {
                str(r["item_name"])
                for r in conn.execute(
                    "SELECT item_name FROM menu_items WHERE restaurant_id = ?",
                    (self.restaurant_id,),
                ).fetchall()
            }
            for record in records:
                item_name = str(record.get("item_name") or "").strip()
                if not item_name:
                    continue
                if item_name not in existing:
                    inserted += 1
                meta = {
                    "dish": record.get("dish"),
                    "size_code": record.get("size_code"),
                    "category": record.get("category"),
                    "note": record.get("note", ""),
                }
                self._ensure_item_conn(conn, item_name, meta)
        return inserted

    def _record_cost_change(
        self,
        conn: sqlite3.Connection,
        item_name: str,
        old_value: float | None,
        new_value: float | None,
        source: str,
    ) -> None:
        conn.execute(
            """INSERT INTO cost_history
               (restaurant_id, item_name, old_value, new_value, changed_at, source)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (self.restaurant_id, item_name, old_value, new_value, _now(), source),
        )

    def _set_cost_conn(
        self,
        conn: sqlite3.Connection,
        item_name: str,
        unit_cost: float | None,
        source: str,
        note: str | None,
    ) -> dict[str, Any] | None:
        name = str(item_name).strip()
        if not name:
            raise ValueError("item_name is required")
        value = _optional_float(unit_cost, field="unit_cost", allow_none=True)
        self._ensure_item_conn(conn, name)
        row = conn.execute(
            """SELECT unit_cost, note, version FROM menu_costs
               WHERE restaurant_id = ? AND item_name = ?""",
            (self.restaurant_id, name),
        ).fetchone()
        old = None if row is None or row["unit_cost"] is None else float(row["unit_cost"])
        old_note = "" if row is None or row["note"] is None else str(row["note"])
        if old == value and (note is None or note == old_note):
            return None
        new_note = old_note if note is None else str(note)
        now = _now()
        conn.execute(
            """UPDATE menu_costs
               SET unit_cost = ?, note = ?, updated_at = ?, version = version + 1
               WHERE restaurant_id = ? AND item_name = ?""",
            (value, new_note, now, self.restaurant_id, name),
        )
        if old != value:
            self._record_cost_change(conn, name, old, value, source)
        return {
            "item_name": name,
            "old_value": old,
            "new_value": value,
            "note": new_note,
            "changed": old != value,
        }

    def set_cost(
        self,
        item_name: str,
        unit_cost: float | None,
        *,
        source: str = "edit",
        note: str | None = None,
    ) -> dict[str, Any]:
        with self._connect() as conn:
            result = self._set_cost_conn(conn, item_name, unit_cost, source, note)
        return result or {
            "item_name": str(item_name).strip(),
            "old_value": _optional_float(unit_cost, field="unit_cost"),
            "new_value": _optional_float(unit_cost, field="unit_cost"),
            "note": note or "",
            "changed": False,
        }

    def set_costs(
        self,
        updates: dict[str, float | None],
        *,
        source: str = "edit",
    ) -> list[dict[str, Any]]:
        changed: list[dict[str, Any]] = []
        with self._connect() as conn:
            for item_name, unit_cost in updates.items():
                result = self._set_cost_conn(conn, item_name, unit_cost, source, None)
                if result is not None and result["changed"]:
                    changed.append(result)
        return changed

    def cost_history(self, item_name: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if item_name is None:
                rows = conn.execute(
                    """SELECT id, restaurant_id, item_name, old_value, new_value,
                              changed_at, source
                       FROM cost_history
                       WHERE restaurant_id = ?
                       ORDER BY id""",
                    (self.restaurant_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT id, restaurant_id, item_name, old_value, new_value,
                              changed_at, source
                       FROM cost_history
                       WHERE restaurant_id = ? AND item_name = ?
                       ORDER BY id""",
                    (self.restaurant_id, str(item_name).strip()),
                ).fetchall()
        return [dict(row) for row in rows]

    # ---- Expenses ------------------------------------------------------------

    def seed_expenses(self, expenses_df: pd.DataFrame | None) -> int:
        if expenses_df is None or expenses_df.empty:
            return 0
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT COUNT(*) AS n FROM expenses WHERE restaurant_id = ?",
                (self.restaurant_id,),
            ).fetchone()["n"]
            if existing:
                return 0
            now = _now()
            inserted = 0
            for _, row in expenses_df.iterrows():
                raw_amount = row.get("amount")
                try:
                    amount = None if pd.isna(raw_amount) else float(raw_amount)
                except (TypeError, ValueError):
                    amount = None
                conn.execute(
                    """INSERT INTO expenses
                       (restaurant_id, expense_date, category, detail, amount,
                        spread, note, created_at, updated_at, version)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                    (
                        self.restaurant_id,
                        _iso_date(row.get("date")),
                        row.get("category"),
                        row.get("detail"),
                        amount,
                        _spread_mode(row.get("spread")),
                        "" if pd.isna(row.get("note", "")) else str(row.get("note", "")),
                        now,
                        now,
                    ),
                )
                inserted += 1
        return inserted

    def _expense_rows(self, conn: sqlite3.Connection) -> list[sqlite3.Row]:
        return conn.execute(
            """SELECT id, expense_date AS date, category, detail, amount, spread, note
               FROM expenses
               WHERE restaurant_id = ?
               ORDER BY expense_date, id""",
            (self.restaurant_id,),
        ).fetchall()

    def list_expenses(self) -> pd.DataFrame:
        with self._connect() as conn:
            rows = self._expense_rows(conn)
        if not rows:
            return pd.DataFrame(columns=EXPENSE_COLUMNS)
        records = []
        for row in rows:
            item = dict(row)
            if item.get("date"):
                item["date"] = pd.Timestamp(item["date"])
            else:
                item["date"] = pd.NaT
            records.append(item)
        return pd.DataFrame(records, columns=EXPENSE_COLUMNS)

    def _expense_snapshot(self, conn: sqlite3.Connection, expense_id: int) -> dict[str, Any] | None:
        row = conn.execute(
            """SELECT id, expense_date AS date, category, detail, amount, spread, note
               FROM expenses WHERE restaurant_id = ? AND id = ?""",
            (self.restaurant_id, int(expense_id)),
        ).fetchone()
        return dict(row) if row is not None else None

    def _record_expense_history(
        self,
        conn: sqlite3.Connection,
        expense_id: int,
        action: str,
        old_value: dict[str, Any] | None,
        new_value: dict[str, Any] | None,
    ) -> None:
        def encode(value: dict[str, Any] | None) -> str | None:
            return None if value is None else json.dumps(value, default=str, sort_keys=True)

        conn.execute(
            """INSERT INTO expense_history
               (restaurant_id, expense_id, action, old_value, new_value, changed_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                self.restaurant_id,
                int(expense_id),
                action,
                encode(old_value),
                encode(new_value),
                _now(),
            ),
        )

    def add_expense(
        self,
        expense_date: date | pd.Timestamp | str,
        category: str,
        detail: str,
        amount: float,
        spread: str = "day",
        note: str = "",
    ) -> int:
        iso = _iso_date(expense_date)
        if iso is None:
            raise ValueError("date is required")
        value = _optional_float(amount, field="amount", allow_none=False)
        if value == 0:
            raise ValueError("amount must be greater than 0")
        now = _now()
        with self._connect() as conn:
            cursor = conn.execute(
                """INSERT INTO expenses
                   (restaurant_id, expense_date, category, detail, amount,
                    spread, note, created_at, updated_at, version)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (
                    self.restaurant_id,
                    iso,
                    category,
                    detail,
                    value,
                    _spread_mode(spread),
                    note or "",
                    now,
                    now,
                ),
            )
            expense_id = int(cursor.lastrowid)
            self._record_expense_history(
                conn, expense_id, "add", None, self._expense_snapshot(conn, expense_id)
            )
        return expense_id

    def update_expense(self, expense_id: int, **fields: Any) -> dict[str, Any]:
        allowed = {"date", "category", "detail", "amount", "spread", "note"}
        unknown = set(fields) - allowed
        if unknown:
            raise ValueError(f"Unknown expense field(s): {sorted(unknown)}")
        with self._connect() as conn:
            old = self._expense_snapshot(conn, expense_id)
            if old is None:
                raise KeyError(f"expense {expense_id} not found")
            updated = dict(old)
            if "date" in fields:
                iso = _iso_date(fields["date"])
                if iso is None:
                    raise ValueError("date is required")
                updated["date"] = iso
            if "amount" in fields:
                value = _optional_float(fields["amount"], field="amount", allow_none=False)
                if value == 0:
                    raise ValueError("amount must be greater than 0")
                updated["amount"] = value
            if "spread" in fields:
                updated["spread"] = _spread_mode(fields["spread"])
            for key in ("category", "detail", "note"):
                if key in fields:
                    updated[key] = fields[key] or ""
            conn.execute(
                """UPDATE expenses
                   SET expense_date = ?, category = ?, detail = ?, amount = ?,
                       spread = ?, note = ?, updated_at = ?, version = version + 1
                   WHERE restaurant_id = ? AND id = ?""",
                (
                    updated["date"],
                    updated["category"],
                    updated["detail"],
                    updated["amount"],
                    updated["spread"],
                    updated["note"],
                    _now(),
                    self.restaurant_id,
                    int(expense_id),
                ),
            )
            new = self._expense_snapshot(conn, expense_id)
            self._record_expense_history(conn, expense_id, "update", old, new)
        assert new is not None
        return new

    def delete_expense(self, expense_id: int) -> bool:
        with self._connect() as conn:
            old = self._expense_snapshot(conn, expense_id)
            if old is None:
                return False
            conn.execute(
                "DELETE FROM expenses WHERE restaurant_id = ? AND id = ?",
                (self.restaurant_id, int(expense_id)),
            )
            self._record_expense_history(conn, expense_id, "delete", old, None)
        return True

    def expense_history(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT id, restaurant_id, expense_id, action, old_value,
                          new_value, changed_at
                   FROM expense_history WHERE restaurant_id = ? ORDER BY id""",
                (self.restaurant_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    # ---- Uploads / settings --------------------------------------------------

    def record_upload(
        self,
        name: str,
        sha256: str,
        period_start: date | pd.Timestamp | str | None,
        period_end: date | pd.Timestamp | str | None,
    ) -> int:
        start, end = _iso_date(period_start), _iso_date(period_end)
        with self._connect() as conn:
            superseded: list[sqlite3.Row] = []
            if start and end:
                superseded = conn.execute(
                    """SELECT id FROM uploads
                       WHERE restaurant_id = ? AND period_start = ? AND period_end = ?
                         AND status = 'active'""",
                    (self.restaurant_id, start, end),
                ).fetchall()
            cursor = conn.execute(
                """INSERT INTO uploads
                   (restaurant_id, name, sha256, period_start, period_end, status, created_at)
                   VALUES (?, ?, ?, ?, ?, 'active', ?)""",
                (self.restaurant_id, name, sha256, start, end, _now()),
            )
            upload_id = int(cursor.lastrowid)
            for row in superseded:
                conn.execute(
                    "UPDATE uploads SET status = 'superseded', superseded_by = ? WHERE id = ?",
                    (upload_id, row["id"]),
                )
        return upload_id

    def replace_transactions(self, sales_df: pd.DataFrame, *, upload_id: int | None = None) -> int:
        """Replace stored sales transaction lines for this restaurant (current dataset).

        Used so CRM receipt matching can show recent receipts even when the sales DF
        is not in session (e.g. after restart). Data is tenant-scoped.
        """
        if sales_df is None or sales_df.empty:
            with self._connect() as conn:
                conn.execute("DELETE FROM transactions WHERE restaurant_id = ?", (self.restaurant_id,))
            return 0
        df = sales_df.copy()
        # Minimal required columns
        if "receipt_key" not in df.columns or "line_total" not in df.columns:
            return 0
        # Normalize columns
        def col(name, default=None):
            return df[name] if name in df.columns else default
        rows = []
        for _, r in df.iterrows():
            rows.append((
                self.restaurant_id,
                upload_id,
                _iso_date(r.get("date")) or str(r.get("date") or ""),
                str(r.get("time") or ""),
                int(r.get("receipt")) if pd.notna(r.get("receipt")) and str(r.get("receipt")).strip() != "" else None,
                str(r.get("receipt_key") or "").strip(),
                str(r.get("payment") or ""),
                int(r.get("item_no")) if pd.notna(r.get("item_no")) and str(r.get("item_no")).strip() != "" else None,
                str(r.get("item_name") or ""),
                str(r.get("category") or ""),
                str(r.get("dish") or ""),
                str(r.get("size_code") or ""),
                str(r.get("size_meaning") or ""),
                float(r.get("qty") or 0),
                float(r.get("unit_price") or 0),
                float(r.get("line_total") or 0),
                int(r.get("hour")) if pd.notna(r.get("hour")) and str(r.get("hour")).strip() != "" else None,
                str(r.get("daypart") or ""),
            ))
        with self._connect() as conn:
            conn.execute("DELETE FROM transactions WHERE restaurant_id = ?", (self.restaurant_id,))
            conn.executemany(
                """INSERT INTO transactions
                   (restaurant_id, upload_id, sale_date, sale_time, receipt, receipt_key, payment, item_no,
                    item_name, category, dish, size_code, size_meaning, qty, unit_price, line_total, hour, daypart)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                rows,
            )
        return len(rows)

    def list_receipt_summaries(self, limit: int = 500) -> list[dict[str, Any]]:
        """Return recent receipt summaries from stored sales transactions."""
        safe_limit = max(1, min(int(limit), 5000))
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT receipt_key,
                          MAX(receipt) AS receipt_no,
                          MAX(sale_date) AS sale_date,
                          SUM(line_total) AS receipt_total,
                          COUNT(*) AS line_count,
                          SUM(qty) AS qty
                   FROM transactions
                   WHERE restaurant_id = ? AND receipt_key != ''
                   GROUP BY receipt_key
                   ORDER BY sale_date DESC, receipt_key DESC
                   LIMIT ?""",
                (self.restaurant_id, safe_limit),
            ).fetchall()
        out = []
        for row in rows:
            d = dict(row)
            d["receipt_key"] = str(d.get("receipt_key") or "")
            d["receipt_no"] = "" if d.get("receipt_no") is None else str(d.get("receipt_no"))
            d["sale_date"] = d.get("sale_date") or None
            d["receipt_total"] = float(d.get("receipt_total") or 0)
            d["line_count"] = int(d.get("line_count") or 0)
            d["qty"] = float(d.get("qty") or 0)
            out.append(d)
        return out

    def set_setting(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO settings (restaurant_id, key, value) VALUES (?, ?, ?)
                   ON CONFLICT(restaurant_id, key) DO UPDATE SET value = excluded.value""",
                (self.restaurant_id, key, value),
            )

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE restaurant_id = ? AND key = ?",
                (self.restaurant_id, key),
            ).fetchone()
        return None if row is None else row["value"]

    # ---- Customer CRM --------------------------------------------------------

    def get_restaurant(self) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, name, slug FROM restaurant WHERE id = ?",
                (self.restaurant_id,),
            ).fetchone()
        if row is None:
            return {"id": self.restaurant_id, "name": "", "slug": crm_rules.slugify(self.restaurant_id)}
        return dict(row)

    def get_restaurant_by_slug(self, slug: str) -> dict[str, Any] | None:
        wanted = crm_rules.slugify(slug)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, name, slug FROM restaurant WHERE lower(slug) = lower(?)",
                (wanted,),
            ).fetchone()
        return None if row is None else dict(row)

    def _record_customer_history(
        self,
        conn: sqlite3.Connection,
        customer_id: int,
        action: str,
        old_value: Any,
        new_value: Any,
        changed_at: str | None = None,
    ) -> None:
        conn.execute(
            """INSERT INTO customer_history
               (restaurant_id, customer_id, action, old_value, new_value, changed_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                self.restaurant_id,
                int(customer_id),
                action,
                None if old_value is None else json.dumps(old_value, ensure_ascii=False, default=str),
                None if new_value is None else json.dumps(new_value, ensure_ascii=False, default=str),
                changed_at or _now(),
            ),
        )

    def _offer_from_conn(self, conn: sqlite3.Connection) -> dict[str, Any]:
        rows = conn.execute(
            """SELECT key, value FROM settings
               WHERE restaurant_id = ? AND key IN ('crm_discount_percent', 'crm_offer_label')""",
            (self.restaurant_id,),
        ).fetchall()
        stored = {row["key"]: row["value"] for row in rows}
        percent = stored.get("crm_discount_percent")
        label = stored.get("crm_offer_label")
        try:
            return crm_rules.validate_offer(
                crm_rules.DEFAULT_DISCOUNT_PERCENT if percent is None else percent,
                crm_rules.DEFAULT_OFFER_LABEL if label is None else label,
            )
        except crm_rules.CrmValidationError:
            return crm_rules.validate_offer(
                crm_rules.DEFAULT_DISCOUNT_PERCENT, crm_rules.DEFAULT_OFFER_LABEL
            )

    def _fetch_customer_conn(
        self, conn: sqlite3.Connection, customer_id: int
    ) -> dict[str, Any] | None:
        row = conn.execute(
            _CUSTOMER_SELECT + " WHERE c.restaurant_id = ? AND c.id = ?",
            (self.restaurant_id, int(customer_id)),
        ).fetchone()
        return None if row is None else _customer_dict(row)

    def _fetch_discount_by_id_conn(
        self, conn: sqlite3.Connection, discount_id: int | None
    ) -> dict[str, Any] | None:
        if discount_id is None:
            return None
        row = conn.execute(
            "SELECT * FROM discount_codes WHERE restaurant_id = ? AND id = ?",
            (self.restaurant_id, int(discount_id)),
        ).fetchone()
        return None if row is None else _discount_dict(row)

    def _generate_unique_code_conn(self, conn: sqlite3.Connection) -> str:
        restaurant = conn.execute(
            "SELECT slug FROM restaurant WHERE id = ?", (self.restaurant_id,)
        ).fetchone()
        slug = (restaurant["slug"] if restaurant is not None else "") or self.restaurant_id
        for _ in range(25):
            code = crm_rules.generate_discount_code(slug or "")
            exists = conn.execute(
                "SELECT 1 FROM discount_codes WHERE restaurant_id = ? AND code = ?",
                (self.restaurant_id, code),
            ).fetchone()
            if exists is None:
                return code
        raise RuntimeError("Could not generate a unique discount code; please try again.")

    def list_customers(
        self,
        search: str = "",
        tag: str | None = None,
        consent_only: bool = False,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                _CUSTOMER_SELECT
                + " WHERE c.restaurant_id = ? ORDER BY c.id DESC",
                (self.restaurant_id,),
            ).fetchall()
        customers = [_customer_dict(row) for row in rows]
        if consent_only:
            customers = [row for row in customers if bool(row.get("consent"))]
        if tag:
            wanted = str(tag).strip().casefold()
            customers = [
                row for row in customers
                if any(t.casefold() == wanted for t in row.get("tags", []))
            ]
        query = str(search or "").strip().casefold()
        if query:
            def matches(row: dict[str, Any]) -> bool:
                haystack = " ".join(str(row.get(key) or "") for key in (
                    "name", "phone", "phone_normalized", "email", "birthday",
                    "discount_code", "notes",
                ))
                haystack += " " + " ".join(row.get("tags", []))
                return query in haystack.casefold()
            customers = [row for row in customers if matches(row)]
        return customers

    def get_customer(self, customer_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            return self._fetch_customer_conn(conn, int(customer_id))

    def register_customer(
        self,
        *,
        name: str,
        phone: str,
        email: str,
        birthday: str | date | None = None,
        consent: bool = True,
        duplicate_action: str = "error",
        today: date | None = None,
    ) -> dict[str, Any]:
        fields = crm_rules.validate_customer_fields(
            {
                "name": name,
                "phone": phone,
                "email": email,
                "birthday": birthday,
                "consent": consent,
            },
            today=today,
        )
        action = str(duplicate_action or "error").strip().lower()
        if action not in ("error", "update"):
            raise crm_rules.CrmValidationError(
                "duplicate_action must be 'error' or 'update'."
            )
        now = _now()
        with self._connect() as conn:
            existing_row = conn.execute(
                _CUSTOMER_SELECT
                + " WHERE c.restaurant_id = ? AND c.phone_normalized = ?",
                (self.restaurant_id, fields["phone_normalized"]),
            ).fetchone()
            if existing_row is not None:
                existing = _customer_dict(existing_row)
                if action == "error":
                    raise crm_rules.DuplicateCustomerError(existing)
                changes: dict[str, dict[str, Any]] = {}
                for key in ("name", "phone", "email", "birthday", "consent"):
                    if existing.get(key) != fields.get(key):
                        changes[key] = {"old": existing.get(key), "new": fields.get(key)}
                if changes:
                    consent_at = existing.get("consent_at")
                    if fields["consent"] and not existing.get("consent"):
                        consent_at = now
                    elif not fields["consent"]:
                        consent_at = None
                    conn.execute(
                        """UPDATE customers
                           SET name = ?, phone = ?, email = ?, birthday = ?,
                               consent = ?, consent_at = ?, updated_at = ?
                           WHERE restaurant_id = ? AND id = ?""",
                        (
                            fields["name"], fields["phone"], fields["email"],
                            fields["birthday"], int(fields["consent"]), consent_at,
                            now, self.restaurant_id, existing["id"],
                        ),
                    )
                    self._record_customer_history(
                        conn, existing["id"], "update", existing,
                        {**existing, **fields}, now,
                    )
                customer = self._fetch_customer_conn(conn, existing["id"])
                discount = self._fetch_discount_by_id_conn(conn, existing.get("discount_id"))
                return {
                    "customer": customer,
                    "discount": discount,
                    "created": False,
                    "updated": bool(changes),
                    "changed_fields": sorted(changes),
                }

            cursor = conn.execute(
                """INSERT INTO customers
                   (restaurant_id, name, phone, phone_normalized, email, birthday,
                    consent, consent_at, notes, tags, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, '', '[]', ?, ?)""",
                (
                    self.restaurant_id, fields["name"], fields["phone"],
                    fields["phone_normalized"], fields["email"], fields["birthday"],
                    int(fields["consent"]), now if fields["consent"] else None,
                    now, now,
                ),
            )
            customer_id = int(cursor.lastrowid)
            self._record_customer_history(
                conn, customer_id, "create", None,
                {k: fields[k] for k in ("name", "phone", "email", "birthday", "consent")},
                now,
            )
            offer = self._offer_from_conn(conn)
            code = self._generate_unique_code_conn(conn)
            discount_cursor = conn.execute(
                """INSERT INTO discount_codes
                   (restaurant_id, customer_id, code, offer_label,
                    discount_percent, status, issued_at)
                   VALUES (?, ?, ?, ?, ?, 'issued', ?)""",
                (
                    self.restaurant_id, customer_id, code, offer["label"],
                    float(offer["percent"]), now,
                ),
            )
            discount_id = int(discount_cursor.lastrowid)
            self._record_customer_history(
                conn, customer_id, "discount_issued", None,
                {
                    "code": code,
                    "offer_label": offer["label"],
                    "discount_percent": float(offer["percent"]),
                },
                now,
            )
            customer = self._fetch_customer_conn(conn, customer_id)
            discount = self._fetch_discount_by_id_conn(conn, discount_id)
            return {
                "customer": customer,
                "discount": discount,
                "created": True,
                "updated": False,
                "changed_fields": [],
            }

    def update_customer_notes_tags(
        self,
        customer_id: int,
        *,
        notes: str | None = None,
        tags: Iterable[str] | str | None = None,
    ) -> dict[str, Any]:
        now = _now()
        with self._connect() as conn:
            current = self._fetch_customer_conn(conn, int(customer_id))
            if current is None:
                raise crm_rules.CustomerNotFoundError(
                    "Customer was not found for this restaurant."
                )
            new_notes = (
                (current.get("notes") or "")
                if notes is None
                else crm_rules.normalize_notes(notes)
            )
            new_tags = (
                (current.get("tags") or [])
                if tags is None
                else crm_rules.normalize_tags(tags)
            )
            old_value = {"notes": current.get("notes") or "", "tags": current.get("tags") or []}
            new_value = {"notes": new_notes, "tags": new_tags}
            if old_value != new_value:
                conn.execute(
                    """UPDATE customers
                       SET notes = ?, tags = ?, updated_at = ?
                       WHERE restaurant_id = ? AND id = ?""",
                    (new_notes, crm_rules.tags_to_json(new_tags), now,
                     self.restaurant_id, int(customer_id)),
                )
                self._record_customer_history(
                    conn, int(customer_id), "notes_tags", old_value, new_value, now
                )
            return self._fetch_customer_conn(conn, int(customer_id))

    def set_customer_consent(self, customer_id: int, consent: bool) -> dict[str, Any]:
        wanted = bool(consent)
        now = _now()
        with self._connect() as conn:
            current = self._fetch_customer_conn(conn, int(customer_id))
            if current is None:
                raise crm_rules.CustomerNotFoundError(
                    "Customer was not found for this restaurant."
                )
            if bool(current.get("consent")) != wanted:
                consent_at = now if wanted else None
                conn.execute(
                    """UPDATE customers
                       SET consent = ?, consent_at = ?, updated_at = ?
                       WHERE restaurant_id = ? AND id = ?""",
                    (int(wanted), consent_at, now, self.restaurant_id, int(customer_id)),
                )
                self._record_customer_history(
                    conn, int(customer_id), "consent",
                    {"consent": bool(current.get("consent"))},
                    {"consent": wanted}, now,
                )
            return self._fetch_customer_conn(conn, int(customer_id))

    def get_discount_offer(self) -> dict[str, Any]:
        with self._connect() as conn:
            return self._offer_from_conn(conn)

    def get_message_sender_settings(self) -> dict[str, str]:
        with self._connect() as conn:
            def get(key: str) -> str:
                row = conn.execute(
                    "SELECT value FROM settings WHERE restaurant_id = ? AND key = ?",
                    (self.restaurant_id, key),
                ).fetchone()
                return str(row["value"] or "") if row else ""
            return {
                "sender_name": get("crm_sender_name"),
                "email_from": get("crm_email_from"),
                "reply_to": get("crm_reply_to"),
                "sms_from": get("crm_sms_from"),
                "whatsapp_from": get("crm_whatsapp_from"),
            }

    def set_message_sender_settings(
        self,
        *,
        sender_name: str = "",
        email_from: str = "",
        reply_to: str = "",
        sms_from: str = "",
        whatsapp_from: str = "",
    ) -> dict[str, str]:
        values = {
            "crm_sender_name": str(sender_name or "").strip()[:200],
            "crm_email_from": str(email_from or "").strip()[:200],
            "crm_reply_to": str(reply_to or "").strip()[:200],
            "crm_sms_from": str(sms_from or "").strip()[:100],
            "crm_whatsapp_from": str(whatsapp_from or "").strip()[:100],
        }
        with self._connect() as conn:
            for key, value in values.items():
                conn.execute(
                    """INSERT INTO settings (restaurant_id, key, value) VALUES (?, ?, ?)
                       ON CONFLICT(restaurant_id, key) DO UPDATE SET value = excluded.value""",
                    (self.restaurant_id, key, value),
                )
        return self.get_message_sender_settings()

    def set_discount_offer(self, percent: float, label: str | None = None) -> dict[str, Any]:
        offer = crm_rules.validate_offer(percent, label)
        with self._connect() as conn:
            for key, value in (
                ("crm_discount_percent", f"{offer['percent']:g}"),
                ("crm_offer_label", offer["label"]),
            ):
                conn.execute(
                    """INSERT INTO settings (restaurant_id, key, value) VALUES (?, ?, ?)
                       ON CONFLICT(restaurant_id, key) DO UPDATE SET value = excluded.value""",
                    (self.restaurant_id, key, value),
                )
        return offer

    def list_discount_codes(self, customer_id: int | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if customer_id is None:
                rows = conn.execute(
                    "SELECT * FROM discount_codes WHERE restaurant_id = ? ORDER BY id DESC",
                    (self.restaurant_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT * FROM discount_codes
                       WHERE restaurant_id = ? AND customer_id = ? ORDER BY id DESC""",
                    (self.restaurant_id, int(customer_id)),
                ).fetchall()
        return [_discount_dict(row) for row in rows]

    def redeem_discount(self, code: str, redeemed_by: str = "") -> dict[str, Any]:
        wanted = str(code or "").strip().upper()
        if not wanted:
            raise crm_rules.DiscountNotFoundError("Enter a discount code to redeem.")
        now = _now()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM discount_codes WHERE restaurant_id = ? AND code = ?",
                (self.restaurant_id, wanted),
            ).fetchone()
            if row is None:
                raise crm_rules.DiscountNotFoundError(
                    "Discount code was not found for this restaurant."
                )
            if row["status"] == "redeemed":
                raise crm_rules.DiscountStateError(
                    f"Discount code {wanted} was already redeemed at {row['redeemed_at']}.",
                    status="redeemed",
                )
            if row["status"] != "issued":
                raise crm_rules.DiscountStateError(
                    f"Discount code {wanted} is {row['status']} and cannot be redeemed.",
                    status=str(row["status"]),
                )
            actor = " ".join(str(redeemed_by or "").strip().split())[:80] or None
            cursor = conn.execute(
                """UPDATE discount_codes
                   SET status = 'redeemed', redeemed_at = ?, redeemed_by = ?
                   WHERE restaurant_id = ? AND id = ? AND status = 'issued'""",
                (now, actor, self.restaurant_id, int(row["id"])),
            )
            if cursor.rowcount != 1:
                raise crm_rules.DiscountStateError(
                    f"Discount code {wanted} could not be redeemed because its state changed.",
                    status="conflict",
                )
            self._record_customer_history(
                conn, int(row["customer_id"]), "discount_redeemed",
                {"code": wanted, "status": "issued"},
                {"code": wanted, "status": "redeemed", "redeemed_at": now, "redeemed_by": actor},
                now,
            )
            updated = conn.execute(
                "SELECT * FROM discount_codes WHERE restaurant_id = ? AND id = ?",
                (self.restaurant_id, int(row["id"])),
            ).fetchone()
            return _discount_dict(updated)

    def customer_history(self, customer_id: int | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if customer_id is None:
                rows = conn.execute(
                    """SELECT id, restaurant_id, customer_id, action, old_value,
                              new_value, changed_at
                       FROM customer_history WHERE restaurant_id = ? ORDER BY id""",
                    (self.restaurant_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT id, restaurant_id, customer_id, action, old_value,
                              new_value, changed_at
                       FROM customer_history
                       WHERE restaurant_id = ? AND customer_id = ? ORDER BY id""",
                    (self.restaurant_id, int(customer_id)),
                ).fetchall()
        return [dict(row) for row in rows]

    def log_message(
        self,
        customer_id: int | None,
        channel: str,
        template_key: str,
        recipient: str,
        status: str,
        *,
        provider_id: str = "",
        error: str = "",
    ) -> dict[str, Any]:
        channel_text = str(channel or "").strip().lower()
        if channel_text not in ("whatsapp", "sms", "email"):
            raise crm_rules.CrmValidationError("channel must be whatsapp, sms or email.")
        status_text = str(status or "").strip().lower()
        if status_text not in ("sent", "failed", "skipped"):
            raise crm_rules.CrmValidationError("status must be sent, failed or skipped.")
        template_text = str(template_key or "").strip()
        if template_text not in crm_rules.MESSAGE_TEMPLATES:
            raise crm_rules.CrmValidationError(
                f"Unknown message template: {template_text}"
            )
        now = _now()
        with self._connect() as conn:
            if customer_id is not None:
                exists = conn.execute(
                    "SELECT 1 FROM customers WHERE restaurant_id = ? AND id = ?",
                    (self.restaurant_id, int(customer_id)),
                ).fetchone()
                if exists is None:
                    raise crm_rules.CustomerNotFoundError(
                        "Customer was not found for this restaurant."
                    )
            cursor = conn.execute(
                """INSERT INTO message_log
                   (restaurant_id, customer_id, channel, template_key, recipient,
                    status, provider_id, error, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    self.restaurant_id,
                    None if customer_id is None else int(customer_id),
                    channel_text,
                    template_text,
                    str(recipient or "")[:320],
                    status_text,
                    str(provider_id or "")[:160] or None,
                    str(error or "")[:500] or None,
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM message_log WHERE restaurant_id = ? AND id = ?",
                (self.restaurant_id, int(cursor.lastrowid)),
            ).fetchone()
        return dict(row)

    def list_message_log(self, limit: int = 50) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 500))
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT * FROM message_log
                   WHERE restaurant_id = ?
                   ORDER BY id DESC
                   LIMIT ?""",
                (self.restaurant_id, safe_limit),
            ).fetchall()
        return [dict(row) for row in rows]

    # ---- Transaction attribution (receipt -> customer) ------------------------

    def _attribution_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["id"] = int(data["id"])
        data["customer_id"] = int(data["customer_id"])
        if data.get("receipt_total") is not None:
            data["receipt_total"] = float(data["receipt_total"])
        return data

    def list_transaction_attributions(
        self,
        *,
        status: str | None = None,
        customer_id: int | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        clauses = ["a.restaurant_id = ?"]
        params: list[Any] = [self.restaurant_id]
        if status:
            clauses.append("a.status = ?")
            params.append(str(status))
        if customer_id is not None:
            clauses.append("a.customer_id = ?")
            params.append(int(customer_id))
        sql = (
            "SELECT a.*, c.name AS customer_name, c.phone AS customer_phone, c.phone_normalized AS customer_phone_normalized "
            "FROM transaction_attributions a "
            "JOIN customers c ON c.id = a.customer_id AND c.restaurant_id = a.restaurant_id "
            "WHERE " + " AND ".join(clauses) + " "
            "ORDER BY a.attributed_at DESC, a.id DESC"
        )
        if limit is not None:
            sql += " LIMIT ?"
            params.append(max(1, min(int(limit), 5000)))
        with self._connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._attribution_dict(row) for row in rows]

    def get_transaction_attribution_for_receipt(self, receipt_key: str) -> dict[str, Any] | None:
        key = str(receipt_key or "").strip()
        if not key:
            return None
        with self._connect() as conn:
            row = conn.execute(
                """SELECT a.*, c.name AS customer_name, c.phone AS customer_phone, c.phone_normalized AS customer_phone_normalized
                   FROM transaction_attributions a
                   JOIN customers c ON c.id = a.customer_id AND c.restaurant_id = a.restaurant_id
                   WHERE a.restaurant_id = ? AND a.receipt_key = ? AND a.status = 'matched'
                   ORDER BY a.id DESC LIMIT 1""",
                (self.restaurant_id, key),
            ).fetchone()
        return None if row is None else self._attribution_dict(row)

    def match_transaction(
        self,
        *,
        customer_id: int,
        receipt_key: str,
        receipt_no: str | None = None,
        sale_date: str | date | None = None,
        receipt_total: float | None = None,
        method: str = "manual",
        attributed_by: str = "",
        note: str = "",
    ) -> dict[str, Any]:
        key = str(receipt_key or "").strip()
        if not key:
            raise crm_rules.CrmValidationError("Receipt key is required.")
        method_norm = str(method or "manual").strip().lower() or "manual"
        if method_norm not in {"manual", "phone_lookup", "qr", "pos_import"}:
            raise crm_rules.CrmValidationError("Attribution method is invalid.")
        now = _now()
        sale_date_iso = _iso_date(sale_date) if sale_date is not None else None
        total = _optional_float(receipt_total, field="Receipt total")
        with self._connect() as conn:
            customer = self._fetch_customer_conn(conn, int(customer_id))
            if customer is None:
                raise crm_rules.CrmValidationError("Customer was not found.")
            existing = conn.execute(
                """SELECT a.*, c.name AS customer_name, c.phone AS customer_phone
                   FROM transaction_attributions a
                   JOIN customers c ON c.id = a.customer_id AND c.restaurant_id = a.restaurant_id
                   WHERE a.restaurant_id = ? AND a.receipt_key = ? AND a.status = 'matched'
                   LIMIT 1""",
                (self.restaurant_id, key),
            ).fetchone()
            if existing is not None:
                existing = self._attribution_dict(existing)
                if int(existing["customer_id"]) == int(customer_id):
                    return {"status": "already_matched", "attribution": existing, "customer": customer}
                raise crm_rules.DuplicateAttributionError(existing)

            cur = conn.execute(
                """INSERT INTO transaction_attributions
                   (restaurant_id, customer_id, receipt_key, receipt_no, sale_date, receipt_total,
                    method, status, note, attributed_by, attributed_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'matched', ?, ?, ?, ?)""",
                (
                    self.restaurant_id,
                    int(customer_id),
                    key,
                    None if receipt_no is None else str(receipt_no),
                    sale_date_iso,
                    total,
                    method_norm,
                    str(note or "").strip(),
                    str(attributed_by or "").strip(),
                    now,
                    now,
                ),
            )
            attr_id = int(cur.lastrowid)
            self._record_customer_history(
                conn,
                int(customer_id),
                "transaction_matched",
                None,
                {
                    "attribution_id": attr_id,
                    "receipt_key": key,
                    "receipt_no": None if receipt_no is None else str(receipt_no),
                    "sale_date": sale_date_iso,
                    "receipt_total": total,
                    "method": method_norm,
                },
                changed_at=now,
            )
            row = conn.execute(
                """SELECT a.*, c.name AS customer_name, c.phone AS customer_phone, c.phone_normalized AS customer_phone_normalized
                   FROM transaction_attributions a
                   JOIN customers c ON c.id = a.customer_id AND c.restaurant_id = a.restaurant_id
                   WHERE a.restaurant_id = ? AND a.id = ?""",
                (self.restaurant_id, attr_id),
            ).fetchone()
        return {"status": "matched", "attribution": self._attribution_dict(row), "customer": customer}

    def unmatch_transaction(self, attribution_id: int, *, note: str = "") -> dict[str, Any]:
        now = _now()
        with self._connect() as conn:
            row = conn.execute(
                """SELECT a.*, c.name AS customer_name, c.phone AS customer_phone, c.phone_normalized AS customer_phone_normalized
                   FROM transaction_attributions a
                   JOIN customers c ON c.id = a.customer_id AND c.restaurant_id = a.restaurant_id
                   WHERE a.restaurant_id = ? AND a.id = ?""",
                (self.restaurant_id, int(attribution_id)),
            ).fetchone()
            if row is None:
                raise crm_rules.CrmValidationError("Attribution record was not found.")
            attr = self._attribution_dict(row)
            if attr["status"] != "matched":
                return {"status": "already_unmatched", "attribution": attr}
            conn.execute(
                """UPDATE transaction_attributions
                   SET status = 'reversed', note = ?, updated_at = ?
                   WHERE restaurant_id = ? AND id = ?""",
                (str(note or attr.get("note") or "").strip(), now, self.restaurant_id, int(attribution_id)),
            )
            self._record_customer_history(
                conn,
                int(attr["customer_id"]),
                "transaction_unmatched",
                {"attribution_id": int(attribution_id), "receipt_key": attr.get("receipt_key")},
                {"attribution_id": int(attribution_id), "receipt_key": attr.get("receipt_key"), "note": str(note or "").strip()},
                changed_at=now,
            )
            row2 = conn.execute(
                """SELECT a.*, c.name AS customer_name, c.phone AS customer_phone, c.phone_normalized AS customer_phone_normalized
                   FROM transaction_attributions a
                   JOIN customers c ON c.id = a.customer_id AND c.restaurant_id = a.restaurant_id
                   WHERE a.restaurant_id = ? AND a.id = ?""",
                (self.restaurant_id, int(attribution_id)),
            ).fetchone()
        return {"status": "unmatched", "attribution": self._attribution_dict(row2)}
