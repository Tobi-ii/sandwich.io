"""Reusable presentation components."""

import plotly.graph_objects as go
import streamlit as st
import currency as currency_lib

from theme import COLORS

_CHART_THEME = {"text": "#1E222B", "grid": "#F1F3F5", "line": "#E5E7EB", "dark": False}

def set_chart_theme(*, dark=False):
    if dark:
        _CHART_THEME.update({"text": "#F9FAFB", "grid": "rgba(75,85,99,0.45)", "line": "#4B5563", "dark": True})
    else:
        _CHART_THEME.update({"text": "#1E222B", "grid": "#F1F3F5", "line": "#E5E7EB", "dark": False})


def _kpi_html(label, value, caption=None, tone=None, small=False):
    tone_cls = f" tone-{tone}" if tone else ""
    size_cls = " small" if small else ""
    cap = f'<div class="cap">{caption}</div>' if caption else ""
    return (
        f'<div class="kpi-card"><div class="label">{label}</div>'
        f'<div class="value{tone_cls}{size_cls}">{value}</div>{cap}</div>'
    )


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
    if uncosted_items is not None and (not unlocked or uncosted_items > 0):
        extra = f'<div class="gate-extra">{int(uncosted_items):,} menu item(s) have no cost recorded.</div>'
    st.markdown(
        f'<div class="gate-panel {cls}"><div class="gate-head">{head}</div>'
        f'<div class="gate-body">{body}</div>{extra}</div>',
        unsafe_allow_html=True,
    )
    st.progress(min(max(coverage, 0.0), 1.0), text=f"{pct} of revenue costed \u00b7 target {thr}")


_CHART_COUNTER = {"n": 0}


def _chart_seq():
    _CHART_COUNTER["n"] += 1
    return _CHART_COUNTER["n"]


def peak_figure(series, horizontal=False, height=None, xaxis_labels=None, money=False):
    """One-hue bar chart with the peak bar highlighted in toast orange."""
    if series is None or (hasattr(series, "empty") and series.empty):
        return None
    peak = series.idxmax()
    colors = ["#F5C08C" if k != peak else COLORS["accent"] for k in series.index]
    labels = list(xaxis_labels) if xaxis_labels is not None else list(series.index)
    prefix = currency_lib.currency_symbol() if money else ""
    if horizontal:
        fig = go.Figure(go.Bar(y=list(series.index), x=list(series.values),
                               orientation="h", marker_color=colors,
                               hovertemplate=f"%{{y}}: {prefix}%{{x:,.0f}}<extra></extra>"))
        fig.update_yaxes(autorange="reversed")
        if money:
            fig.update_xaxes(tickprefix=prefix)
    else:
        fig = go.Figure(go.Bar(x=labels, y=list(series.values),
                               marker_color=colors,
                               hovertemplate=f"%{{x}}: {prefix}%{{y:,.0f}}<extra></extra>"))
        if money:
            fig.update_yaxes(tickprefix=prefix)
    fig.update_layout(
        showlegend=False,
        font=dict(family="Inter, system-ui, sans-serif", color=_CHART_THEME["text"], size=11),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8),
        height=height,
        bargap=0.42,
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=_CHART_THEME["line"], tickfont=dict(size=10, color=_CHART_THEME["text"]))
    fig.update_yaxes(gridcolor=_CHART_THEME["grid"], zeroline=False, linecolor=_CHART_THEME["line"], tickfont=dict(size=10, color=_CHART_THEME["text"]))
    return fig


def heatmap_figure(matrix, height=250):
    """Sequential single-hue heatmap for weekday x hour revenue."""
    if matrix is None or matrix.empty:
        return None
    fig = go.Figure(
        go.Heatmap(
            z=matrix.to_numpy(),
            x=[str(int(h)) for h in matrix.columns],
            y=list(matrix.index),
            colorscale=[[0, "#FFF7EF"], [0.5, "#F5C08C"], [1, "#E87500"]],
            colorbar=dict(thickness=10, tickfont=dict(size=9)),
            hovertemplate="%{y} %{x}:00<br>" + currency_lib.currency_symbol() + "%{z:,.0f}<extra></extra>",
        )
    )
    fig.update_layout(
        font=dict(family="Inter, system-ui, sans-serif", color=_CHART_THEME["text"], size=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8),
        height=height,
    )
    return fig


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


def empty_state(title="No data available", body="There is no data to display for the current filters."):
    st.info(title)
    st.caption(body)


def page_question(question):
    """One plain-language question at the top of each dashboard page (PRD \u00a79)."""
    st.markdown(f'<div class="page-question">{question}</div>', unsafe_allow_html=True)


def chart_empty(title, message="No data for the current filters."):
    """An explanatory empty card instead of a broken or blank chart."""
    seq = _chart_seq()
    with st.container(key=f"chart_empty_{seq}"):
        st.markdown(f'<div class="chart-title">{title}</div>', unsafe_allow_html=True)
        st.caption(message)


def _markdown_table(df):
    rows = ["| " + " | ".join(df.columns.astype(str)) + " |", "|" + "|".join(["---"] * len(df.columns)) + "|"]
    for _, r in df.iterrows():
        rows.append("| " + " | ".join(str(v) for v in r.values) + " |")
    return "\n".join(rows)


def table_card(title, df, caption=None):
    """Render a full, non-paginated table card with no internal scrollbar."""
    seq = _chart_seq()
    with st.container(key=f"card_table_{seq}"):
        st.markdown(f'<div class="chart-title">{title}</div>', unsafe_allow_html=True)
        if caption:
            st.caption(caption)
        if df is None or df.empty:
            st.caption("No data for the current filters.")
        else:
            st.markdown(_markdown_table(df), unsafe_allow_html=False)
