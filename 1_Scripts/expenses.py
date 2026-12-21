"""Expense allocation — PRD §11.4 / Power BI `expenses_partition`.

Turns the owner's expense ledger into one row per service day so monthly,
quarterly and annual costs are spread over the actual days in their period.
This module knows nothing about charts or Streamlit.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from typing import Any

import pandas as pd

EXPENSE_DAILY_COLUMNS: list[str] = [
    "day", "month_start", "category", "detail", "amount", "daily_amount", "spread",
]

SPREAD_MODES: tuple[str, ...] = ("day", "month", "quarter", "year")


def _spread_mode(value: object) -> str:
    """Return the normalised spread mode; blank or unknown defaults to day."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "day"
    try:
        if pd.isna(value):
            return "day"
    except (TypeError, ValueError):
        pass
    mode = str(value).strip().lower()
    if mode in SPREAD_MODES:
        return mode
    return "day"


def period_bounds(anchor: date | pd.Timestamp, mode: object) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Return the inclusive first/last day for an anchor date and spread mode."""
    stamp = pd.Timestamp(anchor).normalize()
    spread = _spread_mode(mode)
    if spread == "month":
        start = stamp.to_period("M").start_time.normalize()
        end = stamp.to_period("M").end_time.normalize()
    elif spread == "quarter":
        quarter = (stamp.month - 1) // 3
        start = pd.Timestamp(stamp.year, quarter * 3 + 1, 1)
        end = start + pd.offsets.QuarterEnd(0)
    elif spread == "year":
        start = pd.Timestamp(stamp.year, 1, 1)
        end = pd.Timestamp(stamp.year, 12, 31)
    else:
        start = end = stamp
    return start, end


def daily_preview(anchor: date | pd.Timestamp, amount: float, spread: object) -> dict[str, Any]:
    """Preview how an expense spreads before it is saved.

    Returns the normalised mode, inclusive start/end dates, number of days and
    the daily amount that will be posted to OPEX.
    """
    start, end = period_bounds(anchor, spread)
    days = int((end - start).days) + 1
    total = float(amount or 0.0)
    daily = total / days if days else 0.0
    return {
        "spread": _spread_mode(spread),
        "start": start.date(),
        "end": end.date(),
        "days": days,
        "daily_amount": daily,
        "total": total,
    }


def _hashable(value: object) -> object:
    """Normalise a scalar to a stable, hashable cache-key value."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, AttributeError):
            pass
    return value


@lru_cache(maxsize=16)
def _allocate_records(records: tuple[tuple[Any, ...], ...]) -> pd.DataFrame:
    """Memoised daily expansion for a canonical tuple of expense records."""
    frames: list[pd.DataFrame] = []
    for anchor, amount, mode, category, detail in records:
        start, end = period_bounds(anchor, mode)
        days = int((end - start).days) + 1
        daily_amount = amount / days
        day_index = pd.date_range(start=start, periods=days, freq="D")
        frames.append(pd.DataFrame({
            "day": day_index.date,
            "month_start": day_index.to_period("M").start_time.date,
            "category": [category] * days,
            "detail": [detail] * days,
            "amount": [amount] * days,
            "daily_amount": [daily_amount] * days,
            "spread": [mode] * days,
        }))
    if not frames:
        return pd.DataFrame(columns=EXPENSE_DAILY_COLUMNS)
    return pd.concat(frames, ignore_index=True)[EXPENSE_DAILY_COLUMNS]


def allocate_expenses(expenses_df: pd.DataFrame | None) -> pd.DataFrame:
    """Expand ledger rows to one row per day, matching PRD §11.4 exactly.

    Rows with no date, no amount or a zero amount are excluded. A monthly
    salary is divided by the actual number of days in that month; an annual
    payment is divided by 365 or 366 days; a day expense stays on its date.
    """
    if expenses_df is None or expenses_df.empty:
        return pd.DataFrame(columns=EXPENSE_DAILY_COLUMNS)

    n = len(expenses_df)
    columns = expenses_df.columns

    def _column(name: str) -> list[object]:
        if name in columns:
            return expenses_df[name].tolist()
        return [None] * n

    raw_dates = _column("date")
    raw_amounts = _column("amount")
    spreads = _column("spread")
    categories = _column("category")
    details = _column("detail")

    valid = [
        i for i in range(n)
        if not pd.isna(raw_dates[i]) and not pd.isna(raw_amounts[i])
    ]
    if not valid:
        return pd.DataFrame(columns=EXPENSE_DAILY_COLUMNS)

    anchors = pd.to_datetime(
        pd.Series([raw_dates[i] for i in valid], dtype="object"), errors="coerce"
    ).dt.normalize()

    records: list[tuple[Any, ...]] = []
    for j, i in enumerate(valid):
        anchor = anchors.iloc[j]
        if pd.isna(anchor):
            continue
        amount = float(raw_amounts[i])
        if amount == 0:
            continue
        records.append((
            anchor,
            amount,
            _spread_mode(spreads[i]),
            _hashable(categories[i]),
            _hashable(details[i]),
        ))

    if not records:
        return pd.DataFrame(columns=EXPENSE_DAILY_COLUMNS)
    return _allocate_records(tuple(records)).copy()
