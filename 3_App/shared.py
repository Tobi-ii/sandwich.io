import os
import sys
import pandas as pd
import streamlit as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "1_Scripts"))
from schema import load_sales, add_derived
from costs import apply_costs
from filters import FilterContext, apply_filters, filter_options


@st.cache_data
def load_data():
    df = add_derived(load_sales(os.path.join(ROOT, "0_Inputs", "PowerBI_Sales.csv")))
    cb = pd.read_excel(os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx"), sheet_name="Item Costs")
    ex = pd.read_excel(os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx"), sheet_name="Expenses")
    df = apply_costs(df, cb)
    return df, ex


def _reset_filter_keys(date_min=None, date_max=None):
    for key in list(st.session_state.keys()):
        if key.startswith("sel_") or key.startswith("filter_"):
            del st.session_state[key]


def _state_context(options):
    """Active filters from persisted widget state (for the expander label)."""
    date_min, date_max = options["date_min"], options["date_max"]
    picked = st.session_state.get("sel_DateRange", (date_min, date_max))
    if isinstance(picked, (tuple, list)) and len(picked) == 2:
        start, end = picked[0], picked[1]
    elif isinstance(picked, (tuple, list)) and len(picked) == 1:
        start = end = picked[0]
    elif picked is not None and not isinstance(picked, (tuple, list)):
        start = end = picked
    else:
        start, end = date_min, date_max
    return FilterContext(
        date_start=start if date_min is not None and start != date_min else None,
        date_end=end if date_max is not None and end != date_max else None,
        categories=list(st.session_state.get("sel_Categories", []) or []),
        payments=list(st.session_state.get("sel_Payments", []) or []),
        dayparts=list(st.session_state.get("sel_Dayparts", []) or []),
        weekdays=list(st.session_state.get("sel_Weekdays", []) or []),
    )


def filters(df, expand=True):
    """Render the shared, collapsible in-page filter panel and return filtered df + context (PRD FR-5)."""
    options = filter_options(df)
    date_min, date_max = options["date_min"], options["date_max"]
    active_label = f"Filters \u00b7 {_state_context(options).active_count} active"

    with st.container(key="dashboard_filters"):
        with st.expander(active_label, expanded=expand):
            cols = st.columns([1.65, 1.9, 1.35, 1.2, 1.35], gap="small")
            with cols[0]:
                if date_min is not None and date_max is not None:
                    default_range = (date_min, date_max)
                    picked = st.date_input(
                        "Date range",
                        value=default_range,
                        min_value=date_min,
                        max_value=date_max,
                        key="sel_DateRange",
                    )
                    if isinstance(picked, (tuple, list)) and len(picked) == 2:
                        range_start, range_end = picked[0], picked[1]
                    elif isinstance(picked, (tuple, list)) and len(picked) == 1:
                        range_start = range_end = picked[0]
                    elif picked is not None and not isinstance(picked, (tuple, list)):
                        range_start = range_end = picked
                    else:
                        range_start, range_end = date_min, date_max
                else:
                    range_start, range_end = None, None
            with cols[1]:
                st.multiselect("Category", options["categories"], key="sel_Categories")
            with cols[2]:
                st.multiselect("Payment", options["payments"], key="sel_Payments")
            with cols[3]:
                st.multiselect("Daypart", options["dayparts"], key="sel_Dayparts")
            with cols[4]:
                st.multiselect("Weekday", options["weekdays"], key="sel_Weekdays")

            sel_categories = st.session_state.get("sel_Categories") or []
            sel_payments = st.session_state.get("sel_Payments") or []
            sel_dayparts = st.session_state.get("sel_Dayparts") or []
            sel_weekdays = st.session_state.get("sel_Weekdays") or []

            active_start = range_start if date_min is not None and range_start != date_min else None
            active_end = range_end if date_max is not None and range_end != date_max else None
            ctx = FilterContext(
                date_start=active_start,
                date_end=active_end,
                categories=list(sel_categories),
                payments=list(sel_payments),
                dayparts=list(sel_dayparts),
                weekdays=list(sel_weekdays),
            )
            st.button(
                "Clear filters",
                key="clear_filters_btn",
                on_click=_reset_filter_keys,
            )

    fdf = apply_filters(df, ctx)
    return fdf, ctx
