"""M2 — all 39 measures (PRD §15 M2).

Python port of ``0_Inputs/All_39_Measures_Reference.dax`` and the frozen
baseline in ``0_Inputs/golden_2024.json``. This module knows nothing about
Streamlit or SQLite: it takes DataFrames and returns numbers.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from expenses import allocate_expenses

PACKAGING = "Packaging & Fees"
TAKEAWAY = "Takeaway"
DAYPARTS: tuple[str, ...] = ("Morning", "Lunch", "Afternoon", "Evening")


# ---- Internal helpers -------------------------------------------------------

def _rev(df: pd.DataFrame) -> float:
    return float(df["line_total"].sum())


def _menu_mask(df: pd.DataFrame) -> pd.Series:
    return (df["category"] != PACKAGING) & (df["dish"] != TAKEAWAY)


def _sales_months(df: pd.DataFrame | None) -> set[int]:
    """Return YYYYMM month keys present in the current sales context."""
    if df is None or df.empty:
        return set()
    if "month_no" in df.columns:
        col = df["month_no"]
        if not pd.api.types.is_numeric_dtype(col):
            col = pd.to_numeric(col, errors="coerce")
        values = col.dropna()
        if values.empty:
            return set()
        return set(values.astype("int64").unique().tolist())
    col = "month_start" if "month_start" in df.columns else "date"
    stamps = pd.to_datetime(df[col], errors="coerce")
    valid = stamps.dropna()
    return {int(y) * 100 + int(m) for y, m in zip(valid.dt.year, valid.dt.month)}


def _expense_rows_for_months(
    df: pd.DataFrame | None, expenses_df: pd.DataFrame | None
) -> pd.DataFrame:
    """Allocated daily expense rows falling in the sales months of ``df``."""
    months = _sales_months(df)
    if not months or expenses_df is None or expenses_df.empty:
        return pd.DataFrame()
    daily = allocate_expenses(expenses_df)
    if daily.empty:
        return daily
    stamp = pd.to_datetime(daily["month_start"], errors="coerce")
    keys = stamp.dt.year.astype("Int64") * 100 + stamp.dt.month.astype("Int64")
    return daily[keys.isin(months).to_numpy()]


# ---- All 39 measures --------------------------------------------------------

def revenue(df: pd.DataFrame) -> float:
    """Revenue = SUM(Sales[line_total]). Never receipt_total."""
    return _rev(df)


def receipts(df: pd.DataFrame) -> int:
    """Receipts = DISTINCTCOUNT(Sales[receipt_key])."""
    return int(df["receipt_key"].nunique())


def avg_ticket(df: pd.DataFrame) -> float | None:
    """Avg Ticket = DIVIDE(Revenue, Receipts)."""
    count = receipts(df)
    return revenue(df) / count if count else None


def units_sold(df: pd.DataFrame) -> float:
    """Units Sold = SUM(Sales[qty])."""
    return float(df["qty"].sum())


def items_per_receipt(df: pd.DataFrame) -> float | None:
    """Items per Receipt = DIVIDE(Units Sold, Receipts)."""
    count = receipts(df)
    return units_sold(df) / count if count else None


def avg_selling_price(df: pd.DataFrame) -> float | None:
    """Avg Selling Price = DIVIDE(Revenue, Units Sold)."""
    units = units_sold(df)
    return revenue(df) / units if units else None


def food_revenue(df: pd.DataFrame) -> float:
    """Food Revenue = Revenue where category <> 'Packaging & Fees'."""
    return _rev(df[df["category"] != PACKAGING])


def food_receipts(df: pd.DataFrame) -> int:
    """Food Receipts = distinct receipt_key excluding Packaging & Fees."""
    return int(df[df["category"] != PACKAGING]["receipt_key"].nunique())


def avg_food_ticket(df: pd.DataFrame) -> float | None:
    """Avg Food Ticket = DIVIDE(Food Revenue, Food Receipts)."""
    count = food_receipts(df)
    return food_revenue(df) / count if count else None


def cash_share(df: pd.DataFrame) -> float | None:
    """Cash Share = Cash revenue / Revenue."""
    total = revenue(df)
    return _rev(df[df["payment"] == "Cash"]) / total if total else None


def revenue_share(df: pd.DataFrame, total_df: pd.DataFrame | None = None) -> float | None:
    """Revenue Share = Revenue / CALCULATE(Revenue, ALLSELECTED(Sales))."""
    base = total_df if total_df is not None else df
    total = revenue(base)
    return revenue(df) / total if total else None


def revenue_rank(
    dish: str | None, df: pd.DataFrame, total_df: pd.DataFrame | None = None
) -> int | None:
    """Revenue Rank = RANKX(ALLSELECTED(Sales[dish]), Revenue, DESC)."""
    if dish is None:
        return None
    base = total_df if total_df is not None else df
    if "dish" not in base.columns or "line_total" not in base.columns:
        return None
    revs = base.groupby("dish")["line_total"].sum()
    if dish not in revs.index:
        return None
    return int(revs.rank(ascending=False, method="min").loc[dish])


def menu_units(df: pd.DataFrame) -> float:
    """Menu Units = Units Sold excluding Packaging & Fees and Takeaway."""
    return float(df.loc[_menu_mask(df), "qty"].sum())


def menu_receipts(df: pd.DataFrame) -> int:
    """Menu Receipts = distinct receipt_key on menu lines."""
    return int(df.loc[_menu_mask(df), "receipt_key"].nunique())


def avg_menu_price(df: pd.DataFrame) -> float | None:
    """Avg Menu Price = DIVIDE(Menu Income, Menu Units)."""
    units = menu_units(df)
    return menu_income(df) / units if units else None


def menu_share(df: pd.DataFrame, total_df: pd.DataFrame | None = None) -> float | None:
    """Menu Share of revenue = Menu Income / total Revenue.

    The frozen golden fixture and PRD §16.1 define this as 96.2236% for 2024
    (Menu Income ₦95,398,050 / Revenue ₦99,142,030). A filtered slice uses the
    supplied ``total_df`` as its denominator.
    """
    base = total_df if total_df is not None else df
    total = revenue(base)
    return menu_income(df) / total if total else None


def menu_rank(
    dish: str | None, df: pd.DataFrame, total_df: pd.DataFrame | None = None
) -> int | None:
    """Menu Rank = global rank of a dish by Menu Income; blank on the total row."""
    if dish is None:
        return None
    base = total_df if total_df is not None else df
    menu = base.loc[_menu_mask(base)]
    if dish not in set(menu["dish"]):
        return None
    incomes = menu.groupby("dish")["line_total"].sum()
    return int(incomes.rank(ascending=False, method="min").loc[dish])


def menu_dishes(df: pd.DataFrame) -> int:
    """Menu Dishes = DISTINCTCOUNT(dish) on menu lines."""
    return int(df.loc[_menu_mask(df), "dish"].nunique())


def top_dish(df: pd.DataFrame) -> str | None:
    """Top Dish = dish with the highest Revenue."""
    if df.empty:
        return None
    revs = df.groupby("dish")["line_total"].sum()
    if revs.empty:
        return None
    # Deterministic tie-break: highest revenue, then dish name.
    ranked = sorted(revs.items(), key=lambda kv: (-kv[1], str(kv[0])))
    return str(ranked[0][0])


def trading_days(df: pd.DataFrame) -> int:
    """Trading Days = DISTINCTCOUNT(Sales[date])."""
    return int(df["date"].nunique())


def revenue_per_trading_day(df: pd.DataFrame) -> float | None:
    """Revenue per Trading Day = DIVIDE(Revenue, Trading Days)."""
    days = trading_days(df)
    return revenue(df) / days if days else None


def menu_income(df: pd.DataFrame) -> float:
    """Menu Income = Revenue excluding Packaging & Fees and Takeaway."""
    return _rev(df.loc[_menu_mask(df)])


def menu_items_per_receipt(df: pd.DataFrame) -> float | None:
    """Menu Items per Receipt = DIVIDE(Menu Units, Receipts)."""
    count = receipts(df)
    return menu_units(df) / count if count else None


def menu_avg_ticket(df: pd.DataFrame) -> float | None:
    """Menu Avg Ticket = DIVIDE(Menu Income, Receipts)."""
    count = receipts(df)
    return menu_income(df) / count if count else None


def cost_coverage_pct(df: pd.DataFrame) -> float:
    """Cost Coverage % = Revenue on costed rows / Revenue, floored at 0."""
    total = revenue(df)
    if total == 0 or "unit_cost" not in df.columns:
        return 0.0
    costed = df["unit_cost"].notna()
    return _rev(df[costed]) / total


def cogs(df: pd.DataFrame) -> float:
    """COGS = SUMX(Sales, qty * unit_cost); blank costs are ignored, not zero-costed."""
    if "unit_cost" not in df.columns:
        return 0.0
    unit_cost = pd.to_numeric(df["unit_cost"], errors="coerce")
    return float((df["qty"] * unit_cost).sum(skipna=True))


def gross_profit(df: pd.DataFrame) -> float | None:
    """Gross Profit = Revenue - COGS, blank below 95% cost coverage."""
    if cost_coverage_pct(df) < 0.95:
        return None
    return revenue(df) - cogs(df)


def gross_margin_pct(df: pd.DataFrame) -> float | None:
    """Gross Margin % = DIVIDE(Gross Profit, Revenue)."""
    gp = gross_profit(df)
    total = revenue(df)
    return gp / total if gp is not None and total else None


def opex(df: pd.DataFrame, expenses_df: pd.DataFrame | None = None) -> float:
    """OPEX = allocated daily expenses whose month_start is in the sales context."""
    rows = _expense_rows_for_months(df, expenses_df)
    if rows.empty:
        return 0.0
    return float(rows["daily_amount"].sum())


def opex_pct(df: pd.DataFrame, expenses_df: pd.DataFrame | None = None) -> float | None:
    """OPEX % = DIVIDE(OPEX, Revenue)."""
    total = revenue(df)
    return opex(df, expenses_df) / total if total else None


def net_profit(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    filter_context: Any = None,
) -> float | None:
    """Net Profit = Gross Profit - OPEX, blank when gated or dimension-filtered."""
    gp = gross_profit(df)
    if gp is None:
        return None
    if filter_context is not None:
        blocks = getattr(filter_context, "blocks_net_profit", None)
        if callable(blocks) and blocks():
            return None
    return gp - opex(df, expenses_df)


def net_margin_pct(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    filter_context: Any = None,
) -> float | None:
    """Net Margin % = DIVIDE(Net Profit, Revenue)."""
    net = net_profit(df, expenses_df, filter_context)
    total = revenue(df)
    return net / total if net is not None and total else None


def after_opex_before_food_cost(
    df: pd.DataFrame, expenses_df: pd.DataFrame | None = None
) -> float:
    """After OPEX, before food cost = Revenue - OPEX."""
    return revenue(df) - opex(df, expenses_df)


def cost_status(df: pd.DataFrame) -> str:
    """Cost Status = unlocked message at >=95%, otherwise exact coverage notice."""
    coverage = cost_coverage_pct(df)
    if coverage >= 0.95:
        return "Cost data loaded"
    if coverage == 0:
        return "Cost data incomplete: 0% of revenue costed"
    return f"Cost data incomplete: {coverage:.2%} of revenue costed"


def cost_coverage_detail(df: pd.DataFrame) -> dict:
    """Exact coverage, uncosted item count and gate state for the UI panel."""
    coverage = cost_coverage_pct(df)
    uncosted = 0
    if "item_name" in df.columns:
        if "unit_cost" in df.columns:
            mask = df["unit_cost"].isna()
            uncosted = int(df.loc[mask, "item_name"].nunique())
        else:
            uncosted = int(df["item_name"].nunique())
    return {"coverage": coverage, "uncosted_items": uncosted, "unlocked": coverage >= 0.95}


def cogs_text(df: pd.DataFrame) -> str:
    """COGS formatted as money, or '-' when no revenue is costed."""
    if cost_coverage_pct(df) == 0:
        return "-"
    import currency as currency_lib
    return currency_lib.format_money(cogs(df))


def gross_text(df: pd.DataFrame) -> str:
    """Gross Profit formatted as money, or '-' when Gross Profit is blank."""
    gp = gross_profit(df)
    if gp is None:
        return "-"
    import currency as currency_lib
    return currency_lib.format_money(gp)


def net_text(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    filter_context: Any = None,
) -> str:
    """Net Profit formatted as money, or '-' when Net Profit is blank."""
    net = net_profit(df, expenses_df, filter_context)
    if net is None:
        return "-"
    import currency as currency_lib
    return currency_lib.format_money(net)


def fuel_generator(
    df: pd.DataFrame, expenses_df: pd.DataFrame | None = None
) -> float:
    """Fuel Generator = OPEX for expense category Fuel, detail Generator."""
    rows = _expense_rows_for_months(df, expenses_df)
    if rows.empty:
        return 0.0
    mask = (rows["category"] == "Fuel") & (rows["detail"] == "Generator")
    return float(rows.loc[mask, "daily_amount"].sum())


def fuel_delivery_bikes(
    df: pd.DataFrame, expenses_df: pd.DataFrame | None = None
) -> float:
    """Fuel Delivery Bikes = OPEX for expense category Fuel, detail Delivery bikes."""
    rows = _expense_rows_for_months(df, expenses_df)
    if rows.empty:
        return 0.0
    mask = (rows["category"] == "Fuel") & (rows["detail"] == "Delivery bikes")
    return float(rows.loc[mask, "daily_amount"].sum())


def best_weekday(df: pd.DataFrame) -> str | None:
    """Best Weekday = weekday with highest Revenue per Trading Day."""
    rptd = revenue_per_trading_day_by_weekday(df)
    if rptd.empty:
        return None
    cleaned = rptd.dropna()
    if cleaned.empty:
        return None
    return str(cleaned.idxmax())


def peak_hour(df: pd.DataFrame) -> str | None:
    """Peak Hour = hour with highest Revenue, formatted as '8am' / '12pm' / '8pm'."""
    if df.empty:
        return None
    revs = df.groupby("hour")["line_total"].sum()
    if revs.empty:
        return None
    hour = int(revs.idxmax())
    if hour < 12:
        return f"{hour}am"
    if hour == 12:
        return "12pm"
    return f"{hour - 12}pm"


def all_measures(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    filter_context: Any = None,
) -> dict[str, Any]:
    """Return all 39 measures for the supplied (possibly filtered) sales frame."""
    return {
        "Revenue": revenue(df),
        "Receipts": receipts(df),
        "Avg Ticket": avg_ticket(df),
        "Units Sold": units_sold(df),
        "Food Revenue": food_revenue(df),
        "Food Receipts": food_receipts(df),
        "Avg Food Ticket": avg_food_ticket(df),
        "Cash Share": cash_share(df),
        "Revenue Share": revenue_share(df),
        "Revenue Rank": None,
        "Menu Units": menu_units(df),
        "Menu Receipts": menu_receipts(df),
        "Avg Menu Price": avg_menu_price(df),
        "Menu Share": menu_share(df),
        "Menu Rank": None,
        "Menu Dishes": menu_dishes(df),
        "Top Dish": top_dish(df),
        "Best Weekday": best_weekday(df),
        "Peak Hour": peak_hour(df),
        "Trading Days": trading_days(df),
        "Revenue per Trading Day": revenue_per_trading_day(df),
        "Menu Income": menu_income(df),
        "Menu Items per Receipt": menu_items_per_receipt(df),
        "Menu Avg Ticket": menu_avg_ticket(df),
        "Cost Coverage %": cost_coverage_pct(df),
        "COGS": cogs(df),
        "Gross Profit": gross_profit(df),
        "Gross Margin %": gross_margin_pct(df),
        "OPEX": opex(df, expenses_df),
        "OPEX %": opex_pct(df, expenses_df),
        "Net Profit": net_profit(df, expenses_df, filter_context),
        "Net Margin %": net_margin_pct(df, expenses_df, filter_context),
        "After OPEX, before food cost": after_opex_before_food_cost(df, expenses_df),
        "Cost Status": cost_status(df),
        "COGS Text": cogs_text(df),
        "Gross Text": gross_text(df),
        "Net Text": net_text(df, expenses_df, filter_context),
        "Fuel Generator": fuel_generator(df, expenses_df),
        "Fuel Delivery Bikes": fuel_delivery_bikes(df, expenses_df),
    }


# ---- Chart series helpers (aggregations only; no measure definitions) -------

def revenue_by_month(df: pd.DataFrame | None) -> pd.Series:
    """Revenue per calendar month, in chronological order, indexed by month label."""
    if df is None or df.empty or "month_label" not in df.columns:
        return pd.Series(dtype=float)
    grouped = (
        df.groupby(["month_start", "month_label"], as_index=False)["line_total"]
        .sum()
        .sort_values("month_start")
    )
    return pd.Series(
        grouped["line_total"].to_numpy(),
        index=grouped["month_label"].to_numpy(),
        dtype=float,
    )


def revenue_by_category(df: pd.DataFrame | None) -> pd.Series:
    """Revenue by category, highest first."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    return df.groupby("category")["line_total"].sum().sort_values(ascending=False)


def revenue_by_payment(df: pd.DataFrame | None) -> pd.Series:
    """Revenue by payment method, highest first."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    return df.groupby("payment")["line_total"].sum().sort_values(ascending=False)


def revenue_by_daypart(df: pd.DataFrame | None) -> pd.Series:
    """Revenue by daypart, highest first."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    return df.groupby("daypart")["line_total"].sum().sort_values(ascending=False)


def revenue_by_hour(df: pd.DataFrame | None) -> pd.Series:
    """Revenue by trading hour, indexed by integer hour."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    return df.groupby("hour")["line_total"].sum().sort_index()


def revenue_by_weekday(df: pd.DataFrame | None) -> pd.Series:
    """Revenue by weekday name."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    return df.groupby("weekday")["line_total"].sum()


def revenue_per_trading_day_by_weekday(df: pd.DataFrame | None) -> pd.Series:
    """Average revenue per trading day for each weekday."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    grouped = df.groupby("weekday").agg(
        rev=("line_total", "sum"), days=("date", "nunique")
    )
    grouped = grouped[grouped["days"] > 0]
    return grouped["rev"] / grouped["days"]


def top_dishes_by_revenue(df: pd.DataFrame | None, top: int = 10) -> pd.Series:
    """Top dishes by compound revenue, highest first."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    return (
        df.groupby("dish")["line_total"].sum().sort_values(ascending=False).head(top)
    )


def units_by_dish(df: pd.DataFrame | None, top: int = 10) -> pd.Series:
    """Menu units by dish, highest first, excluding Packaging and Takeaway."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    menu = df.loc[_menu_mask(df)]
    return menu.groupby("dish")["qty"].sum().sort_values(ascending=False).head(top)


def gross_profit_by_dish(df: pd.DataFrame | None, top: int = 10) -> pd.Series | None:
    """Gross profit per dish. Returns None when cost coverage is below 95%."""
    if df is None or df.empty or cost_coverage_pct(df) < 0.95:
        return None
    menu = df.loc[_menu_mask(df)].copy()
    menu["_cogs"] = (menu["qty"] * menu["unit_cost"]).fillna(0.0)
    grouped = menu.groupby("dish").agg(
        rev=("line_total", "sum"), cogs=("_cogs", "sum")
    )
    grouped["gp"] = grouped["rev"] - grouped["cogs"]
    return grouped["gp"].sort_values(ascending=False).head(top)


def avg_ticket_by_payment(df: pd.DataFrame | None) -> pd.Series:
    """Average ticket by payment method."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    grouped = df.groupby("payment").agg(
        rev=("line_total", "sum"), receipts=("receipt_key", "nunique")
    )
    grouped = grouped[grouped["receipts"] > 0]
    return (grouped["rev"] / grouped["receipts"]).sort_values(ascending=False)


def opex_by_category(
    df: pd.DataFrame | None, expenses_df: pd.DataFrame | None = None
) -> pd.Series:
    """Allocated operating expenses grouped by category for the sales months."""
    rows = _expense_rows_for_months(df, expenses_df)
    if rows.empty:
        return pd.Series(dtype=float)
    return rows.groupby("category")["daily_amount"].sum().sort_values(ascending=False)


def pnl_breakdown(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    filter_context: Any = None,
) -> dict[str, float] | None:
    """P&L ladder. Returns None when gross profit is gated (coverage < 95%)."""
    gp = gross_profit(df)
    if gp is None:
        return None
    out: dict[str, float] = {
        "Revenue": revenue(df),
        "COGS": cogs(df),
        "Gross Profit": gp,
        "OPEX": opex(df, expenses_df),
    }
    net = net_profit(df, expenses_df, filter_context)
    if net is not None:
        out["Net Profit"] = net
    return out


# ---- M4 page aggregations (pure; PRD §9) -----------------------------------

def revenue_per_trading_day_by_month(df: pd.DataFrame | None) -> pd.Series:
    """Revenue per trading day by month, chronological, indexed by month label."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    grouped = (
        df.groupby(["month_start", "month_label"], as_index=False)
        .agg(revenue=("line_total", "sum"), days=("date", "nunique"))
        .sort_values("month_start")
    )
    grouped["value"] = grouped["revenue"] / grouped["days"].where(grouped["days"] > 0)
    return pd.Series(
        grouped["value"].to_numpy(dtype=float),
        index=grouped["month_label"].to_numpy(),
        dtype=float,
    )


def revenue_by_category_top(
    df: pd.DataFrame | None, top: int = 6, other_label: str = "Other"
) -> pd.Series:
    """Revenue by category, ranked; top N categories followed by one Other bar."""
    series = revenue_by_category(df)
    if len(series) <= top:
        return series
    head = series.head(top)
    other = float(series.iloc[top:].sum())
    return pd.concat([head, pd.Series([other], index=[other_label])])


def ranked_menu(df: pd.DataFrame | None) -> pd.DataFrame:
    """Ranked menu rows (dish/category) with rank, income, units, price and share."""
    columns = [
        "Menu Rank", "Dish", "Category", "Menu Income",
        "Menu Units", "Avg Menu Price", "Menu Share",
    ]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)
    menu = df.loc[_menu_mask(df)]
    if menu.empty:
        return pd.DataFrame(columns=columns)
    grouped = (
        menu.groupby(["dish", "category"], as_index=False)
        .agg(income=("line_total", "sum"), units=("qty", "sum"))
    )
    grouped = grouped.sort_values(
        ["income", "dish", "category"], ascending=[False, True, True], kind="mergesort"
    ).reset_index(drop=True)
    grouped["rank"] = grouped["income"].rank(ascending=False, method="min").astype(int)
    total = float(grouped["income"].sum())
    grouped["avg_price"] = grouped["income"] / grouped["units"].where(grouped["units"] != 0)
    grouped["share"] = grouped["income"] / total if total else 0.0
    out = pd.DataFrame({
        "Menu Rank": grouped["rank"].astype(int),
        "Dish": grouped["dish"],
        "Category": grouped["category"],
        "Menu Income": grouped["income"].astype(float),
        "Menu Units": grouped["units"].astype(float),
        "Avg Menu Price": grouped["avg_price"].astype(float),
        "Menu Share": grouped["share"].astype(float),
    })
    return out[columns]


def top_dishes_by_menu_income(df: pd.DataFrame | None, top: int = 8) -> pd.DataFrame:
    """Top dishes by Menu Income with their global Menu Rank."""
    ranked = ranked_menu(df)
    if ranked.empty:
        return ranked
    return ranked.head(top).reset_index(drop=True)


def revenue_matrix_category_payment(df: pd.DataFrame | None) -> pd.DataFrame:
    """Revenue matrix: category rows × payment columns, ranked by category total."""
    if df is None or df.empty:
        return pd.DataFrame()
    pivot = df.pivot_table(
        index="category", columns="payment", values="line_total",
        aggfunc="sum", fill_value=0.0,
    )
    category_order = pivot.sum(axis=1).sort_values(ascending=False).index
    payment_order = sorted(pivot.columns)
    pivot = pivot.reindex(index=category_order, columns=payment_order).fillna(0.0)
    pivot["Total"] = pivot.sum(axis=1)
    return pivot


def receipts_by_payment(df: pd.DataFrame | None) -> pd.Series:
    """Count of distinct receipts by payment method, highest first."""
    if df is None or df.empty:
        return pd.Series(dtype=int)
    return (
        df.groupby("payment")["receipt_key"].nunique()
        .sort_values(ascending=False)
    )


def avg_ticket_by_daypart(df: pd.DataFrame | None) -> pd.Series:
    """Average ticket by daypart, in Morning → Evening order."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    grouped = df.groupby("daypart").agg(
        revenue=("line_total", "sum"), receipts=("receipt_key", "nunique")
    )
    grouped = grouped[grouped["receipts"] > 0]
    avg = grouped["revenue"] / grouped["receipts"]
    order = [d for d in DAYPARTS if d in avg.index]
    extras = [d for d in avg.index if d not in order]
    return avg.reindex(order + extras)


def ticket_distribution(df: pd.DataFrame | None, bins: int = 10) -> pd.DataFrame:
    """Histogram of receipt totals in exactly ``bins`` equal-width bins."""
    columns = ["bin_start", "bin_end", "label", "receipts"]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)
    totals = df.groupby("receipt_key")["line_total"].sum().to_numpy(dtype=float)
    if totals.size == 0:
        return pd.DataFrame(columns=columns)
    counts, edges = np.histogram(totals, bins=bins)
    labels = [
        f"\u20a6{lo:,.0f}\u2013\u20a6{hi:,.0f}"
        for lo, hi in zip(edges[:-1], edges[1:])
    ]
    return pd.DataFrame({
        "bin_start": edges[:-1],
        "bin_end": edges[1:],
        "label": labels,
        "receipts": counts.astype(int),
    })


def revenue_by_hour_8_22(df: pd.DataFrame | None) -> pd.Series:
    """Revenue by hour for 08:00–22:00 inclusive, including zero-sale hours."""
    hours = pd.Index(range(8, 23), name="hour")
    if df is None or df.empty:
        return pd.Series(0.0, index=hours, dtype=float)
    in_range = df[(df["hour"] >= 8) & (df["hour"] <= 22)]
    series = in_range.groupby("hour")["line_total"].sum()
    return series.reindex(hours, fill_value=0.0).astype(float)


def hours_outside_range(
    df: pd.DataFrame | None, start: int = 8, end: int = 22
) -> dict[str, float]:
    """Count and revenue of lines outside the hour chart's inclusive range."""
    if df is None or df.empty:
        return {"lines": 0, "revenue": 0.0}
    mask = (df["hour"] < start) | (df["hour"] > end)
    outside = df.loc[mask]
    return {"lines": int(len(outside)), "revenue": float(outside["line_total"].sum())}


def weekday_hour_heatmap(
    df: pd.DataFrame | None, start: int = 8, end: int = 22
) -> pd.DataFrame:
    """Revenue heatmap weekday rows (Mon→Sun) × hour columns (08:00–22:00)."""
    weekdays = [
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    ]
    columns = pd.Index(range(start, end + 1), name="hour")
    if df is None or df.empty:
        return pd.DataFrame(0.0, index=weekdays, columns=columns)
    in_range = df[(df["hour"] >= start) & (df["hour"] <= end)]
    pivot = in_range.pivot_table(
        index="weekday", columns="hour", values="line_total",
        aggfunc="sum", fill_value=0.0,
    )
    return pivot.reindex(index=weekdays, columns=columns, fill_value=0.0).fillna(0.0)


def daypart_summary(df: pd.DataFrame | None) -> pd.DataFrame:
    """Daypart summary table: revenue, receipts and average ticket."""
    columns = ["Daypart", "Revenue", "Receipts", "Avg Ticket"]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)
    grouped = df.groupby("daypart").agg(
        revenue=("line_total", "sum"), receipts=("receipt_key", "nunique")
    )
    order = [d for d in DAYPARTS if d in grouped.index]
    extras = [d for d in grouped.index if d not in order]
    grouped = grouped.reindex(order + extras)
    return pd.DataFrame({
        "Daypart": grouped.index,
        "Revenue": grouped["revenue"].astype(float).to_numpy(),
        "Receipts": grouped["receipts"].astype(int).to_numpy(),
        "Avg Ticket": (
            grouped["revenue"] / grouped["receipts"].where(grouped["receipts"] > 0)
        ).to_numpy(),
    })


def pnl_by_month(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    filter_context: Any = None,
) -> pd.DataFrame:
    """Monthly P&L with ``None`` for gated cells (rendered as — by the UI)."""
    columns = ["Month", "Revenue", "COGS", "Gross Profit", "OPEX", "Net Profit"]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)
    rows: list[dict[str, Any]] = []
    months = (
        df[["month_start", "month_label"]].drop_duplicates()
        .sort_values("month_start")
    )
    expense_rows = _expense_rows_for_months(df, expenses_df)
    opex_by_month: dict[int, float] = {}
    if not expense_rows.empty:
        stamps = pd.to_datetime(expense_rows["month_start"], errors="coerce")
        keys = stamps.dt.year.astype("Int64") * 100 + stamps.dt.month.astype("Int64")
        grouped_opex = expense_rows.groupby(keys)["daily_amount"].sum()
        opex_by_month = {
            int(k): float(v) for k, v in grouped_opex.items() if pd.notna(k)
        }
    grouped_months = {
        key: group for key, group in df.groupby("month_start", sort=False)
    }
    blocked = False
    if filter_context is not None:
        blocks = getattr(filter_context, "blocks_net_profit", None)
        blocked = callable(blocks) and bool(blocks())
    for _, month in months.iterrows():
        month_df = grouped_months.get(month["month_start"])
        if month_df is None:
            month_df = df.iloc[0:0]
        gated = cost_coverage_pct(month_df) < 0.95
        cogs_value = None if gated else cogs(month_df)
        gross_value = None if gated else gross_profit(month_df)
        stamp = pd.Timestamp(month["month_start"])
        opex_value = opex_by_month.get(int(stamp.year) * 100 + int(stamp.month), 0.0)
        net_value = (
            None
            if gated or blocked or gross_value is None
            else gross_value - opex_value
        )
        rows.append({
            "Month": str(month["month_label"]),
            "Revenue": revenue(month_df),
            "COGS": cogs_value,
            "Gross Profit": gross_value,
            "OPEX": opex_value,
            "Net Profit": net_value,
        })
    return pd.DataFrame(rows, columns=columns)


def net_profit_by_month(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    filter_context: Any = None,
    pnl_table: pd.DataFrame | None = None,
) -> pd.Series | None:
    """Net profit by month, only when the context passes the 95% gate and Net is allowed."""
    if df is None or df.empty or cost_coverage_pct(df) < 0.95:
        return None
    if filter_context is not None:
        blocks = getattr(filter_context, "blocks_net_profit", None)
        if callable(blocks) and blocks():
            return None
    table = pnl_table if pnl_table is not None else pnl_by_month(df, expenses_df, filter_context)
    if table.empty or table["Net Profit"].notna().sum() == 0:
        return None
    values = table["Net Profit"].astype(float)
    return pd.Series(values.to_numpy(), index=table["Month"].to_numpy(), dtype=float)
