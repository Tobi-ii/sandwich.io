"""M4 — data builders for the six dashboard pages (PRD §9).

Pure aggregation only; Streamlit rendering lives in ``3_App``. Keeping the
page datasets here makes filter propagation and consistency testable without a
browser.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

import metrics as M
from filters import WEEKDAYS, FilterContext

PAGE_NAMES: tuple[str, ...] = (
    "Overview", "Sales", "Menu", "Customers", "Operations", "Profitability",
)


def _measures(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None,
    ctx: FilterContext | None,
    measures: dict[str, Any] | None,
) -> dict[str, Any]:
    return measures if measures is not None else M.all_measures(df, expenses_df, ctx)


def overview_data(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    ctx: FilterContext | None = None,
    measures: dict[str, Any] | None = None,
) -> dict[str, Any]:
    m = _measures(df, expenses_df, ctx, measures)
    top_dishes = M.top_dishes_by_menu_income(df, top=8)
    return {
        "measures": m,
        "coverage": M.cost_coverage_detail(df),
        "revenue_by_month": M.revenue_per_trading_day_by_month(df),
        "revenue_by_category": M.revenue_by_category_top(df, top=6),
        "revenue_by_payment": M.revenue_by_payment(df),
        "top_dishes": top_dishes,
    }


def sales_data(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    ctx: FilterContext | None = None,
    measures: dict[str, Any] | None = None,
) -> dict[str, Any]:
    m = _measures(df, expenses_df, ctx, measures)
    return {
        "measures": m,
        "avg_selling_price": M.avg_selling_price(df),
        "revenue_by_category": M.revenue_by_category(df),
        "revenue_by_dish": M.top_dishes_by_revenue(df, top=8),
        "revenue_by_payment": M.revenue_by_payment(df),
        "revenue_by_daypart": M.revenue_by_daypart(df).reindex(M.DAYPARTS).fillna(0.0),
        "category_payment_matrix": M.revenue_matrix_category_payment(df),
    }


def menu_data(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    ctx: FilterContext | None = None,
    measures: dict[str, Any] | None = None,
) -> dict[str, Any]:
    m = _measures(df, expenses_df, ctx, measures)
    ranked = M.ranked_menu(df)
    top_by_income = ranked.head(8).reset_index(drop=True) if not ranked.empty else ranked
    if top_by_income.empty:
        top_income_series = pd.Series(dtype=float)
    else:
        labels = top_by_income["Dish"].astype(str)
        if labels.duplicated().any():
            labels = labels + " \u00b7 " + top_by_income["Category"].astype(str)
        top_income_series = pd.Series(
            top_by_income["Menu Income"].to_numpy(dtype=float),
            index=labels,
            dtype=float,
        )
    return {
        "measures": m,
        "top_by_income": top_by_income,
        "top_income_series": top_income_series,
        "top_by_units": M.units_by_dish(df, top=8),
        "ranked_menu": ranked,
        "menu_share_total": float(ranked["Menu Share"].sum()) if not ranked.empty else 0.0,
    }


def customers_data(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    ctx: FilterContext | None = None,
    measures: dict[str, Any] | None = None,
) -> dict[str, Any]:
    m = _measures(df, expenses_df, ctx, measures)
    return {
        "measures": m,
        "items_per_receipt": M.items_per_receipt(df),
        "receipts_by_payment": M.receipts_by_payment(df),
        "avg_ticket_by_daypart": M.avg_ticket_by_daypart(df),
        "ticket_distribution": M.ticket_distribution(df, bins=10),
    }


def operations_data(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    ctx: FilterContext | None = None,
    measures: dict[str, Any] | None = None,
) -> dict[str, Any]:
    m = _measures(df, expenses_df, ctx, measures)
    weekday_series = M.revenue_per_trading_day_by_weekday(df)
    return {
        "measures": m,
        "weekday_per_trading_day": weekday_series.reindex(
            [d for d in WEEKDAYS if d in weekday_series.index]
        ),
        "revenue_by_hour": M.revenue_by_hour_8_22(df),
        "outside_hours": M.hours_outside_range(df, start=8, end=22),
        "weekday_hour_heatmap": M.weekday_hour_heatmap(df, start=8, end=22),
        "daypart_summary": M.daypart_summary(df),
    }


def profitability_data(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    ctx: FilterContext | None = None,
    measures: dict[str, Any] | None = None,
) -> dict[str, Any]:
    m = _measures(df, expenses_df, ctx, measures)
    pnl_table = M.pnl_by_month(df, expenses_df, ctx)
    return {
        "measures": m,
        "coverage": M.cost_coverage_detail(df),
        "pnl_by_month": pnl_table,
        "net_profit_by_month": M.net_profit_by_month(
            df, expenses_df, ctx, pnl_table=pnl_table
        ),
        "opex_by_category": M.opex_by_category(df, expenses_df),
    }


PAGE_BUILDERS = {
    "Overview": overview_data,
    "Sales": sales_data,
    "Menu": menu_data,
    "Customers": customers_data,
    "Operations": operations_data,
    "Profitability": profitability_data,
}


def build_page_data(
    page: str,
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    ctx: FilterContext | None = None,
    measures: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the dataset for one of the six pages."""
    try:
        builder = PAGE_BUILDERS[page]
    except KeyError as exc:
        raise ValueError(f"Unknown dashboard page: {page}") from exc
    return builder(df, expenses_df, ctx, measures)
