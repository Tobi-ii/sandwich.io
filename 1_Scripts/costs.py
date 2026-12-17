"""M3 — cost book, expenses and the 95% gate."""

from __future__ import annotations

import pandas as pd
from metrics import cost_coverage_pct


def load_cost_book(path: str, sheet: str = "Item Costs") -> pd.DataFrame:
    return pd.read_excel(path, sheet_name=sheet)


def apply_costs(sales_df: pd.DataFrame, cost_book: pd.DataFrame) -> pd.DataFrame:
    """Attach unit_cost to sales via item_name lookup. Blank = uncosted (NaN)."""
    out = sales_df.copy()
    cb = cost_book[["item_name", "unit_cost"]].drop_duplicates("item_name")
    out = out.merge(cb, on="item_name", how="left", suffixes=("", "_book"))
    if "unit_cost_book" in out.columns:
        out["unit_cost"] = out["unit_cost_book"]
        out = out.drop(columns=["unit_cost_book"])
    # ensure blank stays NaN, not 0
    out["unit_cost"] = pd.to_numeric(out["unit_cost"], errors="coerce")
    return out


def coverage(sales_df: pd.DataFrame) -> float:
    return cost_coverage_pct(sales_df)


def gate_status(sales_df: pd.DataFrame) -> str:
    cc = coverage(sales_df)
    if cc >= 0.95:
        return "unlocked"
    return "locked"


def gross_profit_gated(sales_df: pd.DataFrame, expenses_df=None):
    from metrics import gross_profit
    return gross_profit(sales_df)  # already gates at 0.95


def negative_margin_items(sales_df: pd.DataFrame) -> pd.DataFrame:
    if "unit_cost" not in sales_df.columns:
        return pd.DataFrame()
    d = sales_df.copy()
    d["unit_margin"] = d["unit_price"] - d["unit_cost"]
    return d[d["unit_margin"] < 0][["item_name", "unit_price", "unit_cost", "unit_margin"]].drop_duplicates()


def edit_history() -> list:
    # in-memory placeholder; persistence wired in M4 (SQLite)
    return []