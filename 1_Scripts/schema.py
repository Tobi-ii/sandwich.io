"""M0 — input schema contract for the Sandwich POS sales export.

The 16 columns, names, order and dtypes defined in PRD.md §11.1. This module is
the single source of truth for the sales input contract: no other code should
hard-code the column list.
"""

from __future__ import annotations

import pandas as pd

# Ordered list of the 16 input columns (PRD §11.1).
SALES_COLUMNS: list[str] = [
    "date", "time", "receipt", "receipt_key", "payment", "item_no",
    "item_name", "category", "dish", "size_code", "size_meaning", "qty",
    "unit_price", "line_total", "hour", "daypart",
]

# pandas dtypes applied on read. Text columns stay object; numeric columns are
# float where the spec allows blanks (none here, but keeps the contract explicit).
SALES_DTYPES: dict[str, str] = {
    "date": "str",
    "time": "str",
    "receipt": "int64",
    "receipt_key": "str",
    "payment": "str",
    "item_no": "int64",
    "item_name": "str",
    "category": "str",
    "dish": "str",
    "size_code": "str",
    "size_meaning": "str",
    "qty": "float64",
    "unit_price": "float64",
    "line_total": "float64",
    "hour": "int64",
    "daypart": "str",
}

# Derived columns added during processing (PRD §11.1 "Derived during processing").
DERIVED_COLUMNS: list[str] = [
    "year", "month_start", "month_no", "month_label", "weekday", "weekday_no",
    "hour_time",
]


def validate_columns(df: pd.DataFrame) -> list[str]:
    """Return a list of validation errors (empty if the contract holds)."""
    errors: list[str] = []
    if list(df.columns) != SALES_COLUMNS:
        missing = [c for c in SALES_COLUMNS if c not in df.columns]
        extra = [c for c in df.columns if c not in SALES_COLUMNS]
        if missing:
            errors.append(f"Missing columns: {missing}")
        if extra:
            errors.append(f"Extra columns (ignored with warning): {extra}")
        # Order check only when the set matches.
        if not missing and not extra and list(df.columns) != SALES_COLUMNS:
            errors.append("Column order does not match §11.1")
    return errors


def load_sales(path: str) -> pd.DataFrame:
    """Load a POS sales export and apply the M0 contract.

    Raises ValueError if required columns are missing.
    """
    df = pd.read_csv(path)
    errors = validate_columns(df)
    hard = [e for e in errors if e.startswith("Missing")]
    if hard:
        raise ValueError("; ".join(hard))
    # Reorder to canonical order when possible.
    present = [c for c in SALES_COLUMNS if c in df.columns]
    df = df[present].copy()
    # Parse date.
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
    # Cast dtypes defensively.
    for col, dt in SALES_DTYPES.items():
        if col in df.columns and col != "date":
            try:
                df[col] = df[col].astype(dt)
            except (ValueError, TypeError):
                pass
    return df


def add_derived(df: pd.DataFrame) -> pd.DataFrame:
    """Add the derived columns from PRD §11.1."""
    out = df.copy()
    d = pd.to_datetime(out["date"])
    out["year"] = d.dt.year
    out["month_start"] = d.dt.to_period("M").dt.start_time.dt.date
    out["month_no"] = d.dt.year * 100 + d.dt.month
    out["month_label"] = d.dt.strftime("%b %Y")
    out["weekday"] = d.dt.day_name()
    out["weekday_no"] = d.dt.weekday + 1  # Monday=1
    out["hour_time"] = pd.to_datetime(out["hour"].astype(str) + ":00", format="%H:%M").dt.time
    return out
