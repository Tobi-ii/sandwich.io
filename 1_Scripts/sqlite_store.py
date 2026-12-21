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

from expenses import _spread_mode
from storage import DEFAULT_RESTAURANT_ID, DEFAULT_RESTAURANT_NAME, Storage

EXPENSE_COLUMNS: list[str] = [
    "id", "date", "category", "detail", "amount", "spread", "note",
]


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
    ) -> None:
        self.db_path = os.path.abspath(db_path)
        self.restaurant_id = restaurant_id
        parent = os.path.dirname(self.db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._init_schema()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO restaurant (id, name, created_at) VALUES (?, ?, ?)",
                (restaurant_id, restaurant_name, _now()),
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
                    created_at TEXT NOT NULL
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

                CREATE INDEX IF NOT EXISTS idx_menu_costs_restaurant
                    ON menu_costs (restaurant_id);
                CREATE INDEX IF NOT EXISTS idx_cost_history_item
                    ON cost_history (restaurant_id, item_name);
                CREATE INDEX IF NOT EXISTS idx_expenses_restaurant
                    ON expenses (restaurant_id);
                """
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
