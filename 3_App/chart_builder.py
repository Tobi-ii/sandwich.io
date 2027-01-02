from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

import currency as currency_lib

_COMPONENT = components.declare_component(
    "sandwich_chart_builder",
    path=str(Path(__file__).parent / "components" / "chart_builder"),
)

DIMENSIONS = {
    "date": "date",
    "month": "month",
    "weekday": "weekday",
    "hour": "hour",
    "daypart": "daypart",
    "category": "category",
    "item_name": "item_name",
    "payment": "payment",
    "receipt_no": "receipt_no",
}
METRICS = {
    "revenue": ("Revenue", "money"),
    "quantity": ("Quantity sold", "number"),
    "receipts": ("Receipts", "count"),
    "avg_ticket": ("Avg ticket", "money"),
    "cogs": ("COGS", "money"),
    "gross_profit": ("Gross profit", "money"),
    "net_profit": ("Net profit", "money"),
}
DEFAULT_STATE = {"x": "month", "y": "revenue", "group": "", "chartType": "bar", "agg": "sum"}


def _ensure_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "month" not in out.columns and "date" in out.columns:
        out["month"] = pd.to_datetime(out["date"], errors="coerce").dt.to_period("M").astype(str)
    if "hour" not in out.columns and "datetime" in out.columns:
        out["hour"] = pd.to_datetime(out["datetime"], errors="coerce").dt.hour
    if "weekday" not in out.columns and "date" in out.columns:
        out["weekday"] = pd.to_datetime(out["date"], errors="coerce").dt.day_name()
    if "date" in out.columns:
        out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.date.astype(str)
    if "line_cogs" not in out.columns and {"qty", "unit_cost"}.issubset(out.columns):
        out["line_cogs"] = pd.to_numeric(out["qty"], errors="coerce").fillna(0) * pd.to_numeric(out["unit_cost"], errors="coerce")
    if "gross_profit" not in out.columns and {"line_total", "line_cogs"}.issubset(out.columns):
        out["gross_profit"] = pd.to_numeric(out["line_total"], errors="coerce").fillna(0) - pd.to_numeric(out["line_cogs"], errors="coerce").fillna(0)
    return out


def _metric_series(df: pd.DataFrame, metric: str) -> pd.Series:
    if metric == "revenue":
        return pd.to_numeric(df.get("line_total"), errors="coerce")
    if metric == "quantity":
        return pd.to_numeric(df.get("qty"), errors="coerce")
    if metric == "receipts":
        return pd.Series(1, index=df.index)
    if metric == "avg_ticket":
        return pd.to_numeric(df.get("line_total"), errors="coerce")
    if metric == "cogs":
        return pd.to_numeric(df.get("line_cogs"), errors="coerce")
    if metric == "gross_profit":
        return pd.to_numeric(df.get("gross_profit"), errors="coerce")
    if metric == "net_profit":
        # Net profit is not safely allocatable to line level in all filtered views;
        # show unavailable by returning NaN.
        return pd.Series([float("nan")] * len(df), index=df.index)
    return pd.to_numeric(df.get(metric), errors="coerce")


def _aggregate(df: pd.DataFrame, x: str, y: str, group: str, agg: str) -> pd.DataFrame:
    dims = [c for c in [x, group] if c]
    if not dims:
        return pd.DataFrame()
    work = df.copy()
    work["_value"] = _metric_series(work, y)
    if y == "avg_ticket":
        # average ticket by receipt then by dimension
        receipt_key = "receipt_key" if "receipt_key" in work.columns else "receipt_no" if "receipt_no" in work.columns else None
        if receipt_key:
            base_dims = [c for c in dims if c in work.columns]
            tickets = work.groupby([receipt_key] + base_dims, dropna=False)["_value"].sum().reset_index()
            out = tickets.groupby(base_dims, dropna=False)["_value"].mean().reset_index()
        else:
            out = work.groupby(dims, dropna=False)["_value"].mean().reset_index()
    elif agg == "count" or y == "receipts":
        receipt_key = "receipt_key" if "receipt_key" in work.columns else "receipt_no" if "receipt_no" in work.columns else None
        if receipt_key:
            out = work.groupby(dims, dropna=False)[receipt_key].nunique().reset_index().rename(columns={receipt_key: "_value"})
        else:
            out = work.groupby(dims, dropna=False).size().reset_index(name="_value")
    elif agg == "avg":
        out = work.groupby(dims, dropna=False)["_value"].mean().reset_index()
    else:
        out = work.groupby(dims, dropna=False)["_value"].sum().reset_index()
    out = out.rename(columns={"_value": METRICS.get(y, (y, "number"))[0]})
    return out


def render_chart_builder(df: pd.DataFrame | None, *, store=None) -> None:
    st.markdown(
        '<div class="crm-section-head"><span class="eyebrow-text">Chart builder</span>'
        "<h2>Build your own chart</h2></div>",
        unsafe_allow_html=True,
    )
    st.caption("Drag fields from Sales / Profit / Menu / Time into the slots. The chart updates automatically.")

    initial = dict(DEFAULT_STATE)
    if store is not None:
        try:
            raw = store.get_setting("chart_builder_preset", "")
            if raw:
                import json
                saved = json.loads(raw)
                if isinstance(saved, dict):
                    initial.update({k: v for k, v in saved.items() if k in DEFAULT_STATE})
        except Exception:
            pass

    is_dark = (st.session_state.get("theme_preset") or "Sandwich") == "Midnight"
    state = _COMPONENT(state=initial, theme="dark" if is_dark else "light", key="chart_builder", default=initial, height=430)
    if not isinstance(state, dict):
        state = dict(initial)
    state = {**initial, **{k: v for k, v in state.items() if k in DEFAULT_STATE}}

    c1, c2 = st.columns([1, 5])
    with c1:
        if st.button("Save chart setup", key="save_chart_builder"):
            if store is not None:
                import json
                store.set_setting("chart_builder_preset", json.dumps(state))
                st.success("Chart setup saved.")
    with c2:
        st.caption("Saved per restaurant. Drag fields into slots to change the chart.")

    if df is None or df.empty:
        st.info("Load data to use the chart builder.")
        return

    work = _ensure_columns(df)
    x = state.get("x") or "month"
    y = state.get("y") or "revenue"
    group = state.get("group") or ""
    agg = state.get("agg") or "sum"
    chart_type = state.get("chartType") or "bar"

    if y == "net_profit":
        st.warning("Net profit is only shown as a gated total (not by line/category slice). Pick Gross profit, Revenue, or COGS for chart slices.")
        return
    if x not in work.columns:
        st.info(f"Field '{x}' is not available in this dataset.")
        return

    data = _aggregate(work, x, y, group, agg)
    if data.empty:
        st.info("No data for the selected chart setup.")
        return

    y_label = METRICS.get(y, (y, "number"))[0]
    money = METRICS.get(y, ("", ""))[1] == "money"
    symbol = currency_lib.currency_symbol()
    data = data.sort_values(by=y_label, ascending=False)

    if chart_type == "table":
        show = data.copy()
        if money:
            show[y_label] = show[y_label].map(lambda v: currency_lib.format_money(v))
        st.dataframe(show, width="stretch", hide_index=True)
        return

    if chart_type == "pie":
        names = x
        fig = px.pie(data, names=names, values=y_label)
    elif chart_type == "line":
        fig = px.line(data, x=x, y=y_label, color=group or None, markers=True)
    elif chart_type == "area":
        fig = px.area(data, x=x, y=y_label, color=group or None)
    else:
        fig = px.bar(data, x=x, y=y_label, color=group or None, barmode="group" if group else "relative")

    if money:
        fig.update_yaxes(tickprefix=symbol)
        fig.update_traces(hovertemplate=f"%{{x}}<br>{y_label}: {symbol}%{{y:,.0f}}<extra></extra>")
    fig.update_layout(margin=dict(l=10, r=10, t=10, b=10), legend_title_text="")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
