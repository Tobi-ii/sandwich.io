import os, sys
from dataclasses import dataclass, field
import pandas as pd
import streamlit as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "1_Scripts"))
from schema import load_sales, add_derived
from costs import apply_costs


@st.cache_data
def load_data():
    df = add_derived(load_sales(os.path.join(ROOT, "0_Inputs", "PowerBI_Sales.csv")))
    cb = pd.read_excel(os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx"), sheet_name="Item Costs")
    ex = pd.read_excel(os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx"), sheet_name="Expenses")
    df = apply_costs(df, cb)
    return df, ex


@dataclass
class FilterContext:
    months: list = field(default_factory=list)
    categories: list = field(default_factory=list)
    payments: list = field(default_factory=list)
    dayparts: list = field(default_factory=list)

    @property
    def active_count(self):
        return sum(bool(v) for v in (self.months, self.categories, self.payments, self.dayparts))

    def blocks_net_profit(self):
        """Net Profit is blank when Category, Dish, Payment or Daypart filters are active."""
        return bool(self.categories or self.payments or self.dayparts)

    def blocking_labels(self):
        out = []
        if self.categories:
            out.append("Category")
        if self.payments:
            out.append("Payment")
        if self.dayparts:
            out.append("Daypart")
        return out


def _month_order(df):
    if "month_start" in df.columns:
        ordered = (df[["month_start", "month_label"]].drop_duplicates()
                   .sort_values("month_start"))
        return ordered["month_label"].tolist()
    return sorted(df["month_label"].unique()) if "month_label" in df.columns else []


def filters(df, expand=False):
    """Render the persistent filter rail in the sidebar and return filtered df + context."""
    st.sidebar.subheader("Filters")
    months = _month_order(df)
    cats = sorted(df["category"].dropna().unique())
    payments = sorted(df["payment"].dropna().unique())
    dayparts = sorted(df["daypart"].dropna().unique())

    fields = [
        ("Period", months, "sel_Period"),
        ("Category", cats, "sel_Categories"),
        ("Payment", payments, "sel_Payments"),
        ("Daypart", dayparts, "sel_Dayparts"),
    ]

    with st.sidebar.container():
        for label, vals, key in fields:
            st.multiselect(label, vals, key=key)

        sel = {key: st.session_state.get(key) or [] for _, _, key in fields}
        active = sum(bool(v) for v in sel.values())
        st.caption(f"Filters \u00b7 {active} active")
        if st.button("Clear filters", use_container_width=True):
            for _, _, key in fields:
                st.session_state[key] = []
            st.rerun()

    ctx = FilterContext(
        months=sel["sel_Period"],
        categories=sel["sel_Categories"],
        payments=sel["sel_Payments"],
        dayparts=sel["sel_Dayparts"],
    )

    fdf = df
    if ctx.months:
        fdf = fdf[fdf["month_label"].isin(ctx.months)]
    if ctx.categories:
        fdf = fdf[fdf["category"].isin(ctx.categories)]
    if ctx.payments:
        fdf = fdf[fdf["payment"].isin(ctx.payments)]
    if ctx.dayparts:
        fdf = fdf[fdf["daypart"].isin(ctx.dayparts)]
    return fdf, ctx
