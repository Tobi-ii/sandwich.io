"""Expense allocation — PRD §11.4 / Power BI `expenses_partition`.

Turns the owner's expense ledger into one row per service day so monthly,
quarterly and annual costs are spread over the actual days in their period.
This module knows nothing about charts or Streamlit.
"""

from __future__ import annotations

import pandas as pd

EXPENSE_DAILY_COLUMNS: list[str] = [
    "day", "month_start", "category", "detail", "amount", "daily_amount", "spread",
]


def _spread_mode(value: object) -> str:
    """Return the normalised spread mode; blank or unknown defaults to day."""
    if pd.isna(value):
        return "day"
    mode = str(value).strip().lower()
    if mode in {"month", "quarter", "year", "day"}:
        return mode
    return "day"


def allocate_expenses(expenses_df: pd.DataFrame | None) -> pd.DataFrame:
    """Expand ledger rows to one row per day, matching PRD §11.4 exactly.

    Rows with no date, no amount or a zero amount are excluded. A monthly
    salary is divided by the actual number of days in that month; an annual
    payment is divided by 365 or 366 days; a day expense stays on its date.
    """
    if expenses_df is None or expenses_df.empty:
        return pd.DataFrame(columns=EXPENSE_DAILY_COLUMNS)

    rows: list[dict] = []
    for _, expense in expenses_df.iterrows():
        raw_amount = expense.get("amount")
        raw_date = expense.get("date")
        if pd.isna(raw_date) or pd.isna(raw_amount):
            continue
        amount = float(raw_amount)
        if amount == 0:
            continue

        anchor = pd.to_datetime(raw_date, errors="coerce")
        if pd.isna(anchor):
            continue
        anchor = anchor.normalize()
        mode = _spread_mode(expense.get("spread"))

        if mode == "month":
            start = anchor.to_period("M").start_time.normalize()
            end = anchor.to_period("M").end_time.normalize()
        elif mode == "quarter":
            quarter = (anchor.month - 1) // 3
            start = pd.Timestamp(anchor.year, quarter * 3 + 1, 1)
            end = start + pd.offsets.QuarterEnd(0)
        elif mode == "year":
            start = pd.Timestamp(anchor.year, 1, 1)
            end = pd.Timestamp(anchor.year, 12, 31)
        else:
            start = end = anchor

        days = int((end - start).days) + 1
        daily_amount = amount / days
        for offset in range(days):
            day = start + pd.Timedelta(days=offset)
            rows.append({
                "day": day.date(),
                "month_start": day.to_period("M").start_time.date(),
                "category": expense.get("category"),
                "detail": expense.get("detail"),
                "amount": amount,
                "daily_amount": daily_amount,
                "spread": mode,
            })

    if not rows:
        return pd.DataFrame(columns=EXPENSE_DAILY_COLUMNS)
    return pd.DataFrame(rows, columns=EXPENSE_DAILY_COLUMNS)
