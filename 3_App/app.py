import os, sys, hashlib
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "1_Scripts"))
from ingest import validate as _validate
from metrics import all_measures
from upload_checks import analyse_bytes

st.set_page_config(page_title="Sandwich", layout="wide")

# --- Global font / no-italics ---
st.markdown(
    "<style>html,body,.stApp,.stApp button,.stApp input,.stApp textarea{font-style:normal;}</style>",
    unsafe_allow_html=True,
)

# --- Session state defaults ---
ss = st.session_state
ss.setdefault("raw", None)
ss.setdefault("name", None)
ss.setdefault("size", 0)
ss.setdefault("fhash", None)
ss.setdefault("begun", False)
ss.setdefault("uploaded_df", None)
ss.setdefault("uploaded_ex", None)
ss.setdefault("uploaded_name", None)

SOURCE_SYSTEMS = {"QuickBooks POS": "quickbooks"}

# --- Hide sidebar until begun ---
if not ss.get("begun", False):
    st.markdown("<style>section[data-testid='stSidebar']{display:none;}</style>", unsafe_allow_html=True)

menu = st.sidebar.radio("Menu", ["Upload CSV", "Overview"]) if ss.get("begun", False) else "Upload CSV"

STEPS = ["Upload", "Review data", "Add costs", "Explore"]

def steps_html(current):
    out = []
    for i, label in enumerate(STEPS):
        cls = "done" if i < current else "current" if i == current else "todo"
        mark = "\u2713 " if i < current else ""
        cur = ' aria-current="step"' if i == current else ""
        out.append(f'<li class="{cls}"{cur}>{mark}{label}</li>')
    return '<ol class="steps">' + "".join(out) + "</ol>"

def take(f):
    raw = f.getvalue()
    h = hashlib.md5(raw).hexdigest()
    if h == ss.fhash:
        return
    ss.raw, ss.name, ss.size, ss.fhash, ss.begun = raw, f.name, len(raw), h, False
    # reset filter keys on new file
    for k in list(ss.keys()):
        if k.startswith("filter_"):
            del ss[k]
    st.rerun()

# ---- Upload branch (narrow column CSS scoped here) ----
if menu == "Upload CSV" and not ss.get("begun", False):
    st.markdown(
        """
        <style>
        .block-container { max-width:860px; padding-top:2.75rem; padding-bottom:5rem; }
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&display=swap');
        html,body,.stApp,.stApp button,.stApp input,.stApp textarea { font-family:'IBM Plex Sans',system-ui,-apple-system,'Segoe UI',sans-serif; }
        h1.brand { font-size:2.4rem; font-weight:600; letter-spacing:-0.02em; margin:0 0 .15rem; color:#1F2328; }
        p.lede { color:#6B7280; margin:0 0 1.6rem; font-size:1.02rem; }
        .stApp ol.steps { list-style:none; display:flex; margin:0 0 2rem !important; padding:0 !important; }
        .stApp ol.steps li { flex:1; padding:.55rem 0 .6rem; margin:0 .75rem 0 0 !important; border-bottom:3px solid #E3E5E8; color:#6B7280; font-size:.92rem; }
        .stApp ol.steps li.done { color:#1B7F4B; border-color:#1B7F4B; }
        .stApp ol.steps li.current { color:#1F2328; font-weight:600; border-color:#B84F08; }
        .filecard { border:1px solid #E3E5E8; border-radius:6px; padding:.8rem 1rem; margin-bottom:.4rem; }
        .filecard b { color:#1F2328; }
        .filecard span { color:#6B7280; font-size:.9rem; }
        .hero { margin:1.9rem 0 1.4rem; }
        .hero .figure { font-size:3.1rem; font-weight:600; letter-spacing:-0.02em; line-height:1.1; font-variant-numeric:tabular-nums; color:#1F2328; }
        .hero .note { color:#6B7280; margin-top:.35rem; max-width:44rem; }
        dl.facts { display:grid; grid-template-columns:1fr 1fr; gap:1.1rem 2rem; margin:0 0 2.2rem; padding:1.1rem 0 0; border-top:1px solid #E3E5E8; }
        dl.facts dt { color:#6B7280; font-size:.88rem; margin:0; }
        dl.facts dd { margin:.1rem 0 0; font-size:1.2rem; font-weight:500; font-variant-numeric:tabular-nums; color:#1F2328; }
        h2.sec { font-size:1.25rem; font-weight:600; margin:0 0 .2rem; color:#1F2328; }
        p.verdict { color:#6B7280; margin:0 0 .9rem; }
        .check { display:grid; grid-template-columns:5.2rem 1fr; gap:.6rem; padding:.7rem .9rem .7rem .8rem; border-left:3px solid #E3E5E8; margin-bottom:.45rem; background:#FAFAFB; }
        .check .tag { font-weight:600; font-size:.9rem; }
        .check .ttl { font-weight:600; color:#1F2328; }
        .check .txt { color:#6B7280; font-size:.95rem; margin-top:.1rem; }
        .check.pass { border-left-color:#1B7F4B; } .check.pass .tag { color:#1B7F4B; }
        .check.review { border-left-color:#9A6700; } .check.review .tag { color:#9A6700; }
        .check.fix { border-left-color:#C62828; } .check.fix .tag { color:#C62828; }
        .check.note { border-left-color:#4B5563; } .check.note .tag { color:#4B5563; }
        .foot { color:#6B7280; font-size:.88rem; margin-top:1.2rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<h1 class="brand">Sandwich</h1>', unsafe_allow_html=True)
    st.markdown('<p class="lede">Load a sales export and check it before you analyse it.</p>', unsafe_allow_html=True)

    # Empty state
    if ss.raw is None:
        st.markdown(steps_html(0), unsafe_allow_html=True)
        src = st.selectbox("Source system", list(SOURCE_SYSTEMS.keys()), help="Other POS systems will be added later.")
        f = st.file_uploader("Sales export (CSV)", type="csv", key="first")
        if f is not None:
            take(f)
        st.markdown('<p class="foot">The checks only flag things for review. Nothing in your file is changed or removed.</p>', unsafe_allow_html=True)
        st.stop()

    # Loaded state
    report = analyse_bytes(ss.raw)
    if ss.uploaded_df is None and report.ok_to_continue:
        res = _validate(os.path.join(ROOT, "2_Data", "_upload.csv")) if os.path.exists(os.path.join(ROOT, "2_Data", "_upload.csv")) else None
        # persist raw to temp file for ingest
        tmp = os.path.join(ROOT, "2_Data", "_upload.csv")
        os.makedirs(os.path.dirname(tmp), exist_ok=True)
        with open(tmp, "wb") as fh:
            fh.write(ss.raw)
        res = _validate(tmp)
        if res.ok:
            cb = pd.read_excel(os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx"), sheet_name="Item Costs")
            ex = pd.read_excel(os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx"), sheet_name="Expenses")
            from costs import apply_costs
            ss.uploaded_df = apply_costs(res.df, cb)
            ss.uploaded_ex = ex
    current_step = 2 if ss.begun else 1
    st.markdown(steps_html(current_step), unsafe_allow_html=True)

    st.markdown(
        f'<div class="filecard"><b>{ss.name}</b><br>'
        f'<span>QuickBooks POS export, {ss.size / 1_048_576:.1f} MB</span></div>',
        unsafe_allow_html=True,
    )
    with st.expander("Replace file"):
        f = st.file_uploader("Choose another CSV", type="csv", key="replace")
        if f is not None:
            take(f)

    s = report.summary
    if s and not ss.begun:
        def period(a, b):
            if a.year == b.year:
                return f"{a.day} {a:%b} to {b.day} {b:%b %Y}"
            return f"{a.day} {a:%b %Y} to {b.day} {b:%b %Y}"
        money = lambda x: f"\u20a6{x:,.0f}"
        note = ("Revenue before discounts. Quantity \u00d7 price equals the line total on all {:,} lines.".format(s["lines"])
                if s["totals_match"] else
                "Revenue before discounts. Some lines do not add up; see the checks below.")
        st.markdown(f'<div class="hero"><div class="figure">{money(s["revenue"])}</div>'
                    f'<div class="note">{note}</div></div>', unsafe_allow_html=True)
        st.markdown(
            '<dl class="facts">'
            f'<div><dt>Receipts</dt><dd>{s["receipts"]:,}</dd></div>'
            f'<div><dt>Sales lines</dt><dd>{s["lines"]:,}</dd></div>'
            f'<div><dt>Period</dt><dd>{period(s["first"], s["last"])}</dd></div>'
            f'<div><dt>Days with sales</dt><dd>{s["days_with_sales"]:,} of {s["days_in_range"]:,}</dd></div>'
            '</dl>',
            unsafe_allow_html=True,
        )

    n_fix = sum(c.status == "fix" for c in report.checks)
    n_rev = sum(c.status == "review" for c in report.checks)
    if n_fix:
        verdict = f"{n_fix} {'problem' if n_fix == 1 else 'problems'} to fix before you can continue."
    elif n_rev:
        verdict = f"Ready to continue. {n_rev} {'item' if n_rev == 1 else 'items'} worth a look first."
    else:
        verdict = "Ready to continue. Every check passed."

    st.markdown('<h2 class="sec">Data checks</h2>', unsafe_allow_html=True)
    st.markdown(f'<p class="verdict">{verdict}</p>', unsafe_allow_html=True)

    TAGS = {"pass": "Passed", "review": "Review", "fix": "Fix", "note": "Note"}
    st.markdown(
        "".join(
            f'<div class="check {c.status}"><div class="tag">{TAGS[c.status]}</div>'
            f'<div><div class="ttl">{c.title}</div><div class="txt">{c.detail}</div></div></div>'
            for c in report.checks
        ),
        unsafe_allow_html=True,
    )

    for i, c in enumerate(report.checks):
        if c.rows is not None and len(c.rows):
            with st.expander(f"Show {c.rows_label} ({len(c.rows):,})"):
                preview = c.rows.head(20)
                cols = list(preview.columns)
                lines = ["| " + " | ".join(str(c) for c in cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
                for _, r in preview.iterrows():
                    lines.append("| " + " | ".join(str(v) for v in r.values) + " |")
                st.markdown("\n".join(lines))
                if len(c.rows) > 20:
                    st.caption("... {} more rows in the CSV download.".format(len(c.rows)-20))
                st.download_button("Download as CSV", c.rows.to_csv(index=False).encode("utf-8-sig"),
                                   file_name=f"{c.title.lower().replace(' ', '_')}.csv", mime="text/csv",
                                   key=f"dl{i}")

    st.write("")
    st.button("Begin session", type="primary", disabled=not report.ok_to_continue,
              on_click=lambda: ss.update(begun=True))

    if ss.begun:
        st.info("Session started. Next: add operating expenses and product costs.")
    st.markdown('<p class="foot">The checks only flag things for review. Nothing in your file is changed or removed.</p>',
                unsafe_allow_html=True)
    st.stop()

# ---- Baseline / ingest fallback when no upload ----
if ss.uploaded_df is None:
    from shared import load_data
    _bdf, _bex = load_data()
    ss.uploaded_df = _bdf
    ss.uploaded_ex = _bex

# ---- After begun: render dashboard tabs ----
if ss.begun or menu == "Overview":
    from shared import filters
    from ui_components import empty_state
    df = ss.uploaded_df
    ex = ss.uploaded_ex
    fdf = filters(df, expand=True)
    if fdf.empty:
        empty_state("No data available", "There is no data to display for the current filters. Adjust or clear the filters.")
        st.stop()
    m = all_measures(fdf, ex)
    tabs = st.tabs(["Overview", "Sales", "Products", "Trading", "Payments", "Profitability"])

    def bar_peak(series, title):
        peak = series.idxmax()
        colors = ["#1f77b4" if k != peak else "#d62728" for k in series.index]
        fig = go.Figure(go.Bar(x=list(series.index), y=list(series.values), marker_color=colors))
        fig.update_layout(title=title)
        st.plotly_chart(fig, use_container_width=True)

    with tabs[0]:
        c1,c2,c3,c4 = st.columns(4)
        from ui_components import kpi_card
        kpi_card("Revenue", f"\u20a6{m['Revenue']:,.0f}")
        kpi_card("Receipts", f"{m['Receipts']:,}")
        kpi_card("Avg Ticket", f"\u20a6{m['Avg Ticket']:,.0f}" if m['Avg Ticket'] else "-")
        kpi_card("Revenue per Trading Day", f"\u20a6{m['Revenue per Trading Day']:,.0f}" if m['Revenue per Trading Day'] else "-")
        st.markdown("**Financial data completeness**")
        st.markdown(f"Current coverage: **{m['Cost Coverage %']:.1%}** of revenue costed.")
        st.markdown("Cost information is currently insufficient to establish profitability.")
        st.markdown("Profitability remains unavailable until sufficient cost information is provided.")
        st.subheader("What stands out")
        st.write(f"**Top dish: {m['Top Dish']}** — records the highest revenue among menu items.")
        st.write(f"**Best weekday: {m['Best Weekday']}** — records the highest revenue per trading day in the selected period.")
        st.write(f"**Peak hour: {m['Peak Hour']}** — records the highest revenue during the selected period.")
        st.write("Supporting explanations are based on recorded sales data. These do not establish the cause of any difference.")
        rptd = fdf.groupby("month_start").apply(lambda d: d["line_total"].sum()/d["date"].nunique()).sort_index()
        bar_peak(rptd, "Revenue per trading day by month (peak highlighted)")
        topd = fdf[fdf["category"] != "Packaging & Fees"].groupby("dish")["line_total"].sum().sort_values(ascending=False).head(8)
        top_df = topd.reset_index()
        top_df.columns = ["Dish", "Revenue"]
        from ui_components import data_table
        st.subheader("Top dishes by Menu Income")
        data_table(top_df, title=None)
        csv = fdf.to_csv(index=False).encode("utf-8")
        st.download_button("Download filtered CSV", csv, "sandwich_filtered.csv", "text/csv")

    with tabs[1]:
        from ui_components import kpi_card
        kpi_card("Revenue", f"\u20a6{m['Revenue']:,.0f}")
        kpi_card("Units Sold", f"{m['Units Sold']:,.0f}")
        kpi_card("Avg Selling Price", f"\u20a6{m['Revenue']/m['Units Sold']:.2f}" if m['Units Sold'] else "-")
        st.write("Cash Share:", f"{m['Cash Share']:.1%}" if m['Cash Share'] is not None else "-")
        bar_peak(fdf.groupby("category")["line_total"].sum().sort_values(ascending=False), "Revenue by category")
        bar_peak(fdf.groupby("dish")["line_total"].sum().sort_values(ascending=False).head(8), "Revenue by dish (top 8)")
        bar_peak(fdf.groupby("payment")["line_total"].sum(), "Revenue by payment")
        bar_peak(fdf.groupby("daypart")["line_total"].sum(), "Revenue by daypart")
        st.subheader("Category x Payment matrix")
        mat = fdf.groupby(["category","payment"])["line_total"].sum().unstack(fill_value=0)
        cols = list(mat.columns)
        rows = ["| Category | " + " | ".join(cols) + " |", "|---|" + "|".join(["---:"]*len(cols)) + "|"]
        for cat, r in mat.iterrows():
            rows.append("| " + cat + " | " + " | ".join(f"\u20a6{v:,.0f}" for v in r.values) + " |")
        st.markdown("\n".join(rows))

    with tabs[2]:
        from ui_components import kpi_card
        kpi_card("Menu Income", f"\u20a6{m['Menu Income']:,.0f}")
        kpi_card("Menu Units", f"{m['Menu Units']:,.0f}")
        kpi_card("Avg Menu Price", f"\u20a6{m['Avg Menu Price']:,.0f}" if m['Avg Menu Price'] else "-")
        kpi_card("Menu Avg Ticket", f"\u20a6{m['Menu Avg Ticket']:,.0f}" if m['Menu Avg Ticket'] else "-")
        kpi_card("Dishes Sold", f"{m['Menu Dishes']:,}")
        mdf = fdf[(fdf["category"] != "Packaging & Fees") & (fdf["dish"] != "Takeaway")]
        bar_peak(mdf.groupby("dish")["line_total"].sum().sort_values(ascending=False).head(6), "Top 6 dishes by income")
        bar_peak(mdf.groupby("dish")["qty"].sum().sort_values(ascending=False).head(6), "Top 6 meals by units")
        st.subheader("All dishes — ranked by revenue")
        agg = mdf.groupby("dish").agg(units=("qty","sum"), revenue=("line_total","sum")).sort_values("revenue", ascending=False)
        total_rev = agg["revenue"].sum()
        disp = agg.reset_index()
        disp["Avg Price"] = [ (r["revenue"]/r["units"]) if r["units"] else 0 for _, r in disp.iterrows() ]
        disp["Share"] = [ (r["revenue"]/total_rev if total_rev else 0) for _, r in disp.iterrows() ]
        disp = disp.rename(columns={"units": "Units", "revenue": "Revenue"})
        from ui_components import data_table
        data_table(disp)

    with tabs[3]:
        from ui_components import kpi_card
        kpi_card("Trading Days", f"{m['Trading Days']:,}")
        kpi_card("Revenue per Trading Day", f"\u20a6{m['Revenue per Trading Day']:,.0f}" if m['Revenue per Trading Day'] else "-")
        st.write("Best weekday:", m["Best Weekday"], "| Peak hour:", m["Peak Hour"])
        pivot = fdf.pivot_table(index="weekday", columns="hour", values="receipt_key", aggfunc="nunique", fill_value=0)
        days = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
        pivot = pivot.reindex([d for d in days if d in pivot.index])
        fig = go.Figure(go.Heatmap(z=pivot.values, x=list(pivot.columns), y=list(pivot.index), colorscale="Blues"))
        fig.update_layout(title="Receipts by weekday and hour")
        st.plotly_chart(fig, use_container_width=True)
        rows = ["| Weekday | Revenue |", "|---|---:|"]
        for w, v in fdf.groupby("weekday")["line_total"].sum().items():
            rows.append(f"| {w} | \u20a6{v:,.0f} |")
        st.markdown("\n".join(rows))
        rows = ["| Hour | Revenue |", "|---|---:|"]
        for h, v in fdf.groupby("hour")["line_total"].sum().items():
            rows.append(f"| {h} | \u20a6{v:,.0f} |")
        st.markdown("\n".join(rows))

    with tabs[4]:
        st.write("Cash Share:", f"{m['Cash Share']:.1%}" if m['Cash Share'] is not None else "-")
        rows = ["| Payment | Revenue |", "|---|---:|"]
        for p, v in fdf.groupby("payment")["line_total"].sum().items():
            rows.append(f"| {p} | \u20a6{v:,.0f} |")
        st.markdown("\n".join(rows))

    with tabs[5]:
        from ui_components import kpi_card
        kpi_card("Cost Coverage %", f"{m['Cost Coverage %']:.1%}")
        st.write("COGS:", f"\u20a6{m['COGS']:,.0f}")
        st.write("Gross Profit:", f"\u20a6{m['Gross Profit']:.0f}" if m['Gross Profit'] is not None else "-")
        st.write("Gross Margin %:", f"{m['Gross Margin %']:.1%}" if m['Gross Margin %'] is not None else "-")
        st.write("OPEX:", f"\u20a6{m['OPEX']:.0f}")
        st.write("OPEX %:", f"{m['OPEX %']:.1%}" if m['OPEX %'] is not None else "-")
        st.write("Net Profit:", f"\u20a6{m['Net Profit']:.0f}" if m['Net Profit'] is not None else "-")
        st.write("Net Margin %:", f"{m['Net Margin %']:.1%}" if m['Net Margin %'] is not None else "-")
        st.write("After OPEX, before food cost:", f"\u20a6{m['After OPEX, before food cost']:.0f}")
        st.write("Fuel (Generator):", f"\u20a6{m['Fuel Generator']:.0f}")
        st.write("Fuel (Delivery bikes):", f"\u20a6{m['Fuel Delivery Bikes']:.0f}")
        st.write("Cost Status:", m["Cost Status"])
