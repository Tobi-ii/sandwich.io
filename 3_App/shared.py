import os, sys, pandas as pd, streamlit as st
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

def filters(df, expand=False):
    st.sidebar.subheader("Filters")
    months = sorted(df["month_label"].unique()) if "month_label" in df.columns else []
    cats = sorted(df["category"].dropna().unique())
    payments = sorted(df["payment"].dropna().unique())
    dayparts = sorted(df["daypart"].dropna().unique())

    fields = [
        ("Period", months),
        ("Categories", cats),
        ("Payments", payments),
        ("Dayparts", dayparts),
    ]

    with st.expander("Filters", expanded=expand):
        for label, vals in fields:
            st.multiselect(label, vals, key="sel_" + label.replace(" ", "_"))
        if st.button("Clear filters"):
            for label, _ in fields:
                st.session_state["sel_" + label.replace(" ", "_")] = None

    sel_month = st.session_state.get("sel_Period", None)
    sel_cat = st.session_state.get("sel_Categories", None)
    sel_pay = st.session_state.get("sel_Payments", None)
    sel_dp = st.session_state.get("sel_Dayparts", None)

    parts = []
    if sel_month is not None:
        parts.append(f"Period: {', '.join(sel_month) if sel_month else 'All'}")
    if sel_cat is not None:
        parts.append(f"Categories: {', '.join(sel_cat) if sel_cat else 'All'}")
    if sel_pay is not None:
        parts.append(f"Payments: {', '.join(sel_pay) if sel_pay else 'All'}")
    if sel_dp is not None:
        parts.append(f"Dayparts: {', '.join(sel_dp) if sel_dp else 'All'}")

    if parts:
        st.caption(f"Filters \u00b7 {len(parts)} active")
    else:
        st.caption("Filters \u00b7 0 active")

    fdf = df
    if sel_month is not None and len(sel_month) > 0:
        fdf = fdf[fdf["month_label"].isin(sel_month)]
    if sel_cat is not None and len(sel_cat) > 0:
        fdf = fdf[fdf["category"].isin(sel_cat)]
    if sel_pay is not None and len(sel_pay) > 0:
        fdf = fdf[fdf["payment"].isin(sel_pay)]
    if sel_dp is not None and len(sel_dp) > 0:
        fdf = fdf[fdf["daypart"].isin(sel_dp)]
    return fdf
