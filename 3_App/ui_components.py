"""Reusable presentation components."""

import streamlit as st


def _kpi_html(label, value, caption=None, tone=None, small=False):
    tone_cls = f" tone-{tone}" if tone else ""
    size_cls = " small" if small else ""
    cap = f'<div class="cap">{caption}</div>' if caption else ""
    return (
        f'<div class="kpi-card"><div class="label">{label}</div>'
        f'<div class="value{tone_cls}{size_cls}">{value}</div>{cap}</div>'
    )


def kpi_card(label, value, caption=None, tone=None, small=False):
    """One KPI card rendered in the caller's container (no internal columns)."""
    st.markdown(_kpi_html(label, value, caption, tone, small), unsafe_allow_html=True)


def kpi_grid(cards, columns=4):
    """Render KPI cards in one CSS grid for uniform row/column spacing."""
    cells = "".join(_kpi_html(**card) for card in cards)
    st.markdown(
        f'<div class="kpi-grid" style="grid-template-columns:repeat({columns},minmax(0,1fr))">'
        f"{cells}</div>",
        unsafe_allow_html=True,
    )


def gate_panel(coverage, threshold=0.95, uncosted_items=None):
    """Cost-coverage status panel. Words, not colour, carry the state."""
    unlocked = coverage >= threshold
    cls = "unlocked" if unlocked else "locked"
    pct = f"{coverage:.2%}"
    thr = f"{threshold:.2%}"
    if unlocked:
        head = f"Cost coverage: {pct} \u00b7 {thr} threshold met."
        body = "Profitability measures are available."
    else:
        head = f"Cost coverage: {pct} \u00b7 {thr} required to unlock profitability."
        body = "Cost information is not yet sufficient to establish profitability."
    extra = ""
    if uncosted_items is not None and uncosted_items > 0:
        extra = f'<div class="gate-extra">{uncosted_items:,} menu item(s) have no cost recorded.</div>'
    st.markdown(
        f'<div class="gate-panel {cls}"><div class="gate-head">{head}</div>'
        f'<div class="gate-body">{body}</div>{extra}</div>',
        unsafe_allow_html=True,
    )
    st.progress(min(max(coverage, 0.0), 1.0), text=f"{pct} of revenue costed \u00b7 target {thr}")


def locked_metric(label, reason):
    """A gated metric shown as an em dash with an explanation."""
    st.markdown(f"**{label}:** \u2014")
    st.caption(reason)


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


_CHART_COUNTER = {"n": 0}


def _chart_seq():
    _CHART_COUNTER["n"] += 1
    return _CHART_COUNTER["n"]


def chart_card(title, fig, height=240, key=None):
    """A white card containing a single chart at a fixed height."""
    if fig is None:
        return
    seq = _chart_seq()
    with st.container(key=key or f"chart_{seq}"):
        st.markdown(f'<div class="chart-title">{title}</div>', unsafe_allow_html=True)
        fig.update_layout(height=height, margin=dict(l=10, r=10, t=8, b=10))
        st.plotly_chart(
            fig,
            width="stretch",
            config={"displayModeBar": False},
            key=key or f"plot_{seq}",
        )


def scroll_table(df, height=260, title=None):
    """Render a DataFrame inside a height-capped scrollable card."""
    seq = _chart_seq()
    with st.container(height=height, key=f"scroll_{seq}"):
        if title:
            st.markdown(f'<div class="chart-title">{title}</div>', unsafe_allow_html=True)
        rows = ["| " + " | ".join(df.columns.astype(str)) + " |", "|" + "|".join(["---"] * len(df.columns)) + "|"]
        for _, r in df.iterrows():
            rows.append("| " + " | ".join(str(v) for v in r.values) + " |")
        st.markdown("\n".join(rows))


def empty_state(title="No data available", body="There is no data to display for the current filters."):
    st.info(title)
    st.caption(body)
