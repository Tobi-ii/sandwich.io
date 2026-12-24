"""M1 - ingestion and validation (V1-V12).

Returns an IngestResult with blocking errors, warnings, and a summary.
Never silently drops rows: every exclusion is counted and explained.
Accepts both the tidy 16-column sales CSV and a raw QuickBooks POS Sales
Detail export.
"""

from __future__ import annotations

import io
import os
from dataclasses import dataclass, field
from typing import List

import pandas as pd

from raw_export import is_xlsx_bytes, parse_excel_export, parse_raw_export
from schema import SALES_COLUMNS, validate_columns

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


def _raw_conversion_df(conversion, result: IngestResult) -> pd.DataFrame | None:
    if conversion.unparsed is not None and len(conversion.unparsed):
        result.add_blocking(
            f"V1: {len(conversion.unparsed)} raw export rows could not be read"
        )
    if conversion.receipt_mismatches is not None and len(conversion.receipt_mismatches):
        result.add_warning(
            f"V8: {len(conversion.receipt_mismatches)} receipts where item lines do not "
            "match the receipt total"
        )
    if conversion.df.empty:
        result.add_blocking("V11: raw export has no item lines")
        return None
    return conversion.df


def _read_raw(path: str, result: IngestResult) -> pd.DataFrame | None:
    # V12: encoding (CSV) or readable workbook (.xlsx)
    with open(path, "rb") as fh:
        raw_bytes = fh.read()
    if is_xlsx_bytes(raw_bytes):
        try:
            conversion = parse_excel_export(raw_bytes)
        except Exception as e:
            result.add_blocking(f"V12: Excel workbook could not be read ({e})")
            return None
        if conversion is None:
            result.add_blocking(
                "V12: Excel workbook does not contain a QuickBooks Sales Detail layout"
            )
            return None
        return _raw_conversion_df(conversion, result)
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        result.add_blocking(
            "V12: file is not valid UTF-8 or UTF-8 with BOM. Re-export it as UTF-8; "
            "Latin-1 is not accepted"
        )
        return None

    conversion = parse_raw_export(text)
    if conversion is not None:
        return _raw_conversion_df(conversion, result)

    try:
        return pd.read_csv(io.StringIO(text))
    except Exception as e:
        result.add_blocking(f"V12: cannot read file as UTF-8 ({e})")
        return None


def same_period(previous, candidate) -> bool:
    """True when two (first, last) date ranges cover the same period."""
    if previous is None or candidate is None:
        return False
    return tuple(previous) == tuple(candidate)


def _validate_frame_into(df: pd.DataFrame, source: str, result: IngestResult) -> IngestResult:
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
    df = df[[c for c in SALES_COLUMNS]].copy()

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
    neg = (df["line_total"] < 0).sum() if pd.api.types.is_numeric_dtype(df["line_total"]) else 0
    if neg:
        result.add_warning(f"V10: {neg} rows have negative line_total (refunds?)")

    # V4: qty numeric and non-zero
    if not pd.api.types.is_numeric_dtype(df["qty"]):
        result.add_blocking("V4: qty is not numeric")
    zero_qty = (df["qty"] == 0).sum() if pd.api.types.is_numeric_dtype(df["qty"]) else 0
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
    if pd.api.types.is_numeric_dtype(df["hour"]):
        bad_hour = ((df["hour"] < 0) | (df["hour"] > 23)).sum()
        if bad_hour:
            result.add_blocking(f"V7: {bad_hour} rows have hour outside 0-23")
        unusual = ((df["hour"] < 8) | (df["hour"] > 22)).sum()
        if unusual:
            result.add_warning(f"V7: {unusual} rows have hour outside the usual 8-22 range")
    else:
        result.add_blocking("V7: hour is not numeric")

    # V8: receipt totals reconcile to item lines is checked from the raw export
    # before conversion (receipt_total is intentionally not in the 16-column schema).

    # V9: categories outside known set
    unknown_cats = set(df["category"].dropna().unique()) - KNOWN_CATEGORIES
    if unknown_cats:
        result.add_warning(f"V9: unknown categories: {sorted(unknown_cats)}")

    if result.blocking:
        result.ok = False
        return result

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


def validate_frame(df: pd.DataFrame, source: str = "quickbooks") -> IngestResult:
    """Validate a canonical sales frame already in memory."""
    result = IngestResult()
    if df is None or len(df) == 0:
        result.add_blocking("V11: file has a header but no data rows")
        return result
    return _validate_frame_into(df, source, result)


def validate(path: str, source: str = "quickbooks") -> IngestResult:
    result = IngestResult()

    # V11: empty / header-only
    size = os.path.getsize(path)
    if size == 0:
        result.add_blocking("V11: file is empty")
        return result

    df = _read_raw(path, result)
    if df is None or result.blocking:
        if df is not None and len(df) == 0:
            result.add_blocking("V11: file has a header but no data rows")
        return result
    if len(df) == 0:
        result.add_blocking("V11: file has a header but no data rows")
        return result

    return _validate_frame_into(df, source, result)
