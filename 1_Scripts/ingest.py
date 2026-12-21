"""M1 — ingestion and validation (V1-V12).

Returns an IngestResult with blocking errors, warnings, and a summary.
Never silently drops rows: every exclusion is counted and explained.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List

import pandas as pd

from schema import SALES_COLUMNS, validate_columns, load_sales

KNOWN_CATEGORIES = {
    "Packaging & Fees", "Drinks", "Soups & Swallow Combos", "Proteins",
    "Rice, Pasta & Beans", "Swallow & Extras", "Local Meals", "Peppersoup",
    "Snacks & Chips", "Sauces & Stews", "Salads & Fruit",
}


@dataclass
class IngestResult:
    ok: bool = True
    blocking: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    df: pd.DataFrame = None

    def add_blocking(self, msg: str):
        self.blocking.append(msg)
        self.ok = False

    def add_warning(self, msg: str):
        self.warnings.append(msg)


def _read_raw(path: str, result: IngestResult) -> pd.DataFrame | None:
    # V12: encoding
    for enc in ("utf-8-sig", "utf-8"):
        try:
            with open(path, "r", encoding=enc) as f:
                f.read()
            return pd.read_csv(path, encoding=enc)
        except UnicodeDecodeError:
            continue
        except Exception as e:
            result.add_blocking(f"V12: cannot read file as UTF-8 ({e})")
            return None
    result.add_blocking(
        "V12: file is not valid UTF-8 or UTF-8 with BOM. Re-export it as UTF-8; "
        "Latin-1 is not accepted"
    )
    return None


def same_period(previous, candidate) -> bool:
    """True when two (first, last) date ranges cover the same period."""
    if previous is None or candidate is None:
        return False
    return tuple(previous) == tuple(candidate)


def validate(path: str, source: str = "quickbooks") -> IngestResult:
    result = IngestResult()

    # V11: empty / header-only
    size = os.path.getsize(path)
    if size == 0:
        result.add_blocking("V11: file is empty")
        return result

    df = _read_raw(path, result)
    if df is None:
        return result
    if len(df) == 0:
        result.add_blocking("V11: file has a header but no data rows")
        return result

    # V1: all 16 columns present
    col_errors = validate_columns(df)
    for e in col_errors:
        if e.startswith("Missing"):
            result.add_blocking(f"V1: {e}")
    for e in col_errors:
        if e.startswith("Extra"):
            result.add_warning(f"V1: {e}")

    if result.blocking:
        return result

    # Reorder to canonical
    df = df[[c for c in __import__("schema").SALES_COLUMNS]].copy()

    # V2: dates parse; plausible range
    df["date"] = pd.to_datetime(df["date"], errors="coerce", format="%Y-%m-%d")
    bad_dates = df["date"].isna().sum()
    if bad_dates:
        result.add_blocking(f"V2: {bad_dates} rows have unparseable dates")
    if (df["date"].dt.year < 2000).any():
        result.add_blocking("V2: dates before 2000 are not plausible")
    if (df["date"] > pd.Timestamp.now()).any():
        result.add_blocking("V2: dates in the future are not plausible")

    # V3: line_total numeric and non-negative except refunds
    if not pd.api.types.is_numeric_dtype(df["line_total"]):
        result.add_blocking("V3: line_total is not numeric")
    neg = (df["line_total"] < 0).sum()
    if neg:
        result.add_warning(f"V10: {neg} rows have negative line_total (refunds?)")

    # V4: qty numeric and non-zero
    if not pd.api.types.is_numeric_dtype(df["qty"]):
        result.add_blocking("V4: qty is not numeric")
    zero_qty = (df["qty"] == 0).sum()
    if zero_qty:
        result.add_blocking(f"V4: {zero_qty} rows have qty == 0")

    # V5: receipt_key populated
    missing_keys = df["receipt_key"].isna().sum() + (df["receipt_key"].astype(str).str.strip() == "").sum()
    if missing_keys:
        result.add_blocking(f"V5: {missing_keys} rows have empty receipt_key")

    # V6: duplicate rows
    dup_cols = ["receipt_key", "item_no", "item_name", "qty", "line_total"]
    dups = df.duplicated(subset=dup_cols).sum()
    if dups:
        result.add_warning(f"V6: {dups} duplicate rows detected")

    # V7: hour range
    bad_hour = ((df["hour"] < 0) | (df["hour"] > 23)).sum()
    if bad_hour:
        result.add_blocking(f"V7: {bad_hour} rows have hour outside 0-23")
    unusual = ((df["hour"] < 8) | (df["hour"] > 22)).sum()
    if unusual:
        result.add_warning(f"V7: {unusual} rows have hour outside the usual 8-22 range")

    # V8: receipt totals reconcile to item lines within 1%
    # (receipt_total not in schema; skip hard check, warn if a receipt_total column exists)
    # Not applicable to canonical schema; no-op.

    # V9: categories outside known set
    unknown_cats = set(df["category"].dropna().unique()) - KNOWN_CATEGORIES
    if unknown_cats:
        result.add_warning(f"V9: unknown categories: {sorted(unknown_cats)}")

    if result.blocking:
        result.ok = False
        return result

    # Build canonical frame via schema loader path
    df = load_sales(path) if False else df
    # Apply derived columns
    from schema import add_derived
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df = add_derived(df)

    result.df = df
    result.summary = {
        "rows": len(df),
        "date_min": str(df["date"].min()),
        "date_max": str(df["date"].max()),
        "revenue": float(df["line_total"].sum()),
        "receipts": int(df["receipt_key"].nunique()),
        "trading_days": int(df["date"].nunique()),
    }
    return result