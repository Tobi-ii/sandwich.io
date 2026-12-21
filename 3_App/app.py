import os, sys, hashlib, hmac, html
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "1_Scripts"))

from ingest import validate as _validate, same_period
from metrics import (
    all_measures, cost_coverage_detail,
    revenue_by_month, revenue_by_daypart, units_by_dish,
    gross_profit_by_dish, avg_ticket_by_payment, opex_by_category,
    pnl_breakdown,
)
from upload_checks import analyse_bytes, add_blocking_checks
from theme import CSS, COLORS
from demo_data import build_demo_data

st.set_page_config(page_title="Sandwich", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("raw", None)
ss.setdefault("name", None)
ss.setdefault("size", 0)
ss.setdefault("fhash", None)
ss.setdefault("upload_period", None)
ss.setdefault("pending_upload", None)
ss.setdefault("upload_history", [])
ss.setdefault("reupload_open", False)
ss.setdefault("begun", False)
ss.setdefault("step", 0)
ss.setdefault("uploaded_df", None)
ss.setdefault("uploaded_ex", None)
ss.setdefault("authed", False)
ss.setdefault("expenses", [])
ss.setdefault("accounts", {})
ss.setdefault("user", None)
ss.setdefault("plan", None)
ss.setdefault("page", "Home")
ss.setdefault("account_mode", "Sign in")
ss.setdefault("pending_signup", None)
ss.setdefault("pending_plan", None)
ss.setdefault("checkout", False)
ss.setdefault("billing_period", "Monthly")

SOURCE_SYSTEMS = {"QuickBooks POS": "quickbooks"}
CATEGORIES = ["Salaries & Wages", "Rent & Property", "Utilities", "Fuel", "Miscellaneous"]

PLANS = {
    "Starter": {
        "price": 25000,
        "blurb": "For one outlet getting started.",
        "features": ["1 outlet", "Upload POS CSV", "All six dashboards", "Cost book & expenses"],
    },
    "Growth": {
        "price": 60000,
        "blurb": "For growing restaurants that track profit.",
        "features": ["Up to 3 outlets", "Unlimited uploads", "All six dashboards", "Cost book & P&L", "Download filtered CSV"],
    },
    "Pro": {
        "price": 120000,
        "blurb": "For multi-location operators.",
        "features": ["Unlimited outlets", "Priority support", "Everything in Growth", "Monthly review pack"],
    },
}

BRAND_SVG = """
<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <path d="M3.5 9.2a8.5 8.5 0 0 1 17 0h-17Z" fill="white" opacity=".96"/>
  <path d="M4 12.1h16" stroke="white" stroke-width="1.7" stroke-linecap="round" opacity=".9"/>
  <path d="M4 14.9h16" stroke="white" stroke-width="1.7" stroke-linecap="round" opacity=".9"/>
  <path d="M4.8 17.7h14.4a3.2 3.2 0 0 1-3.2 2.6H8a3.2 3.2 0 0 1-3.2-2.6Z" fill="white" opacity=".96"/>
</svg>
"""


@st.cache_data(show_spinner=False)
def demo_dataset():
    return build_demo_data()


def logo_html(footer=False):
    cls = "brand-lockup footer-brand" if footer else "brand-lockup"
    return (f'<div class="{cls}"><span class="brand-icon">{BRAND_SVG}</span>'
            f'<span class="brand-word">sandwich</span></div>')


def navigate(page):
    ss.page = page
    st.rerun()


def clear_filters():
    for k in list(ss.keys()):
        if k.startswith("sel_") or k.startswith("filter_"):
            del ss[k]


def sign_out():
    accounts = dict(ss.get("accounts", {}))
    for k in list(ss.keys()):
        del ss[k]
    ss.accounts = accounts
    st.rerun()


def plan_price(name, period=None):
    base = PLANS[name]["price"]
    period = period or ss.get("billing_period", "Monthly")
    return int(round(base * 0.8)) if period == "Annual" else base


def page_style(kind="app"):
    """Public pages get the light dot-grid canvas; dashboards stay neutral."""
    if kind == "public":
        st.markdown(
            "<style>.stApp{background-color:#FFFFFF;background-image:radial-gradient(#E3E6EA 1px,transparent 1px);"
            "background-size:26px 26px;background-attachment:fixed;}</style>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            "<style>.stApp{background-color:#F6F7F9;background-image:none;}</style>",
            unsafe_allow_html=True,
        )


def top_nav():
    with st.container(key="site_header"):
        cols = st.columns([2.15, 0.9, 1.05, 0.95, 1.0, 1.35], vertical_alignment="center", gap="small")
        with cols[0]:
            st.markdown(logo_html(), unsafe_allow_html=True)
        for idx, page_name in ((1, "Home"), (2, "Analytics"), (3, "Pricing")):
            with cols[idx]:
                active = ss.page == page_name
                key = f"navactive_{page_name}" if active else f"nav_{page_name}"
                if st.button(page_name, key=key, width="stretch"):
                    navigate(page_name)
        if ss.get("authed", False):
            with cols[4]:
                active = ss.page == "Workspace"
                key = "navactive_Workspace" if active else "nav_Workspace"
                if st.button("My Data", key=key, width="stretch"):
                    navigate("Workspace")
            with cols[5]:
                if st.button("Sign out", key="nav_signout", width="stretch"):
                    sign_out()
        else:
            with cols[4]:
                if st.button("Sign in", key="nav_signin", width="stretch"):
                    ss.account_mode = "Sign in"
                    navigate("Account")
            with cols[5]:
                if st.button("Get started", key="nav_launch", width="stretch"):
                    ss.account_mode = "Create account"
                    ss.checkout = False
                    navigate("Account")


def site_footer():
    with st.container(key="site_footer"):
        st.markdown(
            f'<div class="footer-inner">{logo_html(footer=True)}'
            '<div class="footer-copy">&copy; 2026 Sandwich &middot; Restaurant intelligence for independent kitchens.'
            ' &nbsp;Demo build &mdash; no real payments are taken.</div></div>',
            unsafe_allow_html=True,
        )


def peak_fig(series, horizontal=False, height=None):
    """One-colour bar chart with the peak bar highlighted in toast orange."""
    if series is None or (hasattr(series, "empty") and series.empty):
        return None
    peak = series.idxmax()
    colors = ["#F5C08C" if k != peak else COLORS["accent"] for k in series.index]
    if horizontal:
        fig = go.Figure(go.Bar(y=list(series.index), x=list(series.values),
                               orientation="h", marker_color=colors,
                               hovertemplate="%{y}: %{x:,.0f}<extra></extra>"))
        fig.update_yaxes(autorange="reversed")
    else:
        fig = go.Figure(go.Bar(x=list(series.index), y=list(series.values),
                               marker_color=colors,
                               hovertemplate="%{x}: %{y:,.0f}<extra></extra>"))
    fig.update_layout(
        showlegend=False,
        font=dict(family="Inter, system-ui, sans-serif", color=COLORS["ink"], size=11),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        margin=dict(l=8, r=8, t=8, b=8),
        height=height,
        bargap=0.42,
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor="#E5E7EB", tickfont=dict(size=10))
    fig.update_yaxes(gridcolor="#F1F3F5", zeroline=False, linecolor="#E5E7EB", tickfont=dict(size=10))
    return fig


STEPS = ["Upload", "Review data", "Add costs", "Explore"]


def steps_html(current):
    out = []
    for i, label in enumerate(STEPS):
        cls = "done" if i < current else "current" if i == current else "todo"
        mark = "\u2713 " if i < current else ""
        cur = ' aria-current="step"' if i == current else ""
        out.append(f'<li class="{cls}"{cur}>{mark}{label}</li>')
    return '<ol class="steps">' + "".join(out) + "</ol>"


def _period_label(period):
    if not period:
        return ""
    a, b = period
    if a.year == b.year:
        return f"{a.day} {a:%b} to {b.day} {b:%b %Y}"
    return f"{a.day} {a:%b %Y} to {b.day} {b:%b %Y}"


def _accept_upload(raw, name, h, period=None):
    ss.raw, ss.name, ss.size, ss.fhash = raw, name, len(raw), h
    ss.upload_period = period
    ss.begun, ss.step = False, 0
    ss.uploaded_df = None
    ss.uploaded_ex = None
    ss.expenses = []
    ss.reupload_open = False
    clear_filters()


def take(f, prompt_same_period=False):
    raw = f.getvalue()
    h = hashlib.md5(raw).hexdigest()
    if h == ss.fhash:
        return
    report = analyse_bytes(raw)
    period = None
    if report.ok_to_continue and report.summary:
        period = (report.summary["first"], report.summary["last"])
    if prompt_same_period and ss.raw is not None and same_period(ss.upload_period, period):
        ss.pending_upload = {"raw": raw, "name": f.name, "size": len(raw), "hash": h, "period": period}
        ss.reupload_open = False
        st.rerun()
        return
    _accept_upload(raw, f.name, h, period)
    st.rerun()


# ---- Public pages ----

def render_home():
    st.markdown(
        """
        <div class="home-hero">
          <div class="hero-pill"><span class="dot"></span>Business Intelligence, Unpacked</div>
          <h1 class="hero-title">See what's actually <span class="accent">inside</span> your numbers.</h1>
          <p class="hero-sub">Upload your restaurant POS sales, add unit costs, and see exactly where
          revenue, margin, and operating cost are hiding. Six clear dashboards, built for independent kitchens.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c1, c2, c3, c4 = st.columns([1.55, 1.15, 1.15, 1.55], vertical_alignment="center", gap="small")
    with c2:
        if st.button("Start free 14-day trial", key="home_cta_primary", width="stretch"):
            ss.pending_plan = "Growth"
            ss.account_mode = "Create account"
            ss.checkout = False
            navigate("Account")
    with c3:
        if st.button("Explore live analytics \u2192", key="home_cta_secondary", width="stretch"):
            navigate("Analytics")

    df_demo, ex_demo = demo_dataset()
    m = all_measures(df_demo, ex_demo)
    monthly = revenue_by_month(df_demo)
    gm = f"{m['Gross Margin %']:.1%}" if m["Gross Margin %"] is not None else "\u2014"
    np_ = f"\u20a6{m['Net Profit']:,.0f}" if m["Net Profit"] is not None else "\u2014"
    top = m["Top Dish"] or "\u2014"

    with st.container(key="home_preview"):
        st.markdown(
            """
            <div class="browser-bar">
              <div class="browser-dots"><span></span><span></span><span></span></div>
              <div class="browser-url">app.sandwich.africa / overview</div>
            </div>
            <div class="preview-head-wrap">
              <div class="preview-head">
                <div>
                  <p class="preview-eyebrow">Restaurant overview</p>
                  <p class="preview-title">Performance dashboard</p>
                </div>
                <span class="preview-pill">Demo data</span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.container(key="preview_body"):
            k = st.columns(4, gap="small")
            stats = [
                ("Revenue", f"\u20a6{m['Revenue']:,.0f}", "accent"),
                ("Gross margin", gm, ""),
                ("Net profit", np_, ""),
                ("Top dish", top, ""),
            ]
            for col, (label, value, tone) in zip(k, stats):
                with col:
                    cls = "value accent" if tone else "value"
                    st.markdown(
                        f'<div class="mini-kpi"><div class="label">{label}</div>'
                        f'<div class="{cls}">{value}</div></div>',
                        unsafe_allow_html=True,
                    )
            st.markdown('<p class="preview-chart-label">Revenue by month</p>', unsafe_allow_html=True)
            fig = peak_fig(monthly, height=235)
            if fig is not None:
                fig.update_layout(margin=dict(l=6, r=6, t=6, b=6))
                st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key="home_preview_chart")

    with st.container(key="feature_band"):
        st.markdown(
            """
            <div class="section-head">
              <span class="eyebrow-text">What you get</span>
              <h2>Take your business apart,<br>layer by layer</h2>
              <p>No SQL, no pivot tables, no guessing. Every number traces back to your own sales export.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        features = [
            ("01", "Cut through surface metrics",
             "Top-line revenue hides operational drag. Separate revenue by category, dish, daypart, and payment to see what is actually driving the business."),
            ("02", "Profit only when the data earns it",
             "Enter unit costs for each dish and your operating expenses. Gross and net profit stay locked until 95% of revenue is costed."),
            ("03", "Built for owner-operators",
             "No SQL or BI skills required. Clean, honest dashboards built for restaurant owners and their bookkeepers."),
        ]
        fcols = st.columns(3, gap="medium")
        for i, (col, (num, title, body)) in enumerate(zip(fcols, features), start=1):
            with col:
                with st.container(key=f"feature_{i}"):
                    st.markdown(
                        f'<div class="feature-card"><div class="feature-num">{num}</div>'
                        f'<h3>{title}</h3><p>{body}</p></div>',
                        unsafe_allow_html=True,
                    )

    with st.container(key="cta_band"):
        cta1, cta2 = st.columns([2.7, 1.0], vertical_alignment="center", gap="medium")
        with cta1:
            st.markdown(
                '<p class="cta-band-title">Ready to see your own numbers?</p>'
                '<p class="cta-band-sub">Start with a demo account, upload a CSV, and keep the dashboard that follows.</p>',
                unsafe_allow_html=True,
            )
        with cta2:
            if st.button("View pricing", key="home_cta_band", width="stretch"):
                navigate("Pricing")


def render_pricing():
    st.markdown(
        """
        <div class="page-head">
          <span class="eyebrow-text">Pricing</span>
          <h1>Simple plans that scale with you</h1>
          <p>Every plan includes POS CSV upload, the cost book, and all six analytics dashboards.
          Pick a plan to start a demo sign-up.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.container(key="billing_toggle"):
        st.segmented_control(
            "Billing period",
            ["Monthly", "Annual"],
            key="billing_period",
            label_visibility="collapsed",
        )
    st.markdown('<p class="billing-note" style="text-align:center;margin:0.55rem 0 2rem">Save <b>20%</b> with annual billing</p>',
                unsafe_allow_html=True)

    period = ss.get("billing_period", "Monthly")
    cols = st.columns(3, gap="medium")
    for col, (name, plan) in zip(cols, PLANS.items()):
        with col:
            featured = name == "Growth"
            price = plan_price(name, period)
            was = (f'<span class="plan-was">\u20a6{plan["price"]:,}</span>'
                   if period == "Annual" else "")
            badge = '<span class="plan-badge">Most popular</span>' if featured else ""
            feats = "".join(
                f'<li><span class="tick">\u2713</span><span>{f}</span></li>' for f in plan["features"]
            )
            with st.container(key=f"plan_{name}"):
                st.markdown(
                    f'<div class="plan-top"><span class="plan-name">{name}</span>{badge}</div>'
                    f'<div class="plan-price-row"><span class="plan-amount">\u20a6{price:,}</span>'
                    f'<span class="plan-per">/month</span>{was}</div>'
                    f'<p class="plan-desc">{plan["blurb"]}</p>'
                    f'<ul class="plan-feats">{feats}</ul>',
                    unsafe_allow_html=True,
                )
                if ss.get("authed", False):
                    if st.button("Current plan" if ss.plan == name else f"Switch to {name}",
                                 key=f"choose_{name}", disabled=ss.plan == name, width="stretch"):
                        ss.plan = name
                        st.rerun()
                else:
                    if st.button(f"Choose {name}", key=f"choose_{name}", width="stretch"):
                        ss.pending_plan = name
                        ss.account_mode = "Create account"
                        ss.checkout = False
                        navigate("Account")
    st.markdown(
        '<p class="pricing-foot">Demo pricing page: plans are illustrative and no real payment is taken.</p>',
        unsafe_allow_html=True,
    )


def render_account():
    if ss.get("checkout") and ss.get("pending_signup"):
        p = ss.pending_signup
        price = plan_price(p["plan"], p.get("billing", "Monthly"))
        with st.container(key="checkout_card"):
            st.markdown(logo_html(), unsafe_allow_html=True)
            st.markdown(
                '<p class="checkout-title">Confirm your plan</p>'
                '<p class="checkout-sub">One last step before your workspace opens.</p>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="checkout-line"><span>Account</span><b>{p["email"]}</b></div>'
                f'<div class="checkout-line"><span>Plan</span><b>{p["plan"]} &middot; {p.get("billing", "Monthly")}</b></div>'
                f'<div class="checkout-total"><span>Due today</span><span>\u20a6{price:,}</span></div>',
                unsafe_allow_html=True,
            )
            c1, c2 = st.columns(2, gap="small")
            with c1:
                if st.button(f"Pay \u20a6{price:,} (demo checkout)", key="pay_demo", width="stretch"):
                    ss.accounts[p["email"].strip().lower()] = {
                        "name": p["name"],
                        "password": p["password"],
                        "plan": p["plan"],
                    }
                    ss.authed = True
                    ss.user = p["name"] or p["email"]
                    ss.plan = p["plan"]
                    ss.checkout = False
                    ss.pending_signup = None
                    ss.pending_plan = None
                    clear_filters()
                    ss.page = "Workspace"
                    st.rerun()
            with c2:
                if st.button("Cancel", key="cancel_checkout", width="stretch"):
                    ss.checkout = False
                    st.rerun()
            st.markdown(
                '<p class="checkout-note"><b>Demo checkout only.</b> No card is charged and nothing leaves this browser session.</p>',
                unsafe_allow_html=True,
            )
        return

    st.markdown(
        """
        <div class="page-head" style="margin-bottom:0.8rem">
          <span class="eyebrow-text">Account</span>
          <h1>Your kitchen, quantified</h1>
          <p>Sign in to your workspace, or create an account to upload your own POS export.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(key="auth_card"):
        st.markdown(logo_html(), unsafe_allow_html=True)
        with st.container(key="auth_mode"):
            mode = st.segmented_control(
                "Account action",
                ["Sign in", "Create account"],
                key="account_mode",
                label_visibility="collapsed",
            )
        mode = mode or "Sign in"

        if mode == "Sign in":
            st.markdown(
                '<p class="auth-title">Welcome back</p>'
                '<p class="auth-sub">Sign in to open your saved workspace.</p>',
                unsafe_allow_html=True,
            )
            with st.form("signin_form"):
                who = st.text_input("Username or email", key="signin_user")
                pwd = st.text_input("Password", type="password", key="signin_pwd")
                go_signin = st.form_submit_button("Sign in", type="primary")
            if go_signin:
                username = (who or "").strip()
                ok = False
                display = username
                plan = ss.get("plan")
                if (hmac.compare_digest(username.encode("utf-8"), b"Frainche")
                        and hmac.compare_digest((pwd or "").encode("utf-8"), b"resturanttest")):
                    ok = True
                    display = "Frainche"
                    plan = plan or "Growth"
                elif username.lower() in ss.accounts:
                    acc = ss.accounts[username.lower()]
                    if hmac.compare_digest((pwd or "").encode("utf-8"), acc["password"].encode("utf-8")):
                        ok = True
                        display = acc.get("name") or username
                        plan = acc.get("plan") or plan
                if ok:
                    ss.authed = True
                    ss.user = display
                    ss.plan = plan
                    ss.checkout = False
                    clear_filters()
                    ss.page = "Workspace"
                    st.rerun()
                else:
                    st.error("Invalid username or password.")
            st.caption("Demo login: Frainche / resturanttest")
        else:
            st.markdown(
                '<p class="auth-title">Create your account</p>'
                '<p class="auth-sub">Set up a demo workspace in under a minute.</p>',
                unsafe_allow_html=True,
            )
            plan_names = list(PLANS.keys())
            default_plan = ss.get("pending_plan") or "Growth"
            default_idx = plan_names.index(default_plan) if default_plan in plan_names else 1
            with st.form("signup_form"):
                full_name = st.text_input("Full name", key="signup_name")
                email = st.text_input("Email", key="signup_email")
                pwd = st.text_input("Password", type="password", key="signup_pwd")
                plan = st.selectbox("Plan", plan_names, index=default_idx, key="signup_plan")
                go_signup = st.form_submit_button("Continue to checkout", type="primary")
            if go_signup:
                if not full_name.strip() or "@" not in (email or "") or not pwd:
                    st.warning("Enter your name, a valid email, and a password.")
                elif email.strip().lower() in ss.accounts:
                    st.error("An account with that email already exists in this demo session.")
                else:
                    ss.pending_signup = {
                        "name": full_name.strip(),
                        "email": email.strip(),
                        "password": pwd,
                        "plan": plan,
                        "billing": ss.get("billing_period", "Monthly"),
                    }
                    ss.pending_plan = plan
                    ss.checkout = True
                    st.rerun()
            st.caption("Demo only: accounts live in this browser session and no payment is taken.")


# ---- Dashboard ----

def render_dashboard(df, ex, demo=False):
    with st.container(key="dashboard"):
        _render_dashboard_body(df, ex, demo)


def _render_dashboard_body(df, ex, demo=False):
    from shared import filters
    from ui_components import empty_state, kpi_card, kpi_grid, gate_panel, locked_metric, chart_card, scroll_table

    fdf, ctx = filters(df)
    if fdf.empty:
        empty_state("No data available", "There is no data to display for the current filters. Adjust or clear the filters.")
        st.stop()
    cov = cost_coverage_detail(fdf)
    m = all_measures(fdf, ex, ctx)
    tabs = st.tabs(["Overview", "Sales", "Menu & Dishes", "Trading Hours", "Payments", "Profit & P&L"])

    def bar_peak(series, title="", horizontal=False):
        return peak_fig(series, horizontal=horizontal)

    with tabs[0]:
        c1, c2, c3, c4, c5 = st.columns(5)
        with c1: kpi_card("Revenue", f"\u20a6{m['Revenue']:,.0f}", tone="accent")
        with c2: kpi_card("Receipts", f"{m['Receipts']:,}")
        with c3: kpi_card("Avg Ticket", f"\u20a6{m['Avg Ticket']:,.0f}" if m['Avg Ticket'] else "-")
        with c4: kpi_card("Units", f"{m['Units Sold']:,.0f}")
        with c5: kpi_card("Items", f"{m['Menu Dishes']:,}")
        c1b, c2b, c3b, c4b = st.columns(4)
        with c1b:
            if m["Gross Margin %"] is not None:
                kpi_card("Gross Margin %", f"{m['Gross Margin %']:.1%}")
            else:
                kpi_card("Gross Margin %", "\u2014", "Locked until 95% cost coverage")
        with c2b:
            if m["Net Profit"] is not None:
                tone = "positive" if m["Net Profit"] >= 0 else "negative"
                kpi_card("Net Profit (after Opex)", f"\u20a6{m['Net Profit']:,.0f}", tone=tone)
            else:
                np_reason = ("Blank: Category, Payment, or Daypart filter active"
                             if ctx.blocks_net_profit() else "Locked until 95% cost coverage")
                kpi_card("Net Profit (after Opex)", "\u2014", np_reason)
        with c3b:
            top = m["Top Dish"] or "\u2014"
            kpi_card("Top Dish", top)
        with c4b:
            peak = m["Peak Hour"] or "\u2014"
            kpi_card("Peak Hour", peak)
        gate_panel(cov["coverage"], uncosted_items=cov["uncosted_items"])
        chart_card("Revenue by Month", bar_peak(revenue_by_month(fdf)), height=214)
        r1 = st.columns([1.3, 1.0])
        with r1[0]:
            cat = fdf[fdf["category"] != "Packaging & Fees"].groupby("category")["line_total"].sum().sort_values(ascending=False).head(6)
            chart_card("Menu income by category (top 6)", bar_peak(cat, horizontal=True), height=214)
        with r1[1]:
            rptd = (fdf.groupby("month_start")["line_total"].sum()
                    / fdf.groupby("month_start")["date"].nunique()).sort_index()
            chart_card("Average revenue per trading day, by month", bar_peak(rptd), height=214)
        r2 = st.columns([0.9, 1.35, 0.85])
        with r2[0]:
            pay = fdf.groupby("payment")["line_total"].sum()
            chart_card("Revenue by payment", bar_peak(pay, horizontal=True), height=254)
        with r2[1]:
            topd = fdf[fdf["category"] != "Packaging & Fees"].groupby("dish")["line_total"].sum().sort_values(ascending=False).head(8)
            chart_card("Top 8 dishes by revenue", bar_peak(topd, horizontal=True), height=254)
        with r2[2]:
            with st.container(key="card_facts"):
                st.markdown('<div class="chart-title">Highlights</div>', unsafe_allow_html=True)
                st.markdown(
                    '<div class="fact-list">'
                    f'<div class="fact-row"><span>Top dish</span><b>{m["Top Dish"]}</b></div>'
                    f'<div class="fact-row"><span>Best day</span><b>{m["Best Weekday"]}</b></div>'
                    f'<div class="fact-row"><span>Peak hour</span><b>{m["Peak Hour"]}</b></div>'
                    '</div>',
                    unsafe_allow_html=True,
                )
        st.download_button("Download filtered CSV", fdf.to_csv(index=False).encode("utf-8"), "sandwich_filtered.csv", "text/csv")

    with tabs[1]:
        c1, c2, c3 = st.columns(3)
        with c1: kpi_card("Revenue", f"\u20a6{m['Revenue']:,.0f}", tone="accent")
        with c2: kpi_card("Units Sold", f"{m['Units Sold']:,.0f}")
        with c3: kpi_card("Avg Selling Price", f"\u20a6{m['Revenue']/m['Units Sold']:.2f}" if m['Units Sold'] else "-")
        st.write("Cash Share:", f"{m['Cash Share']:.1%}" if m['Cash Share'] is not None else "-")
        r = st.columns(2)
        with r[0]:
            chart_card("Revenue by category", bar_peak(fdf.groupby("category")["line_total"].sum().sort_values(ascending=False), horizontal=True), height=250)
        with r[1]:
            chart_card("Revenue by dish (top 8)", bar_peak(fdf.groupby("dish")["line_total"].sum().sort_values(ascending=False).head(8), horizontal=True), height=250)
        r2 = st.columns(2)
        with r2[0]:
            chart_card("Revenue by payment", bar_peak(fdf.groupby("payment")["line_total"].sum(), horizontal=True), height=230)
        with r2[1]:
            chart_card("Revenue by daypart", bar_peak(fdf.groupby("daypart")["line_total"].sum(), horizontal=True), height=230)

    with tabs[2]:
        c1, c2, c3, c4, c5 = st.columns(5)
        with c1: kpi_card("Menu Income", f"\u20a6{m['Menu Income']:,.0f}", tone="accent")
        with c2: kpi_card("Menu Units", f"{m['Menu Units']:,.0f}")
        with c3: kpi_card("Avg Menu Price", f"\u20a6{m['Avg Menu Price']:,.0f}" if m['Avg Menu Price'] else "-")
        with c4: kpi_card("Menu Avg Ticket", f"\u20a6{m['Menu Avg Ticket']:,.0f}" if m['Menu Avg Ticket'] else "-")
        with c5: kpi_card("Dishes Sold", f"{m['Menu Dishes']:,}")
        mdf = fdf[(fdf["category"] != "Packaging & Fees") & (fdf["dish"] != "Takeaway")]
        r = st.columns(2)
        with r[0]:
            chart_card("Top dishes by revenue", bar_peak(mdf.groupby("dish")["line_total"].sum().sort_values(ascending=False).head(6), horizontal=True), height=250)
        with r[1]:
            chart_card("Units Sold by Dish", bar_peak(units_by_dish(fdf), horizontal=True), height=250)
        rg = st.columns(2)
        with rg[0]:
            gp_dish = gross_profit_by_dish(fdf)
            if gp_dish is None:
                with st.container(key="card_locked_gp"):
                    st.markdown('<div class="chart-title">Gross Profit by Dish</div>', unsafe_allow_html=True)
                    locked_metric("Gross Profit by Dish", "Locked until cost coverage reaches 95.00%.")
            else:
                chart_card("Gross Profit by Dish", bar_peak(gp_dish, horizontal=True), height=250)
        st.subheader("All dishes - ranked by revenue")
        agg = mdf.groupby("dish").agg(units=("qty", "sum"), revenue=("line_total", "sum")).sort_values("revenue", ascending=False)
        total_rev = agg["revenue"].sum()
        disp = agg.reset_index()
        disp["Avg Price"] = [(r["revenue"] / r["units"]) if r["units"] else 0 for _, r in disp.iterrows()]
        disp["Share"] = [(r["revenue"] / total_rev if total_rev else 0) for _, r in disp.iterrows()]
        disp = disp.rename(columns={"units": "Units", "revenue": "Revenue"})
        disp["Units"] = disp["Units"].astype(int)
        disp["Revenue"] = disp["Revenue"].map(lambda v: f"\u20a6{v:,.0f}")
        disp["Avg Price"] = disp["Avg Price"].map(lambda v: f"\u20a6{v:,.0f}")
        disp["Share"] = disp["Share"].map(lambda v: f"{v:.2%}")
        scroll_table(disp, height=260)

    with tabs[3]:
        c1, c2 = st.columns(2)
        with c1: kpi_card("Trading Days", f"{m['Trading Days']:,}")
        with c2: kpi_card("Revenue / day", f"\u20a6{m['Revenue per Trading Day']:,.0f}" if m['Revenue per Trading Day'] else "-")
        st.write("Best weekday:", m["Best Weekday"], "| Peak hour:", m["Peak Hour"])
        pivot = fdf.pivot_table(index="weekday", columns="hour", values="receipt_key", aggfunc="nunique", fill_value=0)
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        pivot = pivot.reindex([d for d in days if d in pivot.index])
        fig = go.Figure(go.Heatmap(z=pivot.values, x=list(pivot.columns), y=list(pivot.index),
                              colorscale=[[0, "#FFF7EF"], [0.5, "#F5C08C"], [1, "#E87500"]]))
        fig.update_layout(font=dict(family="Inter, system-ui, sans-serif", color=COLORS["ink"], size=10),
                          paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF")
        chart_card("Receipts by weekday and hour", fig, height=206)
        r = st.columns(2)
        with r[0]:
            wd = fdf.groupby("weekday")["line_total"].sum().sort_values(ascending=False)
            chart_card("Revenue by weekday", bar_peak(wd, horizontal=True), height=200)
        with r[1]:
            hr = fdf.groupby("hour")["line_total"].sum()
            chart_card("Revenue by hour", bar_peak(hr), height=200)
        chart_card("Revenue by Daypart", bar_peak(revenue_by_daypart(fdf), horizontal=True), height=200)

    with tabs[4]:
        st.write("Cash Share:", f"{m['Cash Share']:.1%}" if m['Cash Share'] is not None else "-")
        c1, c2 = st.columns(2)
        pay = fdf.groupby("payment")["line_total"].sum()
        with c1:
            chart_card("Revenue by Payment Method", bar_peak(pay, horizontal=True), height=230)
        with c2:
            chart_card("Avg Ticket by Payment Method", bar_peak(avg_ticket_by_payment(fdf), horizontal=True), height=230)
        rows = ["| Payment | Revenue |", "|---|---:|"]
        for p_, v in pay.items():
            rows.append(f"| {p_} | \u20a6{v:,.0f} |")
        st.markdown("\n".join(rows))

    with tabs[5]:
        gate_panel(cov["coverage"], uncosted_items=cov["uncosted_items"])
        gp = m["Gross Profit"]
        gm = m["Gross Margin %"]
        np_ = m["Net Profit"]
        nm = m["Net Margin %"]
        locked_reason = "Locked until 95% cost coverage"
        filter_reason = "Blank: Category, Payment, or Daypart filter active"
        kpi_grid([
            {"label": "Cost Coverage %", "value": f"{m['Cost Coverage %']:.2%}",
             "caption": "target 95.00%", "tone": "accent"},
            {"label": "COGS (costed items only)", "value": f"\u20a6{m['COGS']:,.0f}"},
            {"label": "Gross Profit",
             "value": f"\u20a6{gp:,.0f}" if gp is not None else "\u2014",
             "caption": None if gp is not None else locked_reason,
             "tone": ("positive" if gp >= 0 else "negative") if gp is not None else None},
            {"label": "Gross Margin %",
             "value": f"{gm:.1%}" if gm is not None else "\u2014",
             "caption": None if gm is not None else locked_reason},
            {"label": "OPEX", "value": f"\u20a6{m['OPEX']:,.0f}"},
            {"label": "OPEX %", "value": f"{m['OPEX %']:.1%}" if m["OPEX %"] is not None else "\u2014"},
            {"label": "After OPEX, before food cost", "value": f"\u20a6{m['After OPEX, before food cost']:,.0f}"},
            {"label": "Net Profit",
             "value": f"\u20a6{np_:,.0f}" if np_ is not None else "\u2014",
             "caption": None if np_ is not None else (filter_reason if ctx.blocks_net_profit() else locked_reason),
             "tone": ("positive" if np_ >= 0 else "negative") if np_ is not None else None},
            {"label": "Net Margin %",
             "value": f"{nm:.1%}" if nm is not None else "\u2014",
             "caption": None if nm is not None else (filter_reason if ctx.blocks_net_profit() else locked_reason)},
            {"label": "Fuel (Generator)", "value": f"\u20a6{m['Fuel Generator']:,.0f}"},
            {"label": "Fuel (Delivery bikes)", "value": f"\u20a6{m['Fuel Delivery Bikes']:,.0f}"},
            {"label": "Cost Status", "value": m["Cost Status"], "small": True},
        ], columns=4)
        r = st.columns(2)
        with r[0]:
            pl = pnl_breakdown(fdf, ex, ctx)
            if pl is None:
                with st.container(key="card_locked_pnl"):
                    st.markdown('<div class="chart-title">P&amp;L Breakdown (Revenue vs COGS vs Opex vs Profit)</div>', unsafe_allow_html=True)
                    locked_metric("P&L Breakdown", "Locked until cost coverage reaches 95.00%.")
            else:
                if "Net Profit" not in pl:
                    st.caption("Net Profit is blank: Category, Payment, or Daypart filters are active.")
                chart_card("P&L Breakdown (Revenue vs COGS vs Opex vs Profit)", bar_peak(pd.Series(pl)), height=230)
        with r[1]:
            opex_cat = opex_by_category(fdf, ex)
            if opex_cat.empty:
                with st.container(key="card_locked_opex"):
                    st.markdown('<div class="chart-title">Operating Expenses Breakdown</div>', unsafe_allow_html=True)
                    st.caption("No operating expenses recorded for the selected period.")
            else:
                chart_card("Operating Expenses Breakdown", bar_peak(opex_cat, horizontal=True), height=230)


def render_public_analytics():
    st.markdown(
        """
        <div class="page-head" style="margin-bottom:1.1rem">
          <span class="eyebrow-text">Live workspace preview</span>
          <h1>Operational analytics</h1>
          <p>Explore the full six-tab dashboard with generated sample data.
          When you are ready, point it at your own POS export.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c1, c2, c3 = st.columns([1.15, 1.0, 2.7], gap="small")
    with c1:
        if st.button("Use my own data \u2192", key="demo_use_own", width="stretch"):
            if ss.get("authed", False):
                navigate("Workspace")
            else:
                ss.account_mode = "Create account"
                ss.checkout = False
                navigate("Account")
    with c2:
        if st.button("See pricing", key="demo_pricing", width="stretch"):
            navigate("Pricing")
    st.markdown(
        '<div class="demo-banner"><div><b>Demo data</b> &nbsp;<span>This preview uses generated sample data, not client files.</span></div></div>',
        unsafe_allow_html=True,
    )
    df_demo, ex_demo = demo_dataset()
    render_dashboard(df_demo, ex_demo, demo=True)


# ---- Workspace (upload, review, costs, own dashboard) ----

def render_upload_flow():
    st.markdown(
        """
        <style>
        .stApp { background-color:#ffffff; }
        .block-container { max-width:940px; padding-top:1.6rem; padding-bottom:5rem; }
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&display=swap');
        html,body,.stApp,.stApp button,.stApp input,.stApp textarea { font-family:'IBM Plex Sans',system-ui,-apple-system,'Segoe UI',sans-serif; }
        .stApp h1, .stApp h2, .stApp h3, .stApp h4 { font-family:'IBM Plex Sans',system-ui,-apple-system,'Segoe UI',sans-serif; }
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

    if ss.get("pending_upload"):
        p = ss.pending_upload
        st.warning(
            f"**{p['name']}** covers the same period as the loaded file **{ss.name}** "
            f"({_period_label(p['period'])}). Replace the current file or keep it?"
        )
        pc1, pc2 = st.columns(2)
        with pc1:
            if st.button("Replace with the new file", type="primary", key="reupload_replace"):
                ss.upload_history.append({
                    "name": ss.name, "hash": ss.fhash, "period": ss.upload_period,
                    "raw": ss.raw, "superseded_by": p["hash"],
                })
                _accept_upload(p["raw"], p["name"], p["hash"], p["period"])
                ss.pending_upload = None
                st.rerun()
        with pc2:
            if st.button("Keep the current file", key="reupload_keep"):
                ss.pending_upload = None
                st.rerun()
        return

    if ss.raw is None:
        st.markdown(steps_html(0), unsafe_allow_html=True)
        src = st.selectbox("Source system", list(SOURCE_SYSTEMS.keys()), help="Other POS systems will be added later.")
        f = st.file_uploader("Sales export (CSV)", type="csv", key="first")
        if f is not None:
            take(f)
        st.markdown('<p class="foot">The checks only flag things for review. Nothing in your file is changed or removed.</p>', unsafe_allow_html=True)
        return

    report = analyse_bytes(ss.raw)
    if ss.uploaded_df is None and report.ok_to_continue:
        tmp = os.path.join(ROOT, "2_Data", "_upload.csv")
        os.makedirs(os.path.dirname(tmp), exist_ok=True)
        with open(tmp, "wb") as fh:
            fh.write(ss.raw)
        res = _validate(tmp)
        if not res.ok:
            add_blocking_checks(report, res.blocking)
        else:
            cb = pd.read_excel(os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx"), sheet_name="Item Costs")
            ex = pd.read_excel(os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx"), sheet_name="Expenses")
            from costs import apply_costs
            ss.uploaded_df = apply_costs(res.df, cb)
            ss.uploaded_ex = ex
            if not ss.begun:
                ss.step = 1
    st.markdown(steps_html(ss.get("step", 0)), unsafe_allow_html=True)

    if ss.uploaded_df is not None and not ss.get("reupload_open"):
        if st.button("Upload a different file", key="reupload_btn"):
            ss.reupload_open = True
            st.rerun()
    if ss.get("reupload_open"):
        f2 = st.file_uploader("Choose a different sales export (CSV)", type="csv", key="reupload_file")
        if f2 is not None:
            take(f2, prompt_same_period=True)

    s = report.summary
    if s:
        def period(a, b):
            if a.year == b.year:
                return f"{a.day} {a:%b} to {b.day} {a:%b %Y}"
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
                    st.caption("... {} more rows in the CSV download.".format(len(c.rows) - 20))
                st.download_button("Download as CSV", c.rows.to_csv(index=False).encode("utf-8-sig"),
                                   file_name=f"{c.title.lower().replace(' ', '_')}.csv", mime="text/csv", key=f"dl{i}")

    step = ss.get("step", 0)
    if step <= 1:
        if st.button("Continue to costs", type="primary", disabled=not report.ok_to_continue):
            ss.step = 2
            st.rerun()
    elif step == 2:
        st.markdown("### Add costs", unsafe_allow_html=True)
        st.caption("Enter unit costs for your top items (sorted by revenue). Skipping is allowed; profit stays gated until 95% coverage.", unsafe_allow_html=True)
        items = (ss.uploaded_df[ss.uploaded_df["category"] != "Packaging & Fees"]
                 .groupby("item_name", as_index=False)
                 .agg(category=("category", "first"), units=("qty", "sum"), revenue=("line_total", "sum")))
        items["selling_price"] = (items["revenue"] / items["units"]).round(2)
        cost_map = {}
        if "unit_cost" in ss.uploaded_df.columns:
            cost_map = (ss.uploaded_df[["item_name", "unit_cost"]]
                         .drop_duplicates("item_name")
                         .set_index("item_name")["unit_cost"].to_dict())
        items["cost_price"] = items["item_name"].map(cost_map)
        items = items.sort_values("revenue", ascending=False).reset_index(drop=True)
        edited = st.data_editor(
            items[["item_name", "category", "units", "selling_price", "cost_price"]],
            column_config={
                "item_name": st.column_config.TextColumn("Item", disabled=True),
                "category": st.column_config.TextColumn("Category", disabled=True),
                "units": st.column_config.NumberColumn("Units", disabled=True, format="%.0f"),
                "selling_price": st.column_config.NumberColumn("Selling price", disabled=True, format="%.2f"),
                "cost_price": st.column_config.NumberColumn("Cost price", min_value=0, format="%.2f"),
            },
            hide_index=True,
            width="stretch",
            height=420,
            key="cost_editor",
        )
        cov = cost_coverage_detail(ss.uploaded_df)
        st.progress(min(max(cov["coverage"], 0.0), 1.0), text=f"{cov['coverage']:.1%} of revenue costed")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Apply item costs", type="primary"):
                new_costs = edited.set_index("item_name")["cost_price"].to_dict()
                df = ss.uploaded_df.copy()
                df["unit_cost"] = df["item_name"].map(new_costs)
                ss.uploaded_df = df
                st.rerun()
        with c2:
            if st.button("Skip item costs"):
                st.rerun()
        st.markdown("#### Expenses (rent, salaries, fuel, ...)", unsafe_allow_html=True)
        st.caption("Add expenses one at a time. Each one appears below; hover a row to remove it.", unsafe_allow_html=True)
        months = sorted(ss.uploaded_df["month_label"].unique()) if "month_label" in ss.uploaded_df.columns else []
        ss.setdefault("expenses", [])

        def sync_uploaded_expenses():
            month_dates = (ss.uploaded_df.groupby("month_label")["date"].min().to_dict()
                           if "month_label" in ss.uploaded_df.columns else {})
            rows = []
            for item in ss.expenses:
                for mth in months:
                    rows.append({"date": month_dates.get(mth), "amount": item["amount"], "spread": "month",
                                 "category": item["category"], "detail": item["name"]})
            ss.uploaded_ex = pd.DataFrame(rows) if rows else None

        with st.form("expense_form", clear_on_submit=True):
            e_name = st.text_input("Expense name", placeholder="e.g. Salary, Fuel, Rent")
            e_cat = st.selectbox("Category", CATEGORIES)
            e_amt = st.number_input("Monthly amount", min_value=0.0, step=1000.0)
            add = st.form_submit_button("Add expense", type="primary")
        if add:
            if e_name.strip():
                ss.expenses.append({"name": e_name.strip(), "category": e_cat, "amount": float(e_amt)})
                sync_uploaded_expenses()
                st.rerun()
            else:
                st.warning("Enter an expense name first.")
        if ss.expenses:
            with st.container(key="expense_table"):
                hc = st.columns([4.2, 2.4, 1.6, 0.55])
                with hc[0]:
                    st.markdown('<div class="expense-head">Expense</div>', unsafe_allow_html=True)
                with hc[1]:
                    st.markdown('<div class="expense-head">Category</div>', unsafe_allow_html=True)
                with hc[2]:
                    st.markdown('<div class="expense-head expense-amount">Amount</div>', unsafe_allow_html=True)
                for i, item in enumerate(ss.expenses):
                    with st.container(key=f"expense_row_{i}"):
                        rc = st.columns([4.2, 2.4, 1.6, 0.55])
                        with rc[0]:
                            st.markdown(f'<div class="expense-cell">{html.escape(item["name"])}</div>', unsafe_allow_html=True)
                        with rc[1]:
                            st.markdown(f'<div class="expense-cell expense-cat">{html.escape(item["category"])}</div>', unsafe_allow_html=True)
                        with rc[2]:
                            st.markdown(f'<div class="expense-cell expense-amount">\u20a6{item["amount"]:,.0f}</div>', unsafe_allow_html=True)
                        with rc[3]:
                            if st.button("", icon=":material/delete:", key=f"expense_del_{i}", help="Remove expense"):
                                ss.expenses.pop(i)
                                sync_uploaded_expenses()
                                st.rerun()
        else:
            st.caption("No expenses added yet.")
        if st.button("Continue to dashboard", type="primary"):
            ss.step = 3
            ss.begun = True
            st.rerun()


def render_workspace():
    if not ss.get("authed", False):
        st.markdown(
            """
            <div class="page-head">
              <span class="eyebrow-text">My data</span>
              <h1>Sign in to use your own data</h1>
              <p>Your upload and analytics workspace is protected by a demo login.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        c1, c2, c3 = st.columns([1.6, 1.0, 1.6])
        with c2:
            if st.button("Sign in", key="ws_signin", width="stretch"):
                ss.account_mode = "Sign in"
                navigate("Account")
        return

    if not ss.get("begun", False):
        render_upload_flow()
        return

    head1, head2 = st.columns([2.8, 1.15], vertical_alignment="bottom", gap="small")
    with head1:
        st.markdown(
            '<div class="dash-head"><span class="dash-eyebrow">My data</span>'
            '<div class="dash-title">My analytics dashboard</div>'
            f'<p class="dash-sub">{ss.user} &middot; {ss.plan or "Demo"} plan</p></div>',
            unsafe_allow_html=True,
        )
    with head2:
        if st.button("Upload a new CSV", key="new_upload", width="stretch"):
            ss.begun = False
            ss.step = 0
            ss.raw = None
            ss.name = None
            ss.fhash = None
            ss.upload_period = None
            ss.pending_upload = None
            ss.reupload_open = False
            ss.uploaded_df = None
            ss.uploaded_ex = None
            ss.expenses = []
            clear_filters()
            st.rerun()
    if ss.uploaded_df is None:
        df_demo, ex_demo = demo_dataset()
        render_dashboard(df_demo, ex_demo, demo=True)
        return
    render_dashboard(ss.uploaded_df, ss.uploaded_ex, demo=False)


# ---- App shell ----
page = ss.get("page", "Home")
hide_sidebar = page in ("Home", "Pricing", "Account") or (page == "Workspace" and not ss.get("begun", False))
if hide_sidebar:
    st.markdown("<style>section[data-testid='stSidebar']{display:none;}</style>", unsafe_allow_html=True)

if page in ("Home", "Pricing", "Account"):
    page_style("public")
elif page in ("Analytics", "Workspace"):
    page_style("app")

top_nav()

if page == "Home":
    render_home()
elif page == "Pricing":
    render_pricing()
elif page == "Analytics":
    render_public_analytics()
elif page == "Account":
    render_account()
elif page == "Workspace":
    render_workspace()
else:
    ss.page = "Home"
    st.rerun()

show_footer = page in ("Home", "Pricing", "Account", "Analytics") or (page == "Workspace" and ss.get("begun", False))
if show_footer:
    site_footer()
