"""Reusable presentation components (SANDWICH_UI_UX blueprint §15)."""

import streamlit as st


def kpi_card(label, value, delta=None, caption=None):
    """A KPI card: small label, prominent value, optional delta/caption."""
    col = st.columns([1, 1, 1, 1])
    with col[0]:
        st.metric(label, value)
    if delta:
        st.metric("", delta)
    if caption:
        st.caption(caption)


def data_table(df, title=None, caption=None):
    """Render a DataFrame as a markdown table (avoids pyarrow dependency)."""
    if title:
        st.subheader(title)
    if caption:
        st.caption(caption)
    rows = ["| " + " | ".join(df.columns.astype(str)) + " |", "|" + "|".join(["---"] * len(df.columns)) + "|"]
    for _, r in df.iterrows():
        rows.append("| " + " | ".join(str(v) for v in r.values) + " |")
    st.markdown("\n".join(rows))


def empty_state(title="No data available", body="There is no data to display for the current filters."):
    st.info(title)
    st.caption(body)