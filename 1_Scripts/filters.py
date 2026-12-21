"""Shared dashboard filter state and application (PRD FR-5)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

import pandas as pd

WEEKDAYS: tuple[str, ...] = (
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
)


@dataclass
class FilterContext:
    """Active shared filters for the six dashboard pages."""

    date_start: date | None = None
    date_end: date | None = None
    categories: list[str] = field(default_factory=list)
    payments: list[str] = field(default_factory=list)
    dayparts: list[str] = field(default_factory=list)
    weekdays: list[str] = field(default_factory=list)

    @property
    def active_count(self) -> int:
        return sum(
            bool(value)
            for value in (
                self.date_start is not None or self.date_end is not None,
                self.categories,
                self.payments,
                self.dayparts,
                self.weekdays,
            )
        )

    def blocks_net_profit(self) -> bool:
        """Net Profit is blank when sliced by category, payment or daypart."""
        return bool(self.categories or self.payments or self.dayparts)

    def blocking_labels(self) -> list[str]:
        out: list[str] = []
        if self.categories:
            out.append("Category")
        if self.payments:
            out.append("Payment")
        if self.dayparts:
            out.append("Daypart")
        return out


def filter_options(df: pd.DataFrame) -> dict[str, Any]:
    """Return options and date bounds for the shared filter controls."""
    if df is None or df.empty:
        return {
            "date_min": None,
            "date_max": None,
            "categories": [],
            "payments": [],
            "dayparts": [],
            "weekdays": [],
        }
    dates = pd.to_datetime(df["date"], errors="coerce").dropna()
    return {
        "date_min": dates.min().date() if not dates.empty else None,
        "date_max": dates.max().date() if not dates.empty else None,
        "categories": sorted(df["category"].dropna().astype(str).unique()),
        "payments": sorted(df["payment"].dropna().astype(str).unique()),
        "dayparts": sorted(df["daypart"].dropna().astype(str).unique()),
        "weekdays": [day for day in WEEKDAYS if day in set(df["weekday"].dropna().astype(str))],
    }


def apply_filters(df: pd.DataFrame, ctx: FilterContext | None) -> pd.DataFrame:
    """Apply all five shared filters to a sales frame, preserving every row."""
    if df is None or df.empty:
        return df.copy() if df is not None else pd.DataFrame()
    if ctx is None:
        return df.copy()

    out = df
    if ctx.date_start is not None or ctx.date_end is not None:
        row_dates = pd.to_datetime(out["date"], errors="coerce").dt.date
        if ctx.date_start is not None:
            out = out[row_dates >= ctx.date_start]
            row_dates = row_dates.loc[out.index]
        if ctx.date_end is not None:
            out = out[row_dates <= ctx.date_end]
    if ctx.categories:
        out = out[out["category"].isin(ctx.categories)]
    if ctx.payments:
        out = out[out["payment"].isin(ctx.payments)]
    if ctx.dayparts:
        out = out[out["daypart"].isin(ctx.dayparts)]
    if ctx.weekdays:
        out = out[out["weekday"].isin(ctx.weekdays)]
    return out.reset_index(drop=True)
