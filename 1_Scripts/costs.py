"""M3 — cost book, expenses and the 95% gate.

Pure cost-book helpers plus the persistence-facing save operation. The module
knows nothing about Streamlit: callers pass DataFrames and a Storage object.
"""

from __future__ import annotations

import csv
import io
from typing import Any, Iterable

import numpy as np
import pandas as pd

from metrics import cost_coverage_pct, gross_profit


def load_cost_book(path: str, sheet: str = "Item Costs") -> pd.DataFrame:
    """Read the owner's cost-book template."""
    return pd.read_excel(path, sheet_name=sheet)


def build_cost_book(
    sales_df: pd.DataFrame,
    saved_costs: dict[str, float] | None = None,
) -> pd.DataFrame:
    """Build the FR-3 cost book from sales, sorted by revenue descending.

    One row per ``item_name`` appearing in sales, with dish, size_code,
    category, units, revenue, average selling price, unit_cost and note.
    Blank ``unit_cost`` stays NaN (uncosted), never zero.
    """
    columns = [
        "item_name", "dish", "size_code", "category",
        "units", "revenue", "unit_price", "unit_cost", "note",
    ]
    if sales_df is None or sales_df.empty:
        return pd.DataFrame(columns=columns)

    frame = sales_df.copy()
    if "size_code" not in frame.columns:
        frame["size_code"] = ""
    if "note" not in frame.columns:
        frame["note"] = ""
    had_cost = "unit_cost" in frame.columns
    if not had_cost:
        frame["unit_cost"] = np.nan

    grouped = frame.groupby("item_name", as_index=False).agg(
        dish=("dish", "first"),
        size_code=("size_code", "first"),
        category=("category", "first"),
        units=("qty", "sum"),
        revenue=("line_total", "sum"),
        unit_cost=("unit_cost", "max"),
        note=("note", "first"),
    )
    grouped["unit_price"] = grouped.apply(
        lambda row: (row["revenue"] / row["units"]) if row["units"] else np.nan,
        axis=1,
    )
    if saved_costs:
        mapped = grouped["item_name"].map(saved_costs)
        grouped["unit_cost"] = mapped.where(mapped.notna(), grouped["unit_cost"])
    grouped["unit_cost"] = pd.to_numeric(grouped["unit_cost"], errors="coerce")
    grouped = grouped.sort_values(
        ["revenue", "item_name"], ascending=[False, True], kind="mergesort"
    ).reset_index(drop=True)
    return grouped[columns]


def apply_cost_map(sales_df: pd.DataFrame, cost_map: dict[str, float]) -> pd.DataFrame:
    """Attach ``unit_cost`` from a mapping; unmatched items stay NaN."""
    out = sales_df.drop(columns=["unit_cost"], errors="ignore").copy()
    mapped = out["item_name"].map(cost_map)
    out["unit_cost"] = pd.to_numeric(mapped, errors="coerce")
    return out


def apply_costs(sales_df: pd.DataFrame, cost_book: pd.DataFrame) -> pd.DataFrame:
    """Attach unit_cost to sales via item_name lookup. Blank = uncosted (NaN)."""
    if cost_book is None or "unit_cost" not in cost_book.columns:
        return apply_cost_map(sales_df, {})
    mapping = (
        cost_book.dropna(subset=["item_name"])
        .drop_duplicates("item_name")
        .set_index("item_name")["unit_cost"]
        .to_dict()
    )
    cleaned = {
        str(k): (float(v) if pd.notna(v) else None)
        for k, v in mapping.items()
    }
    return apply_cost_map(sales_df, {k: v for k, v in cleaned.items() if v is not None})


def search_cost_book(book_df: pd.DataFrame, query: str) -> pd.DataFrame:
    """Case-insensitive search by item_name or dish."""
    if book_df is None or book_df.empty:
        return book_df.copy() if book_df is not None else pd.DataFrame()
    text = (query or "").strip().lower()
    if not text:
        return book_df.copy()
    mask = (
        book_df["item_name"].astype(str).str.lower().str.contains(text, regex=False)
        | book_df["dish"].astype(str).str.lower().str.contains(text, regex=False)
    )
    return book_df.loc[mask].copy()


def parse_bulk_costs(
    text: str,
    valid_items: Iterable[str] | None = None,
) -> tuple[dict[str, float | None], list[str]]:
    """Parse a two-column ``item_name, unit_cost`` paste.

    Accepts comma or tab separated lines and an optional header row. Blank
    cost cells mean "clear the cost" (uncosted). Returns ``(updates, errors)``;
    any error leaves the caller free to refuse the whole paste.
    """
    updates: dict[str, float | None] = {}
    errors: list[str] = []
    known = {str(item) for item in valid_items} if valid_items is not None else None
    lines = [line for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return updates, ["Paste at least one item_name, unit_cost row."]

    first = lines[0]
    delimiter = "\t" if "\t" in first else ","
    reader = csv.reader(io.StringIO("\n".join(lines)), delimiter=delimiter)
    for line_no, row in enumerate(reader, start=1):
        cells = [cell.strip() for cell in row]
        if not cells or not any(cells):
            continue
        if line_no == 1 and len(cells) >= 2:
            head_a = cells[0].strip().lower().replace(" ", "_")
            head_b = cells[1].strip().lower().replace(" ", "_")
            if head_a in {"item", "item_name", "itemname"} and head_b in {
                "unit_cost", "cost", "cost_price", "unitcost"
            }:
                continue
        if len(cells) < 2:
            errors.append(f"Line {line_no}: expected item_name, unit_cost")
            continue
        item_name, raw_cost = cells[0], cells[1]
        if not item_name:
            errors.append(f"Line {line_no}: item_name is blank")
            continue
        if known is not None and item_name not in known:
            errors.append(f"Line {line_no}: unknown item_name '{item_name}'")
            continue
        if raw_cost == "":
            updates[item_name] = None
            continue
        cleaned = raw_cost.replace("\u20a6", "").replace(",", "").strip()
        try:
            value = float(cleaned)
        except ValueError:
            errors.append(f"Line {line_no}: unit_cost '{raw_cost}' is not a number")
            continue
        if not np.isfinite(value) or value < 0:
            errors.append(f"Line {line_no}: unit_cost must be >= 0")
            continue
        updates[item_name] = value
    if not updates and not errors:
        errors.append("No item costs found in the pasted text.")
    return updates, errors


def negative_margin_warnings(
    book_df: pd.DataFrame,
    updates: dict[str, float | None],
) -> list[dict[str, Any]]:
    """Return items where a proposed cost is above the average selling price."""
    if book_df is None or book_df.empty or not updates:
        return []
    lookup = book_df.set_index("item_name")
    warnings: list[dict[str, Any]] = []
    for item_name, cost in updates.items():
        if item_name not in lookup.index or cost is None:
            continue
        price = lookup.at[item_name, "unit_price"] if "unit_price" in lookup.columns else np.nan
        if pd.isna(price) or pd.isna(cost):
            continue
        if float(cost) > float(price):
            warnings.append({
                "item_name": item_name,
                "unit_cost": float(cost),
                "unit_price": float(price),
                "unit_margin": float(price) - float(cost),
            })
    return warnings


def negative_margin_items(
    sales_df: pd.DataFrame,
    book_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Items whose recorded cost exceeds their average selling price."""
    book = book_df if book_df is not None else build_cost_book(sales_df)
    if book is None or book.empty or "unit_cost" not in book.columns:
        return pd.DataFrame(columns=["item_name", "unit_price", "unit_cost", "unit_margin"])
    price = pd.to_numeric(book["unit_price"], errors="coerce")
    cost = pd.to_numeric(book["unit_cost"], errors="coerce")
    mask = cost.notna() & price.notna() & (cost > price)
    out = book.loc[mask, ["item_name", "unit_price", "unit_cost"]].copy()
    out["unit_margin"] = out["unit_price"] - out["unit_cost"]
    return out.reset_index(drop=True)


def save_cost_updates(
    store: Any,
    book_df: pd.DataFrame,
    updates: dict[str, float | None],
    *,
    notes: dict[str, str] | None = None,
    source: str = "edit",
    confirm_negative: bool = False,
) -> dict[str, Any]:
    """Validate and save cost (and optional note) edits.

    If any proposed cost exceeds its item's selling price and confirmation has
    not been given, nothing is saved and ``requires_confirmation`` is True.
    """
    cleaned: dict[str, float | None] = {}
    for item_name, value in updates.items():
        if value is None:
            cleaned[item_name] = None
            continue
        try:
            if pd.isna(value):
                cleaned[item_name] = None
                continue
        except (TypeError, ValueError):
            pass
        number = float(value)
        if not np.isfinite(number) or number < 0:
            raise ValueError(f"unit_cost for {item_name} must be >= 0")
        cleaned[item_name] = number

    known = set(book_df["item_name"].astype(str)) if book_df is not None and not book_df.empty else set()
    note_updates = {
        str(name): ("" if value is None else str(value))
        for name, value in (notes or {}).items()
    }
    unknown_notes = set(note_updates) - known
    if unknown_notes:
        raise ValueError(f"Unknown item_name(s) for note: {sorted(unknown_notes)}")

    warnings = negative_margin_warnings(book_df, cleaned)
    if warnings and not confirm_negative:
        return {
            "saved": {},
            "changed": [],
            "notes_saved": {},
            "warnings": warnings,
            "requires_confirmation": True,
        }

    current_cost: dict[str, float | None] = {}
    if book_df is not None and not book_df.empty and "unit_cost" in book_df.columns:
        lookup = book_df.drop_duplicates("item_name").set_index("item_name")["unit_cost"]
        for name, value in lookup.items():
            current_cost[str(name)] = None if pd.isna(value) else float(value)

    changed: list[dict[str, Any]] = []
    notes_saved: dict[str, str] = {}
    cost_items = set(cleaned)
    for item_name in sorted(cost_items | set(note_updates)):
        value = cleaned[item_name] if item_name in cost_items else current_cost.get(item_name)
        note_value = note_updates.get(item_name)
        result = store.set_cost(item_name, value, source=source, note=note_value)
        if result.get("changed"):
            changed.append(result)
        elif item_name in note_updates:
            notes_saved[item_name] = note_updates[item_name]
    saved = {row["item_name"]: row["new_value"] for row in changed}
    for item_name in note_updates:
        if item_name not in notes_saved and any(r["item_name"] == item_name for r in changed):
            notes_saved[item_name] = note_updates[item_name]
    return {
        "saved": saved,
        "changed": changed,
        "notes_saved": notes_saved,
        "warnings": warnings,
        "requires_confirmation": False,
    }


def coverage_for_top_items(sales_df: pd.DataFrame, n: int) -> float:
    """Revenue coverage achieved by costing the top ``n`` items by revenue."""
    if sales_df is None or sales_df.empty:
        return 0.0
    totals = (
        sales_df.groupby("item_name")["line_total"].sum()
        .sort_values(ascending=False, kind="mergesort")
    )
    top_items = set(totals.head(n).index)
    probe = sales_df.copy()
    probe["unit_cost"] = np.where(probe["item_name"].isin(top_items), 1.0, np.nan)
    return cost_coverage_pct(probe)


def coverage(sales_df: pd.DataFrame) -> float:
    """Revenue-weighted cost coverage fraction."""
    return cost_coverage_pct(sales_df)


def gate_status(sales_df: pd.DataFrame) -> str:
    """Return ``unlocked`` at >=95% coverage, else ``locked``."""
    return "unlocked" if coverage(sales_df) >= 0.95 else "locked"


def gate_message(
    coverage_fraction: float,
    uncosted_items: int,
    threshold: float = 0.95,
) -> str:
    """Plain-language gate notice with exact percentage and uncosted count."""
    pct = f"{coverage_fraction:.2%}"
    thr = f"{threshold:.2%}"
    if coverage_fraction >= threshold:
        return f"Cost coverage: {pct} \u00b7 {thr} threshold met."
    return (
        f"Cost coverage: {pct} \u00b7 {thr} required to unlock profitability. "
        f"{int(uncosted_items):,} uncosted item(s)."
    )


def gross_profit_gated(sales_df: pd.DataFrame, expenses_df=None):
    """Gross profit; already gates at 95% coverage."""
    return gross_profit(sales_df)


def edit_history(store: Any | None = None, item_name: str | None = None) -> list:
    """Return persisted cost edit history, or an empty list without a store."""
    if store is None:
        return []
    return store.cost_history(item_name)
