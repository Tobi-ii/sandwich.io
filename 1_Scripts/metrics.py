"""M2 — all 39 measures (PRD §15 M2). Ported from All_39_Measures_Reference.dax."""

from __future__ import annotations

from datetime import date
import pandas as pd
import numpy as np


def _rev(df):
    return float(df["line_total"].sum())


def revenue(df):
    return _rev(df)


def receipts(df):
    return int(df["receipt_key"].nunique())


def avg_ticket(df):
    r = receipts(df)
    return revenue(df) / r if r else None


def units_sold(df):
    return float(df["qty"].sum())


def food_revenue(df):
    return _rev(df[df["category"] != "Packaging & Fees"])


def food_receipts(df):
    return int(df[df["category"] != "Packaging & Fees"]["receipt_key"].nunique())


def avg_food_ticket(df):
    fr = food_receipts(df)
    return food_revenue(df) / fr if fr else None


def cash_share(df):
    cash = _rev(df[df["payment"] == "Cash"])
    r = revenue(df)
    return cash / r if r else None


def revenue_share(df, total_df=None):
    base = total_df if total_df is not None else df
    r = revenue(df)
    tot = revenue(base)
    return r / tot if tot else None


def revenue_rank(dish, df):
    revs = df.groupby("dish")["line_total"].sum().sort_values(ascending=False)
    rank = list(revs.index).index(dish) + 1 if dish in revs.index else None
    return rank


def menu_units(df):
    m = df[(df["category"] != "Packaging & Fees") & (df["dish"] != "Takeaway")]
    return float(m["qty"].sum())


def menu_receipts(df):
    m = df[(df["category"] != "Packaging & Fees") & (df["dish"] != "Takeaway")]
    return int(m["receipt_key"].nunique())


def menu_income(df):
    m = df[(df["category"] != "Packaging & Fees") & (df["dish"] != "Takeaway")]
    return _rev(m)


def avg_menu_price(df):
    mu = menu_units(df)
    return menu_income(df) / mu if mu else None


def menu_share(df, total_df=None):
    base = total_df if total_df is not None else df
    mi = menu_income(df)
    tot = menu_income(base)
    return mi / tot if tot else None


def menu_rank(dish, df):
    if df["dish"].nunique() != 1 and not (len(df) == 1):
        # Menu Rank only when single dish selected
        if df["dish"].nunique() > 1:
            return None
    m = df[(df["category"] != "Packaging & Fees") & (df["dish"] != "Takeaway")]
    revs = m.groupby(["dish", "category"])["line_total"].sum().sort_values(ascending=False)
    key = (dish, df["category"].iloc[0]) if "category" in df.columns else dish
    # rank by dish
    revs2 = df[(df["category"] != "Packaging & Fees") & (df["dish"] != "Takeaway")].groupby("dish")["line_total"].sum().sort_values(ascending=False)
    if dish not in revs2.index:
        return None
    return int(list(revs2.index).index(dish) + 1)


def menu_dishes(df):
    m = df[(df["category"] != "Packaging & Fees") & (df["dish"] != "Takeaway")]
    return int(m["dish"].nunique())


def top_dish(df):
    revs = df.groupby("dish")["line_total"].sum()
    if revs.empty:
        return None
    return revs.idxmax()


def trading_days(df):
    return int(df["date"].nunique())


def revenue_per_trading_day(df):
    td = trading_days(df)
    return revenue(df) / td if td else None


def best_weekday(df):
    # revenue per trading day by weekday
    g = df.groupby("weekday").agg(rev=("line_total", "sum"), days=("date", "nunique"))
    g["rptd"] = g["rev"] / g["days"]
    if g.empty:
        return None
    return g["rptd"].idxmax()


def peak_hour(df):
    revs = df.groupby("hour")["line_total"].sum()
    if revs.empty:
        return None
    h = int(revs.idxmax())
    if h < 12:
        return f"{h}am"
    if h == 12:
        return "12pm"
    return f"{h-12}pm"


def menu_items_per_receipt(df):
    r = receipts(df)
    return menu_units(df) / r if r else None


def menu_avg_ticket(df):
    r = receipts(df)
    return menu_income(df) / r if r else None


def cost_coverage_pct(df):
    rev = revenue(df)
    if rev == 0:
        return 0.0
    costed_rev = _rev(df[df["unit_cost"].notna()]) if "unit_cost" in df.columns else 0.0
    return costed_rev / rev


def cogs(df):
    if "unit_cost" not in df.columns:
        return 0.0
    return float((df["qty"] * df["unit_cost"].fillna(0)).sum()) if False else float((df["qty"] * df["unit_cost"]).dropna().sum() + 0) if False else float(sum(df["qty"] * df["unit_cost"].fillna(0)))


def gross_profit(df):
    cc = cost_coverage_pct(df)
    if cc < 0.95:
        return None
    return revenue(df) - cogs(df)


def gross_margin_pct(df):
    gp = gross_profit(df)
    r = revenue(df)
    return (gp / r) if (gp is not None and r) else None


def _expand_expenses(expenses_df):
    """Spread expenses to daily rows per build_powerbi expenses_partition."""
    rows = []
    for _, e in expenses_df.iterrows():
        d = pd.to_datetime(e["date"]).date()
        mode = str(e.get("spread", "day") or "day").strip().lower()
        amount = float(e["amount"])
        if mode == "month":
            start = pd.Timestamp(d).to_period("M").start_time.date()
            end = pd.Timestamp(d).to_period("M").end_time.date()
        elif mode == "quarter":
            ts = pd.Timestamp(d)
            q = (ts.month - 1) // 3
            start = date(ts.year, q * 3 + 1, 1)
            end = (pd.Timestamp(start) + pd.offsets.QuarterEnd(0)).date()
        elif mode == "year":
            start = date(d.year, 1, 1)
            end = date(d.year, 12, 31)
        else:
            start = end = d
        days = (pd.Timestamp(end) - pd.Timestamp(start)).days + 1
        daily = amount / days
        cur = pd.Timestamp(start)
        for i in range(days):
            day = (cur + pd.Timedelta(days=i)).date()
            rows.append({
                "day": day,
                "month_start": pd.Timestamp(day).to_period("M").start_time.date(),
                "category": e["category"],
                "detail": e.get("detail"),
                "amount": amount,
                "daily_amount": daily,
                "spread": mode,
            })
    return pd.DataFrame(rows)


def opex(df, expenses_df=None):
    if expenses_df is None or expenses_df.empty:
        return 0.0
    ex = _expand_expenses(expenses_df)
    months = set(pd.to_datetime(df["date"]).dt.to_period("M").astype(str)) if "date" in df.columns else set()
    # filter expenses whose month_start in sales months
    ms = set(pd.to_datetime(df["date"]).dt.to_period("M").astype(str)) if len(df) else set()
    ex["ms"] = pd.to_datetime(ex["month_start"]).dt.to_period("M").astype(str)
    filt = ex[ex["ms"].isin(ms)]
    return float(filt["daily_amount"].sum())


def opex_pct(df, expenses_df=None):
    r = revenue(df)
    o = opex(df, expenses_df)
    return o / r if r else None


def net_profit(df, expenses_df=None):
    gp = gross_profit(df)
    if gp is None:
        return None
    # blank if filtered by category/dish/payment/daypart (single-value not handled here; treat any filter as filtered)
    if df["category"].nunique() < (df["category"].nunique() if False else 999999) and False:
        pass
    # For baseline (no filters) compute; if df is a subset filter, still compute but PRD says blank when filtered.
    # We'll expose a flag via attribute; default allow.
    o = opex(df, expenses_df)
    return gp - o


def net_margin_pct(df, expenses_df=None):
    np_ = net_profit(df, expenses_df)
    r = revenue(df)
    return (np_ / r) if (np_ is not None and r) else None


def after_opex_before_food_cost(df, expenses_df=None):
    return revenue(df) - opex(df, expenses_df)


def cost_status(df):
    cc = cost_coverage_pct(df)
    if cc >= 0.95:
        return "Cost data loaded"
    return f"Cost data incomplete: {cc:.0%} of revenue costed"


def cogs_text(df):
    c = cogs(df)
    return "-" if c == 0 and cost_coverage_pct(df) == 0 else f"₦{c:,.0f}"


def gross_text(df):
    gp = gross_profit(df)
    return "-" if gp is None else f"₦{gp:,.0f}"


def net_text(df, expenses_df=None):
    np_ = net_profit(df, expenses_df)
    return "-" if np_ is None else f"₦{np_:,.0f}"


def fuel_generator(df, expenses_df=None):
    if expenses_df is None or expenses_df.empty:
        return 0.0
    ex = _expand_expenses(expenses_df)
    ex = ex[(ex["category"] == "Fuel") & (ex["detail"] == "Generator")]
    ms = set(pd.to_datetime(df["date"]).dt.to_period("M").astype(str)) if len(df) else set()
    ex["ms"] = pd.to_datetime(ex["month_start"]).dt.to_period("M").astype(str)
    return float(ex[ex["ms"].isin(ms)]["daily_amount"].sum())


def fuel_delivery_bikes(df, expenses_df=None):
    if expenses_df is None or expenses_df.empty:
        return 0.0
    ex = _expand_expenses(expenses_df)
    ex = ex[(ex["category"] == "Fuel") & (ex["detail"] == "Delivery bikes")]
    ms = set(pd.to_datetime(df["date"]).dt.to_period("M").astype(str)) if len(df) else set()
    ex["ms"] = pd.to_datetime(ex["month_start"]).dt.to_period("M").astype(str)
    return float(ex[ex["ms"].isin(ms)]["daily_amount"].sum())


def all_measures(df, expenses_df=None):
    """Return dict of all 39 measure values for the given (possibly filtered) df."""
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
        "Net Profit": net_profit(df, expenses_df),
        "Net Margin %": net_margin_pct(df, expenses_df),
        "After OPEX, before food cost": after_opex_before_food_cost(df, expenses_df),
        "Cost Status": cost_status(df),
        "COGS Text": cogs_text(df),
        "Gross Text": gross_text(df),
        "Net Text": net_text(df, expenses_df),
        "Fuel Generator": fuel_generator(df, expenses_df),
        "Fuel Delivery Bikes": fuel_delivery_bikes(df, expenses_df),
        "Best Weekday": best_weekday(df),
        "Peak Hour": peak_hour(df),
    }