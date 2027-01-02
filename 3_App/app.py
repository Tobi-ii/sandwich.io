import os, sys, hashlib, hmac, html
from datetime import datetime
import pandas as pd
import streamlit as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "1_Scripts")
APP_DIR = os.path.join(ROOT, "3_App")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

# Streamlit Community Cloud can rerun app.py in the same Python process after
# a git push, leaving modules imported by the previous deploy in sys.modules.
# Drop the local modules (only when a source file changed) so new functions,
# report fields and CSS are not masked by cached old modules.
_source_sig = []
for _folder in (SCRIPTS, APP_DIR):
    for _name in sorted(os.listdir(_folder)):
        if _name.endswith(".py"):
            _p = os.path.join(_folder, _name)
            try:
                _stat = os.stat(_p)
                _source_sig.append((_p, _stat.st_mtime_ns, _stat.st_size))
            except OSError:
                pass
_source_sig = tuple(_source_sig)
# Never evict modules in-process while pytest is running: test modules import
# the same pipeline modules directly and rely on those object identities.
if "pytest" not in sys.modules and getattr(sys, "_sandwich_source_sig", None) != _source_sig:
    for _name, _mod in list(sys.modules.items()):
        _file = getattr(_mod, "__file__", None)
        if not _file or _name == "__main__":
            continue
        _path = os.path.abspath(_file)
        if _path.startswith(SCRIPTS + os.sep) or _path.startswith(APP_DIR + os.sep):
            del sys.modules[_name]
    sys._sandwich_source_sig = _source_sig

from ingest import validate_frame as _validate_frame, same_period
from metrics import all_measures, revenue_by_month, cost_coverage_detail
from dashboard import (
    overview_data, sales_data, menu_data, customers_data,
    operations_data, profitability_data, build_page_data,
)
from ui_components import (
    empty_state, kpi_grid, gate_panel, chart_card, chart_empty,
    table_card, page_question, peak_figure, heatmap_figure,
)
from upload_checks import analyse_bytes, add_blocking_checks
from theme import CSS, COLORS
from demo_data import build_demo_data
from sqlite_store import SqliteStore
from crm_views import render_customers_page, render_public_join
from ai_context import build_restaurant_context
from ai_assistant import answer_question
import currency as currency_lib
from chart_builder import render_chart_builder, _COMPONENT, _ensure_columns, _aggregate, METRICS
import plotly.express as px
import streamlit.components.v1 as components
from pathlib import Path

_CUSTOM_TABS = components.declare_component(
    "sandwich_custom_tabs",
    path=str(Path(__file__).resolve().parent / "components" / "custom_tabs"),
)
import costs as costs_lib
import expenses as expenses_lib
import reporting as reporting_lib
from loader import loader_html, loading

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
ss.setdefault("expense_month_open", None)
ss.setdefault("expense_calendar_year", None)
ss.setdefault("accounts", {})
ss.setdefault("user", None)
ss.setdefault("plan", None)
ss.setdefault("page", "Home")
ss.setdefault("account_mode", "Sign in")
ss.setdefault("pending_signup", None)
ss.setdefault("pending_plan", None)
ss.setdefault("checkout", False)
ss.setdefault("billing_period", "Monthly")
ss.setdefault("intro_loader_seen", False)
ss.setdefault("dashboard_loader", False)
ss.setdefault("upload_analysis", None)

if not ss.intro_loader_seen:
    st.markdown(
        loader_html("Setting the table…", variant="intro"),
        unsafe_allow_html=True,
    )
    ss.intro_loader_seen = True

SOURCE_SYSTEMS = {"QuickBooks POS": "quickbooks"}
CATEGORIES = ["Salaries & Wages", "Rent & Property", "Utilities", "Fuel", "Miscellaneous"]
DB_PATH = os.environ.get("SANDWICH_DB") or os.path.join(ROOT, "2_Data", "sandwich.db")
APP_RESTAURANT_ID = "rest_001"
APP_RESTAURANT_NAME = "Fraiche"
APP_RESTAURANT_SLUG = "fraiche"
DEFAULT_PUBLIC_BASE_URL = "https://sandwich-io.streamlit.app"


def get_store(restaurant=None):
    """Open the local persistence adapter scoped to one restaurant."""
    if restaurant:
        return SqliteStore(
            DB_PATH,
            restaurant_id=restaurant["id"],
            restaurant_name=restaurant.get("name") or APP_RESTAURANT_NAME,
            restaurant_slug=restaurant.get("slug") or APP_RESTAURANT_SLUG,
        )
    return SqliteStore(
        DB_PATH,
        restaurant_id=APP_RESTAURANT_ID,
        restaurant_name=APP_RESTAURANT_NAME,
        restaurant_slug=APP_RESTAURANT_SLUG,
    )


def public_base_url():
    """Return the base URL used to build the table QR link."""
    env = os.environ.get("SANDWICH_PUBLIC_URL")
    if not env:
        try:
            env = st.secrets.get("public_url")
        except Exception:
            env = None
    if not env:
        try:
            headers = st.context.headers
            host = headers.get("Host") or headers.get("host")
            if host:
                proto = headers.get("X-Forwarded-Proto") or (
                    "https" if str(host).endswith(".streamlit.app") else "http"
                )
                env = f"{proto}://{host}"
        except Exception:
            env = None
    return str(env or DEFAULT_PUBLIC_BASE_URL).rstrip("/")


def _expense_records(expenses_df):
    """Convert a stored/list expense DataFrame into UI records."""
    records = []
    if expenses_df is None:
        return records
    for _, row in expenses_df.iterrows():
        raw_amount = row.get("amount")
        try:
            amount = None if pd.isna(raw_amount) else float(raw_amount)
        except (TypeError, ValueError):
            amount = None
        raw_date = row.get("date")
        try:
            when = None if pd.isna(raw_date) else pd.Timestamp(raw_date).date()
        except (TypeError, ValueError):
            when = None
        raw_id = row.get("id")
        records.append({
            "id": int(raw_id) if raw_id is not None and pd.notna(raw_id) else None,
            "name": "" if pd.isna(row.get("detail", "")) else str(row.get("detail") or ""),
            "category": "" if pd.isna(row.get("category", "")) else str(row.get("category") or ""),
            "amount": amount,
            "date": when,
            "spread": "day" if pd.isna(row.get("spread", "day")) else str(row.get("spread") or "day"),
            "note": "" if pd.isna(row.get("note", "")) else str(row.get("note") or ""),
        })
    return records


def _expense_frame(records):
    """Build the expense ledger frame consumed by metrics/expenses."""
    rows = []
    for item in records:
        rows.append({
            "date": item.get("date"),
            "category": item.get("category") or CATEGORIES[0],
            "detail": item.get("name") or item.get("detail") or "",
            "amount": item.get("amount"),
            "spread": item.get("spread") or "day",
            "note": item.get("note") or "",
        })
    return pd.DataFrame(rows) if rows else None

PLANS = {
    "Starter": {
        "price": 25000,
        "blurb": "For one outlet getting started.",
        "features": [
            "1 outlet", "Upload POS CSV", "All six dashboards",
            "Cost book & expenses", "QR customer signup & discount codes",
        ],
    },
    "Growth": {
        "price": 60000,
        "blurb": "For growing restaurants that track profit.",
        "features": [
            "Up to 3 outlets", "Unlimited uploads", "All six dashboards",
            "Cost book & P&L", "Download filtered CSV",
            "CRM birthdays, segments, templates & CSV export",
        ],
    },
    "Pro": {
        "price": 120000,
        "blurb": "For multi-location operators.",
        "features": [
            "Unlimited outlets", "Priority support", "Everything in Growth",
            "Monthly review pack",
        ],
    },
}

# Seeded logins for the Phase 0 build. Passwords are stored as SHA-256 hashes,
# not plaintext. Streamlit secrets (`[accounts.<username>]`) take precedence.
SEED_ACCOUNTS = {
    "fraiche": {
        "name": "Fraiche",
        "plan": "Growth",
        "password_sha256": "b182e28a91bfd4d0a43083611091101be1973e2b3f89ab1a9d8710734a74b0d7",
    },
}


def _password_digest(value):
    return hashlib.sha256((value or "").encode("utf-8")).hexdigest()


def _seed_login(username, password):
    """Return (ok, display_name, plan) for configured/seeded accounts."""
    key = (username or "").strip().lower()
    pwd = password or ""
    try:
        configured = st.secrets.get("accounts", {})
    except Exception:
        configured = {}
    if isinstance(configured, dict) and key in configured:
        entry = configured[key]
        stored = entry.get("password") if isinstance(entry, dict) else None
        if stored is not None and hmac.compare_digest(
            pwd.encode("utf-8"), str(stored).encode("utf-8")
        ):
            if isinstance(entry, dict):
                return True, entry.get("name") or username, entry.get("plan") or "Growth"
            return True, username, "Growth"
    seed = SEED_ACCOUNTS.get(key)
    if seed is not None and hmac.compare_digest(
        _password_digest(pwd).encode("utf-8"), seed["password_sha256"].encode("utf-8")
    ):
        return True, seed.get("name") or username, seed.get("plan") or "Growth"
    return False, username, None


BRAND_SVG = """<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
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
        if ss.get("authed", False):
            cols = st.columns([2.4, 1.0, 1.0, 1.0, 1.0],
                              vertical_alignment="center", gap="small")
            nav_pages = ((1, "Workspace", "My Data"), (2, "Customers", "Customers"), (3, "Settings", "Settings"))
            action_col = 4
        else:
            cols = st.columns([2.15, 0.9, 1.05, 0.95, 1.0, 1.35],
                              vertical_alignment="center", gap="small")
            nav_pages = ((1, "Home", "Home"), (2, "Analytics", "Analytics"), (3, "Pricing", "Pricing"))
            action_col = 5
        with cols[0]:
            st.markdown(logo_html(), unsafe_allow_html=True)
        for idx, page_name, label in nav_pages:
            with cols[idx]:
                active = ss.page == page_name
                key = f"navactive_{page_name}" if active else f"nav_{page_name}"
                if st.button(label, key=key, width="stretch"):
                    navigate(page_name)
        if ss.get("authed", False):
            with cols[action_col]:
                if st.button("Sign out", key="nav_signout", width="stretch"):
                    sign_out()
        else:
            with cols[action_col]:
                if st.button("Get started", key="nav_launch", width="stretch"):
                    ss.account_mode = "Create account"
                    ss.checkout = False
                    navigate("Account")


def site_footer():
    with st.container(key="site_footer"):
        st.markdown(
            f'<div class="footer-inner">{logo_html(footer=True)}'
            '<div class="footer-copy">&copy; 2026 Sandwich &middot; Restaurant intelligence for independent kitchens.'
            '</div></div>',
            unsafe_allow_html=True,
        )


STEPS = ["Upload", "Review data", "Costs & expenses", "Explore"]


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


def _remember_analysis(h, report):
    ss.upload_analysis = {"hash": h, "report": report}


def _current_analysis():
    cached = ss.get("upload_analysis")
    if cached and cached.get("hash") == ss.get("fhash") and cached.get("report") is not None:
        return cached["report"]
    with loading("Reading your sales export..."):
        report = analyse_bytes(ss.raw)
    _remember_analysis(ss.get("fhash"), report)
    return report


def _accept_upload(raw, name, h, period=None, report=None):
    ss.raw, ss.name, ss.size, ss.fhash = raw, name, len(raw), h
    ss.upload_period = period
    ss.begun, ss.step = False, 0
    ss.uploaded_df = None
    ss.uploaded_ex = None
    ss.expenses = []
    ss.pending_cost_save = None
    ss.reupload_open = False
    ss.upload_analysis = {"hash": h, "report": report} if report is not None else None
    clear_filters()


def take(f, prompt_same_period=False):
    raw = f.getvalue()
    h = hashlib.md5(raw).hexdigest()
    if h == ss.fhash:
        return
    with loading("Reading your sales export…"):
        report = analyse_bytes(raw)
    _remember_analysis(h, report)
    period = None
    if report.ok_to_continue and report.summary:
        period = (report.summary["first"], report.summary["last"])
    if prompt_same_period and ss.raw is not None and same_period(ss.upload_period, period):
        ss.pending_upload = {
            "raw": raw, "name": f.name, "size": len(raw), "hash": h,
            "period": period, "report": report,
        }
        ss.reupload_open = False
        st.rerun()
        return
    _accept_upload(raw, f.name, h, period, report=report)
    st.rerun()


# ---- Public pages ----

def render_home():
    st.markdown(
        """
        <div class="home-hero">
          <div class="hero-pill"><span class="dot"></span>Analytics + Customer CRM</div>
          <h1 class="hero-title">See what's actually <span class="accent">inside</span> your numbers.</h1>
          <p class="hero-sub">Upload your restaurant POS sales, add unit costs, and see exactly where
          revenue, margin, and operating cost are hiding. Then capture customers with a table QR,
          issue one-time discounts, and bring them back with consented outreach.</p>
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
            fig = peak_figure(monthly, height=235, money=True)
            if fig is not None:
                fig.update_layout(margin=dict(l=6, r=6, t=6, b=6))
                st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key="home_preview_chart")

    with st.container(key="feature_band"):
        st.markdown(
            """
            <div class="section-head">
              <span class="eyebrow-text">What you get</span>
              <h2>Take your business apart,<br>then bring your customers back</h2>
              <p>No SQL, no pivot tables, no guessing. Every number traces back to your own sales export —
              and every customer you capture stays yours.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        features = [
            ("01", "Cut through surface metrics",
             "Top-line revenue hides operational drag. Separate revenue by category, dish, daypart, and payment to see what is actually driving the business."),
            ("02", "Profit only when the data earns it",
             "Enter unit costs for each dish and your operating expenses. Gross and net profit stay locked until 95% of revenue is costed."),
            ("03", "Capture customers at the table",
             "A table QR opens a login-free signup, issues a one-time discount code, and adds consented customers to your private book."),
            ("04", "Bring customers back",
             "Birthdays, segments, message templates and batch outreach with consent built in. Send from Sandwich or export for manual follow-up."),
        ]
        fcols = st.columns(4, gap="medium")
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
                '<p class="cta-band-sub">Create an account, upload a CSV, and keep the dashboard that follows — plus your customer book.</p>',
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
          <p>Every plan includes POS CSV upload, the cost book, all six analytics dashboards,
          and table QR customer signup. Higher tiers add birthdays, segments, batch outreach and export.
          Pick a plan to get started.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    period = ss.get("billing_period", "Monthly")
    with st.container(key="billing_toggle"):
        bc1, bc2 = st.columns(2, gap="small")
        for col, label, value in ((bc1, "Monthly", "Monthly"), (bc2, "Annual", "Annual")):
            active = period == value
            with col:
                with st.container(key=f"bill_{value.lower()}_{'on' if active else 'off'}"):
                    if st.button(label, key=f"bill_{value.lower()}", width="stretch"):
                        ss.billing_period = value
                        st.rerun()
    st.markdown('<p class="billing-note" style="text-align:center;margin:0.55rem 0 2rem">Save <b>20%</b> with annual billing</p>',
                unsafe_allow_html=True)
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
                f'<div class="checkout-line"><span>After 14-day trial</span><b>\u20a6{price:,}/month</b></div>'
                f'<div class="checkout-total"><span>Due today</span><span>\u20a60</span></div>',
                unsafe_allow_html=True,
            )
            c1, c2 = st.columns(2, gap="small")
            with c1:
                if st.button("Start free trial", key="pay_demo", width="stretch"):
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
                '<p class="checkout-note">No card is charged today. Change plans any time from the workspace.</p>',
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
                else:
                    seed_ok, seed_display, seed_plan = _seed_login(username, pwd)
                    if seed_ok:
                        ok = True
                        display = seed_display
                        plan = seed_plan or plan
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
        else:
            st.markdown(
                '<p class="auth-title">Create your account</p>'
                '<p class="auth-sub">Set up your workspace in under a minute.</p>',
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
                    st.error("An account with that email already exists.")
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
            st.caption("Accounts are stored in this browser session.")


# ---- Dashboard ----

def render_dashboard(df, ex, demo=False):
    with st.container(key="dashboard"):
        _render_dashboard_body(df, ex, demo)


def _money(value):
    return reporting_lib.format_money(value)


def _restaurant_name(demo=False):
    if demo:
        return reporting_lib.DEFAULT_RESTAURANT
    return ss.get("user") or reporting_lib.DEFAULT_RESTAURANT


def _export_panel(fdf, ex, ctx, m, snapshots, demo):
    restaurant = _restaurant_name(demo)
    generated = datetime.now()
    pdf_bytes = pdf_error = None
    sales_bytes = sales_error = None
    ranked_bytes = ranked_error = None
    try:
        pdf_bytes = reporting_lib.build_report_pdf(
            fdf, ex, ctx,
            restaurant_name=restaurant,
            generated_at=generated,
            measures=m,
            page_data=snapshots,
        )
    except Exception as exc:  # keep data intact, show a recoverable error
        pdf_error = str(exc) or exc.__class__.__name__
    try:
        sales_bytes = reporting_lib.build_sales_csv(fdf)
    except Exception as exc:
        sales_error = str(exc) or exc.__class__.__name__
    try:
        ranked_df = (snapshots.get("Menu") or {}).get("ranked_menu")
        ranked_bytes = reporting_lib.build_ranked_menu_csv(ranked_df)
    except Exception as exc:
        ranked_error = str(exc) or exc.__class__.__name__

    with st.container(key="export_bar"):
        st.markdown(
            '<div class="export-head"><b>Export this view</b>'
            '<span>PDF has six pages with the active filters and timestamp; '
            'CSV files use the current filters.</span></div>',
            unsafe_allow_html=True,
        )
        e1, e2, e3 = st.columns(3, gap="small")
        with e1:
            if pdf_bytes is not None:
                st.download_button(
                    "Download six-page PDF",
                    pdf_bytes,
                    file_name=reporting_lib.export_filename("pdf", restaurant, fdf, ctx, generated),
                    mime="application/pdf",
                    key="download_pdf",
                    width="stretch",
                )
            else:
                st.error(f"Could not build the PDF export ({pdf_error}). Your data is unchanged; try again.")
        with e2:
            if sales_bytes is not None:
                st.download_button(
                    "Download sales CSV",
                    sales_bytes,
                    file_name=reporting_lib.export_filename("sales", restaurant, fdf, ctx, generated),
                    mime="text/csv",
                    key="download_sales_csv",
                    width="stretch",
                )
            else:
                st.error(f"Could not build the sales CSV ({sales_error}). Your data is unchanged; try again.")
        with e3:
            if ranked_bytes is not None:
                st.download_button(
                    "Download ranked menu CSV",
                    ranked_bytes,
                    file_name=reporting_lib.export_filename("ranked_menu", restaurant, fdf, ctx, generated),
                    mime="text/csv",
                    key="download_overview_ranked_menu",
                    width="stretch",
                )
            else:
                st.error(f"Could not build the ranked menu CSV ({ranked_error}). Your data is unchanged; try again.")


def _bar_card(title, series, horizontal=False, height=240, empty_message="No data for the current filters.", money=False, xaxis_labels=None):
    if series is None or len(series) == 0 or series.dropna().empty or float(series.abs().sum()) == 0:
        chart_empty(title, empty_message)
        return
    chart_card(title, peak_figure(series, horizontal=horizontal, money=money, xaxis_labels=xaxis_labels), height=height)


def _hist_card(title, distribution, money=False):
    if distribution is None or distribution.empty or distribution["receipts"].sum() == 0:
        chart_empty(title, "No receipts for the current filters.")
        return
    series = distribution.set_index("label")["receipts"]
    fig = peak_figure(series, height=250, money=money)
    fig.update_xaxes(tickangle=-28, tickfont=dict(size=9))
    chart_card(title, fig, height=250)


def _heatmap_card(title, matrix):
    if matrix is None or matrix.empty or matrix.to_numpy().sum() == 0:
        chart_empty(title, "No trading hours for the current filters.")
        return
    chart_card(title, heatmap_figure(matrix, height=250), height=250)


def _hour_label(hour):
    hour = int(hour)
    if hour < 12:
        return f"{hour}am"
    if hour == 12:
        return "12pm"
    return f"{hour - 12}pm"


def _top_dishes_table(top_dishes):
    columns = ["Menu Rank", "Dish", "Category", "Menu Income"]
    if top_dishes is None or top_dishes.empty:
        return pd.DataFrame(columns=columns)
    return pd.DataFrame({
        "Menu Rank": top_dishes["Menu Rank"].astype(int),
        "Dish": top_dishes["Dish"],
        "Category": top_dishes["Category"],
        "Menu Income": top_dishes["Menu Income"].map(_money),
    }, columns=columns)


def _render_overview_page(fdf, ex, ctx, m, data=None, snapshots=None, demo=False):
    data = data if data is not None else overview_data(fdf, ex, ctx, measures=m)
    cov = data["coverage"]
    page_question(reporting_lib.PAGE_QUESTIONS["Overview"])
    kpi_grid(reporting_lib.page_kpi_cards("Overview", data, m, ctx), columns=5)
    gate_panel(cov["coverage"], uncosted_items=cov["uncosted_items"])
    r = st.columns([1.35, 1.0])
    with r[0]:
        _bar_card("Revenue per trading day by month", data["revenue_by_month"], height=250)
    with r[1]:
        _bar_card("Revenue by category (top 6 + Other)", data["revenue_by_category"], horizontal=True, height=250)
    r2 = st.columns([1.0, 1.25])
    with r2[0]:
        _bar_card("Revenue by payment", data["revenue_by_payment"], horizontal=True, height=250)
    with r2[1]:
        table_card(
            "Top 8 dishes by Menu Income",
            _top_dishes_table(data["top_dishes"]),
            "Ranked globally by Menu Income; Revenue is sales before discounts.",
        )
    st.caption("Sales before discounts.")
    if snapshots is not None:
        _export_panel(fdf, ex, ctx, m, snapshots, demo)


def _render_sales_page(fdf, ex, ctx, m, data=None):
    data = data if data is not None else sales_data(fdf, ex, ctx, measures=m)
    page_question(reporting_lib.PAGE_QUESTIONS["Sales"])
    kpi_grid(reporting_lib.page_kpi_cards("Sales", data, m, ctx), columns=3)
    r = st.columns(2)
    with r[0]:
        _bar_card("Revenue by category", data["revenue_by_category"], horizontal=True, height=250)
    with r[1]:
        _bar_card("Revenue by dish (top 8)", data["revenue_by_dish"], horizontal=True, height=250)
    r2 = st.columns(2)
    with r2[0]:
        _bar_card("Revenue by payment", data["revenue_by_payment"], horizontal=True, height=240)
        cash = m["Cash Share"]
        st.caption(f"Cash Share: {cash:.1%}" if cash is not None else "Cash Share: \u2014")
    with r2[1]:
        _bar_card("Revenue by daypart", data["revenue_by_daypart"], horizontal=True, height=240)
    matrix = data["category_payment_matrix"]
    if matrix is None or matrix.empty:
        formatted_matrix = pd.DataFrame()
    else:
        formatted_matrix = matrix.reset_index().rename(columns={"category": "Category"})
        for col in formatted_matrix.columns:
            if col != "Category":
                formatted_matrix[col] = formatted_matrix[col].map(_money)
    table_card("Category \u00d7 payment revenue matrix", formatted_matrix, "Revenue in \u20a6.")


def _render_menu_page(fdf, ex, ctx, m, data=None, demo=False):
    data = data if data is not None else menu_data(fdf, ex, ctx, measures=m)
    page_question(reporting_lib.PAGE_QUESTIONS["Menu"])
    kpi_grid(reporting_lib.page_kpi_cards("Menu", data, m, ctx), columns=4)
    r = st.columns(2)
    with r[0]:
        _bar_card("Top 8 dishes by Menu Income", data["top_income_series"], horizontal=True, height=250)
    with r[1]:
        _bar_card("Top 8 dishes by units", data["top_by_units"], horizontal=True, height=250)

    ranked = data["ranked_menu"]
    if ranked is None or ranked.empty:
        display = pd.DataFrame(
            columns=["Menu Rank", "Dish", "Category", "Menu Income", "Menu Units", "Avg Menu Price", "Menu Share"]
        )
        ranked_csv = ranked if ranked is not None else pd.DataFrame()
    else:
        top25 = ranked.head(25)
        display = pd.DataFrame({
            "Menu Rank": top25["Menu Rank"].astype(int).astype(str),
            "Dish": top25["Dish"],
            "Category": top25["Category"],
            "Menu Income": top25["Menu Income"].map(_money),
            "Menu Units": top25["Menu Units"].map(lambda v: f"{v:,.0f}"),
            "Avg Menu Price": top25["Avg Menu Price"].map(lambda v: _money(v) if pd.notna(v) else "\u2014"),
            "Menu Share": top25["Menu Share"].map(lambda v: f"{v:.1%}"),
        })
        total_row = pd.DataFrame([{
            "Menu Rank": "",
            "Dish": "Total",
            "Category": "",
            "Menu Income": _money(m["Menu Income"]),
            "Menu Units": f"{m['Menu Units']:,.0f}",
            "Avg Menu Price": _money(m["Avg Menu Price"]) if m["Avg Menu Price"] is not None else "\u2014",
            "Menu Share": f"{data['menu_share_total']:.1%}",
        }])
        display = pd.concat([display, total_row], ignore_index=True)
        ranked_csv = ranked
    table_card(
        "Ranked menu \u2014 top 25",
        display,
        f"Showing top {min(25, len(ranked))} of {len(ranked)} dishes; the full ranked menu is available as CSV.",
    )
    if not ranked_csv.empty:
        generated = datetime.now()
        restaurant = _restaurant_name(demo)
        st.download_button(
            "Download ranked menu CSV",
            reporting_lib.build_ranked_menu_csv(ranked_csv),
            file_name=reporting_lib.export_filename("ranked_menu", restaurant, fdf, ctx, generated),
            mime="text/csv",
            key="download_ranked_menu",
        )


def _render_customers_page(fdf, ex, ctx, m, data=None):
    data = data if data is not None else customers_data(fdf, ex, ctx, measures=m)
    page_question(reporting_lib.PAGE_QUESTIONS["Customers"])
    kpi_grid(reporting_lib.page_kpi_cards("Customers", data, m, ctx), columns=4)
    r = st.columns(2)
    with r[0]:
        _bar_card("Receipts by payment", data["receipts_by_payment"], horizontal=True, height=240)
    with r[1]:
        _bar_card("Average ticket by daypart", data["avg_ticket_by_daypart"], horizontal=True, height=240)
    _hist_card("Ticket distribution (10 bins)", data["ticket_distribution"])
    st.caption("No customer identity exists in the data; this page describes baskets, not people.")


def _render_operations_page(fdf, ex, ctx, m, data=None):
    data = data if data is not None else operations_data(fdf, ex, ctx, measures=m)
    page_question(reporting_lib.PAGE_QUESTIONS["Operations"])
    kpi_grid(reporting_lib.page_kpi_cards("Operations", data, m, ctx), columns=3)
    r = st.columns(2)
    with r[0]:
        _bar_card("Revenue per trading day by weekday", data["weekday_per_trading_day"], height=240)
    with r[1]:
        hour_series = data["revenue_by_hour"].copy()
        hour_series.index = [_hour_label(h) for h in hour_series.index]
        _bar_card("Revenue by hour (08:00\u201322:00)", hour_series, height=240)
        outside = data["outside_hours"]
        st.caption(
            f"{outside['lines']:,} line(s) outside 08:00\u201322:00 excluded from the hour chart "
            f"(\u20a6{outside['revenue']:,.0f})."
        )
    _heatmap_card("Revenue by weekday and hour", data["weekday_hour_heatmap"])
    summary = data["daypart_summary"].copy()
    if not summary.empty:
        summary["Revenue"] = summary["Revenue"].map(_money)
        summary["Receipts"] = summary["Receipts"].map(lambda v: f"{int(v):,}")
        summary["Avg Ticket"] = summary["Avg Ticket"].map(
            lambda v: _money(v) if pd.notna(v) else "\u2014"
        )
    table_card("Daypart summary", summary, "Revenue, receipts and average ticket by daypart.")


def _format_pnl_table(pl):
    return reporting_lib.format_pnl_table(pl)


def _render_profitability_page(fdf, ex, ctx, m, data=None):
    data = data if data is not None else profitability_data(fdf, ex, ctx, measures=m)
    cov = data["coverage"]
    page_question(reporting_lib.PAGE_QUESTIONS["Profitability"])
    gate_panel(cov["coverage"], uncosted_items=cov["uncosted_items"])
    kpi_grid(reporting_lib.page_kpi_cards("Profitability", data, m, ctx), columns=4)

    pnl_table = data["pnl_by_month"]
    pnl_caption = "Gated cells below 95.00% cost coverage render as \u2014."
    if ctx.blocks_net_profit():
        pnl_caption += " Net Profit is blank: Category, Payment, or Daypart filter active."
    table_card("P&L by month", _format_pnl_table(pnl_table), pnl_caption)

    r = st.columns(2)
    with r[0]:
        net_series = data["net_profit_by_month"]
        if net_series is not None:
            _bar_card("Net profit by month", net_series, height=250)
        elif cov["coverage"] < 0.95:
            chart_empty("Net profit by month", "Locked until cost coverage reaches 95.00%.")
        else:
            chart_empty("Net profit by month", "Net Profit is blank: Category, Payment, or Daypart filter active.")
    with r[1]:
        _bar_card(
            "OPEX by category",
            data["opex_by_category"],
            horizontal=True,
            height=250,
            empty_message="No operating expenses recorded for the selected period.",
        )


def _render_dashboard_body(df, ex, demo=False):
    from shared import filters

    fdf, ctx = filters(df)
    if fdf.empty:
        empty_state(
            "No data available",
            "There is no data to display for the current filters. Adjust or clear the filters.",
        )
        st.stop()
    m = all_measures(fdf, ex, ctx)
    snapshots = {
        page: build_page_data(page, fdf, ex, ctx, measures=m)
        for page in ("Overview", "Sales", "Menu", "Customers", "Operations", "Profitability")
    }
    builtins = ["Overview", "Sales", "Menu", "Customers", "Operations", "Profitability"]
    custom_pages = _load_custom_chart_pages()
    selected = ss.get("dash_page", "Overview")
    valid_ids = set(builtins) | {p["id"] for p in custom_pages}
    if selected not in valid_ids:
        selected = "Overview"
        ss["dash_page"] = selected

    builtin_items = [(name, name, False) for name in builtins]
    custom_items = [(p["id"], p["name"], True) for p in custom_pages]
    # render tab row as compact menu bar (built-ins stay stable; custom pages get their own row)
    with st.container(key="dashboard_page_menu"):
        widths = [1] * len(builtin_items) + [0.38]
        cols = st.columns(widths, gap="small")
        for i, (page_id, label, is_custom) in enumerate(builtin_items):
            with cols[i]:
                active = selected == page_id
                key = f"dash_tab_{page_id}_{'a' if active else 'b'}"
                if st.button(label, key=key, width="stretch", type="primary" if active else "secondary"):
                    ss["dash_page"] = page_id
                    ss.pop("rename_custom_page_id", None)
                    st.rerun()
        with cols[-1]:
            if st.button("+", key="dash_add_chart_page", width="stretch", help="Add custom chart page"):
                n = len(custom_pages) + 1
                new_page = {"id": f"custom_{int(pd.Timestamp.utcnow().timestamp())}_{n}", "name": f"Custom {n}", "state": {"x": "month", "y": "revenue", "group": "", "chartType": "bar", "agg": "sum"}}
                custom_pages = custom_pages + [new_page]
                _save_custom_chart_pages(custom_pages)
                ss["dash_page"] = new_page["id"]
                ss.pop("rename_custom_page_id", None)
                st.rerun()

    if custom_items:
        st.markdown('<div class="custom-pages-label">Custom chart pages</div>', unsafe_allow_html=True)
        tabs_payload = [{"id": pid, "name": label, "active": pid == selected} for pid, label, _ in custom_items]
        is_dark = (ss.get("theme_preset") or "Sandwich") == "Midnight"
        tab_event = _CUSTOM_TABS(tabs=tabs_payload, theme="dark" if is_dark else "light", key="custom_chart_tabs", default=None)
        if isinstance(tab_event, dict):
            event_key = f"{tab_event.get('action')}:{tab_event.get('id')}:{tab_event.get('ts')}"
            if event_key and ss.get("_last_custom_tab_event") != event_key:
                ss["_last_custom_tab_event"] = event_key
                action = tab_event.get("action")
                target = tab_event.get("id")
                if action == "select" and target:
                    ss["dash_page"] = target
                    ss.pop("rename_custom_page_id", None)
                    st.rerun()
                elif action == "rename" and target:
                    ss["dash_page"] = target
                    ss["rename_custom_page_id"] = target
                    st.rerun()

        rename_id = ss.get("rename_custom_page_id")
        rename_page = next((p for p in custom_pages if p["id"] == rename_id), None)
        if rename_page is not None:
            r1, r2, r3 = st.columns([2.2, 0.7, 0.5])
            with r1:
                new_tab_name = st.text_input(
                    "Rename custom chart page",
                    value=rename_page.get("name", "Custom chart"),
                    key=f"rename_input_{rename_id}",
                    label_visibility="collapsed",
                    placeholder="Custom page name",
                )
            with r2:
                if st.button("Save name", key=f"save_name_{rename_id}", width="stretch", type="primary"):
                    rename_page["name"] = (new_tab_name or "").strip() or rename_page["name"]
                    _save_custom_chart_pages([rename_page if p["id"] == rename_id else p for p in custom_pages])
                    ss.pop("rename_custom_page_id", None)
                    st.rerun()
            with r3:
                if st.button("Cancel", key=f"cancel_rename_{rename_id}", width="stretch"):
                    ss.pop("rename_custom_page_id", None)
                    st.rerun()

    st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)

    if selected == "Overview":
        _render_overview_page(fdf, ex, ctx, m, data=snapshots["Overview"], snapshots=snapshots, demo=demo)
    elif selected == "Sales":
        _render_sales_page(fdf, ex, ctx, m, data=snapshots["Sales"])
    elif selected == "Menu":
        _render_menu_page(fdf, ex, ctx, m, data=snapshots["Menu"], demo=demo)
    elif selected == "Customers":
        _render_customers_page(fdf, ex, ctx, m, data=snapshots["Customers"])
    elif selected == "Operations":
        _render_operations_page(fdf, ex, ctx, m, data=snapshots["Operations"])
    elif selected == "Profitability":
        _render_profitability_page(fdf, ex, ctx, m, data=snapshots["Profitability"])
    else:
        page = next((p for p in custom_pages if p["id"] == selected), None)
        if page is None:
            ss["dash_page"] = "Overview"
            st.rerun()
        # custom chart page controls
        h1, h2, h3 = st.columns([2.2, 0.8, 0.8], vertical_alignment="bottom")
        with h1:
            new_name = st.text_input("Chart page name", value=page.get("name", "Custom chart"), key=f"chart_name_{page['id']}")
        with h2:
            if st.button("Save page", key=f"save_chart_page_{page['id']}", width="stretch"):
                page["name"] = new_name.strip() or page["name"]
                page["state"] = ss.get(f"chart_state_{page['id']}", page.get("state") or {})
                _save_custom_chart_pages([page if p["id"] == page["id"] else p for p in custom_pages])
                st.success("Chart page saved.")
        with h3:
            if st.button("Delete page", key=f"delete_chart_page_{page['id']}", width="stretch"):
                remaining = [p for p in custom_pages if p["id"] != page["id"]]
                _save_custom_chart_pages(remaining)
                ss["dash_page"] = "Overview"
                st.rerun()
        if new_name != page.get("name"):
            page["name"] = new_name
            ss["custom_chart_pages"] = [page if p["id"] == page["id"] else p for p in custom_pages]

        st.caption("Drag fields from Sales / Profit / Menu / Time / Customers into slots. This chart updates automatically.")
        is_dark = (ss.get("theme_preset") or "Sandwich") == "Midnight"
        state = _COMPONENT(
            state=page.get("state") or {"x":"month","y":"revenue","group":"","chartType":"bar","agg":"sum"},
            theme="dark" if is_dark else "light",
            key=f"chart_builder_{page['id']}",
            default=page.get("state") or {"x":"month","y":"revenue","group":"","chartType":"bar","agg":"sum"},
            height=430,
        )
        if isinstance(state, dict):
            ss[f"chart_state_{page['id']}"] = {**{"x":"month","y":"revenue","group":"","chartType":"bar","agg":"sum"}, **state}
            page["state"] = ss[f"chart_state_{page['id']}"]
            ss["custom_chart_pages"] = [page if p["id"] == page["id"] else p for p in custom_pages]
        # render chart from state
        from chart_builder import _ensure_columns, _aggregate, METRICS
        work = _ensure_columns(fdf)
        stt = page.get("state") or {}
        x = stt.get("x") or "month"
        y = stt.get("y") or "revenue"
        group = stt.get("group") or ""
        agg = stt.get("agg") or "sum"
        chart_type = stt.get("chartType") or "bar"
        if y == "net_profit":
            st.warning("Net profit is only shown as a gated total (not by line/category slice). Pick Gross profit, Revenue, or COGS.")
        elif x not in work.columns:
            st.info(f"Field '{x}' is not available in this dataset.")
        else:
            data = _aggregate(work, x, y, group, agg)
            if data.empty:
                st.info("No data for the selected chart setup.")
            else:
                y_label = METRICS.get(y, (y, "number"))[0]
                money = METRICS.get(y, ("", ""))[1] == "money"
                symbol = currency_lib.currency_symbol()
                data = data.sort_values(by=y_label, ascending=False)
                if chart_type == "table":
                    show = data.copy()
                    if money:
                        show[y_label] = show[y_label].map(lambda v: currency_lib.format_money(v))
                    st.dataframe(show, width="stretch", hide_index=True)
                else:
                    if chart_type == "pie":
                        fig = px.pie(data, names=x, values=y_label)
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

    render_ask_sandwich(sales_df=fdf, expenses_df=ex, ctx=ctx)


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
        .costs-context { border:1px solid #E3E5E8; border-radius:9px; padding:.55rem .8rem; background:#FAFAFB; color:#4B5563; font-size:.84rem; margin:.45rem 0 .9rem; }
        .costs-context b { color:#1F2328; }
        @media (max-width:560px) {
          h1.brand { font-size:2rem; }
          .hero { margin-top:1.3rem; }
          .hero .figure { font-size:2.2rem; }
          dl.facts { grid-template-columns:1fr; gap:.8rem; }
          .check { grid-template-columns:4.2rem 1fr; padding-right:.6rem; }
          .stApp ol.steps { overflow-x:auto; padding-bottom:.2rem !important; }
          .stApp ol.steps li { margin-right:.5rem !important; font-size:.82rem; white-space:nowrap; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    _flow_step = ss.get("step", 0) if ss.raw is not None else 0
    st.markdown('<h1 class="brand">Sandwich</h1>', unsafe_allow_html=True)
    _flow_lede = ("Add costs and expenses for this file."
                  if _flow_step == 2 else "Load a sales export and check it before you analyse it.")
    st.markdown(f'<p class="lede">{_flow_lede}</p>', unsafe_allow_html=True)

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
                _accept_upload(p["raw"], p["name"], p["hash"], p["period"], report=p.get("report"))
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
        f = st.file_uploader("Sales export (CSV or Excel)", type=["csv", "xlsx"], key="first")
        if f is not None:
            take(f)
        st.markdown('<p class="foot">The checks only flag things for review. Nothing in your file is changed or removed.</p>', unsafe_allow_html=True)
        return

    report = _current_analysis()
    if ss.uploaded_df is None and report.ok_to_continue:
        with loading("Checking your sales rows..."):
            res = _validate_frame(report.canonical) if report.canonical is not None else _validate_frame(None)
            if not res.ok:
                add_blocking_checks(report, res.blocking)
            else:
                store = get_store()
                cost_map = store.get_cost_map()
                df_with_costs = costs_lib.apply_cost_map(res.df, cost_map)
                book = costs_lib.build_cost_book(df_with_costs)
                store.ensure_menu_items(book)
                ex_store = store.list_expenses()
                if ex_store.empty:
                    fixture_ex = pd.read_excel(
                        os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx"),
                        sheet_name="Expenses",
                    )
                    store.seed_expenses(fixture_ex)
                    ex_store = store.list_expenses()
                ss.uploaded_df = df_with_costs
                ss.uploaded_ex = ex_store
                ss.expenses = _expense_records(ex_store)
                if report.summary:
                    upload_id = store.record_upload(
                        ss.name or "upload.csv",
                        ss.fhash or "",
                        report.summary.get("first"),
                        report.summary.get("last"),
                    )
                    try:
                        store.replace_transactions(df_with_costs, upload_id=upload_id)
                    except Exception:
                        pass
                if not ss.begun and ss.get("step", 0) < 1:
                    ss.step = 1
    step = ss.get("step", 1)
    st.markdown(steps_html(step), unsafe_allow_html=True)

    if step <= 1:
        if ss.uploaded_df is not None and not ss.get("reupload_open"):
            if st.button("Upload a different file", key="reupload_btn"):
                ss.reupload_open = True
                st.rerun()
        if ss.get("reupload_open"):
            f2 = st.file_uploader("Choose a different sales export (CSV or Excel)", type=["csv", "xlsx"], key="reupload_file")
            if f2 is not None:
                take(f2, prompt_same_period=True)

        s = report.summary
        if s:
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
                        st.caption("... {} more rows in the CSV download.".format(len(c.rows) - 20))
                    st.download_button("Download as CSV", c.rows.to_csv(index=False).encode("utf-8-sig"),
                                       file_name=f"{c.title.lower().replace(' ', '_')}.csv", mime="text/csv", key=f"dl{i}")

        if st.button("Continue to costs", type="primary", disabled=not report.ok_to_continue):
            ss.step = 2
            ss.cost_phase = "costs"
            st.rerun()
    elif step == 2:
        step_summary = report.summary
        context_bits = []
        if ss.name:
            context_bits.append(f"<b>{html.escape(str(ss.name))}</b>")
        if step_summary:
            context_bits.append(html.escape(_period_label((step_summary["first"], step_summary["last"]))))
            context_bits.append(f"\u20a6{step_summary['revenue']:,.0f} revenue")
            context_bits.append(f"{step_summary['receipts']:,} receipts")
        cc1, cc2 = st.columns([3.6, 1.1], vertical_alignment="center")
        with cc1:
            st.markdown('<h2 class="sec">Costs &amp; expenses</h2>', unsafe_allow_html=True)
            if context_bits:
                st.markdown(
                    f'<div class="costs-context">{" &middot; ".join(context_bits)}</div>',
                    unsafe_allow_html=True,
                )
        with cc2:
            if st.button("Back to review", key="back_to_review", width="stretch"):
                ss.step = 1
                st.rerun()
        store = get_store()
        book = costs_lib.build_cost_book(ss.uploaded_df)
        store.ensure_menu_items(book)
        saved_book = store.list_costs()
        if not saved_book.empty:
            saved_notes = (
                saved_book.drop_duplicates("item_name")
                .set_index("item_name")["note"].fillna("").astype(str).to_dict()
            )
            book["note"] = [
                saved_notes.get(str(name), existing if pd.notna(existing) else "")
                for name, existing in zip(book["item_name"], book["note"])
            ]
        ss.setdefault("pending_cost_save", None)

        def apply_cost_updates(updates):
            current = {}
            if "unit_cost" in ss.uploaded_df.columns:
                pairs = ss.uploaded_df[["item_name", "unit_cost"]].drop_duplicates("item_name")
                for _, pair in pairs.iterrows():
                    if pd.notna(pair["unit_cost"]):
                        current[str(pair["item_name"])] = float(pair["unit_cost"])
            for name, value in updates.items():
                if value is None or pd.isna(value):
                    current.pop(name, None)
                else:
                    current[name] = float(value)
            ss.uploaded_df = costs_lib.apply_cost_map(ss.uploaded_df, current)

        def submit_cost_updates(updates, source, notes=None):
            notes = notes or {}
            if not updates and not notes:
                st.info("No cost changes to save.")
                return
            with loading("Saving costs…"):
                result = costs_lib.save_cost_updates(
                    store, book, updates, notes=notes, source=source
                )
            if result["requires_confirmation"]:
                ss.pending_cost_save = {
                    "updates": updates,
                    "notes": notes,
                    "source": source,
                    "warnings": result["warnings"],
                }
                st.rerun()
            apply_cost_updates(updates)
            ss.pending_cost_save = None
            st.rerun()

        ss.setdefault("cost_phase", "costs")
        if ss.get("cost_phase", "costs") == "costs":
            st.markdown("### Add costs", unsafe_allow_html=True)
            st.caption(
                "Cost book sorted by revenue. Search, edit, or bulk paste unit costs; "
                "blank means uncosted, not zero. Skipping is allowed; profit stays gated until 95% coverage.",
                unsafe_allow_html=True,
            )

            sc1, sc2 = st.columns([3.2, 1.2])
            with sc1:
                search_q = st.text_input(
                    "Search cost book", placeholder="Search item or dish", key="cost_search"
                )
            with sc2:
                sort_by = st.selectbox(
                    "Sort by", ["Revenue (high to low)", "Item name (A-Z)"], key="cost_sort"
                )
            shown = costs_lib.search_cost_book(book, search_q)
            if sort_by.startswith("Item"):
                shown = shown.sort_values("item_name", kind="mergesort").reset_index(drop=True)
            else:
                shown = shown.sort_values(
                    ["revenue", "item_name"], ascending=[False, True], kind="mergesort"
                ).reset_index(drop=True)
            edit_frame = pd.DataFrame({
                "item_name": shown["item_name"],
                "dish": shown["dish"],
                "size_code": shown["size_code"],
                "category": shown["category"],
                "units": shown["units"],
                "revenue": shown["revenue"],
                "selling_price": shown["unit_price"],
                "cost_price": shown["unit_cost"],
                "note": shown["note"],
            })
            updates = {}
            note_updates = {}
            if edit_frame.empty:
                st.info("No cost-book items match that search.")
                edited = edit_frame
            else:
                editor_key = (
                    f"cost_editor_{len(search_q)}_{sum(ord(ch) for ch in search_q)}_"
                    f"{'name' if sort_by.startswith('Item') else 'revenue'}"
                )
                edited = st.data_editor(
                    edit_frame,
                    column_config={
                        "item_name": st.column_config.TextColumn("Item", disabled=True),
                        "dish": st.column_config.TextColumn("Dish", disabled=True),
                        "size_code": st.column_config.TextColumn("Size", disabled=True),
                        "category": st.column_config.TextColumn("Category", disabled=True),
                        "units": st.column_config.NumberColumn("Units", disabled=True, format="%.0f"),
                        "revenue": st.column_config.NumberColumn("Revenue", disabled=True, format="%.0f"),
                        "selling_price": st.column_config.NumberColumn("Selling price", disabled=True, format="%.2f"),
                        "cost_price": st.column_config.NumberColumn("Cost price", min_value=0.0, format="%.2f"),
                        "note": st.column_config.TextColumn("Note"),
                    },
                    hide_index=True,
                    width="stretch",
                    height=420,
                    key=editor_key,
                )
                originals = shown.set_index("item_name")
                for _, row in edited.iterrows():
                    name = str(row["item_name"])
                    old_cost = originals.at[name, "unit_cost"]
                    old_val = None if pd.isna(old_cost) else float(old_cost)
                    new_raw = row["cost_price"]
                    new_val = None if pd.isna(new_raw) else float(new_raw)
                    if new_val != old_val:
                        updates[name] = new_val
                    old_note = originals.at[name, "note"]
                    old_note_text = "" if pd.isna(old_note) else str(old_note)
                    new_note_raw = row.get("note", "")
                    new_note_text = "" if pd.isna(new_note_raw) else str(new_note_raw)
                    if new_note_text != old_note_text:
                        note_updates[name] = new_note_text

            pending = ss.get("pending_cost_save")
            if pending:
                warning_lines = [
                    f"{w['item_name']}: cost \u20a6{w['unit_cost']:,.2f} is above the "
                    f"selling price \u20a6{w['unit_price']:,.2f}"
                    for w in pending["warnings"][:10]
                ]
                st.warning(
                    "Negative margin warning. Nothing has been saved yet:\n\n- "
                    + "\n- ".join(warning_lines)
                )
                wc1, wc2 = st.columns([1.0, 1.6])
                with wc1:
                    if st.button("Save anyway", type="primary", key="cost_confirm_negative"):
                        with loading("Saving costs…"):
                            costs_lib.save_cost_updates(
                                store, book, pending["updates"],
                                notes=pending.get("notes"), source=pending["source"],
                                confirm_negative=True,
                            )
                        apply_cost_updates(pending["updates"])
                        ss.pending_cost_save = None
                        st.rerun()
                with wc2:
                    if st.button("Cancel negative-margin save", key="cost_cancel_negative"):
                        ss.pending_cost_save = None
                        st.rerun()

            cov = cost_coverage_detail(ss.uploaded_df)
            st.progress(
                min(max(cov["coverage"], 0.0), 1.0),
                text=f"{cov['coverage']:.2%} of revenue costed",
            )
            st.caption(costs_lib.gate_message(cov["coverage"], cov["uncosted_items"]))

            c1, c2 = st.columns(2)
            with c1:
                if st.button("Apply item costs", type="primary", key="apply_item_costs"):
                    submit_cost_updates(updates, "edit", notes=note_updates)
            with c2:
                if st.button("Skip item costs", key="skip_item_costs"):
                    st.rerun()

            with st.expander("Bulk paste costs (item_name, unit_cost)"):
                st.caption(
                    "Paste two columns: item_name and unit_cost. Optional header row. "
                    "A blank cost cell clears that item back to uncosted."
                )
                pasted = st.text_area(
                    "Bulk cost list", key="cost_bulk_text", height=150,
                    label_visibility="collapsed",
                )
                if st.button("Apply bulk paste", key="apply_bulk_costs"):
                    bulk_updates, bulk_errors = costs_lib.parse_bulk_costs(
                        pasted, valid_items=book["item_name"].tolist()
                    )
                    if bulk_errors:
                        st.error("Fix these lines before saving:\n\n- " + "\n- ".join(bulk_errors[:10]))
                    else:
                        submit_cost_updates(bulk_updates, "bulk_paste")

            st.markdown("---")
            nav1, nav2 = st.columns([1, 1])
            with nav1:
                if st.button("Skip costs for now", key="skip_costs_next_expenses", width="stretch"):
                    ss.cost_phase = "expenses"
                    st.rerun()
            with nav2:
                if st.button("Next: Expenses \u2192", key="next_to_expenses", type="primary", width="stretch"):
                    ss.cost_phase = "expenses"
                    st.rerun()

    if ss.get("cost_phase") == "expenses":
        if st.button("Back to costs", key="back_to_costs_phase", width="stretch"):
            ss.cost_phase = "costs"
            st.rerun()
        st.markdown("#### Expenses (rent, salaries, fuel, ...)", unsafe_allow_html=True)
        st.caption(
            "Add expenses with their payment date and spread. Each row is allocated over "
            "actual days; the daily equivalent preview updates before you save.",
            unsafe_allow_html=True,
        )
        ss.setdefault("expenses", [])

        def sync_uploaded_expenses():
            ss.uploaded_ex = _expense_frame(ss.expenses)

        date_series = pd.to_datetime(ss.uploaded_df["date"], errors="coerce").dropna()
        default_expense_date = (
            date_series.min().date() if not date_series.empty else pd.Timestamp.today().date()
        )
        ec1, ec2 = st.columns([1.25, 1.0])
        with ec1:
            e_date = st.date_input(
                "Expense date", value=default_expense_date, key="expense_date"
            )
        with ec2:
            spread_options = list(expenses_lib.SPREAD_MODES)
            e_spread = st.selectbox(
                "Spread", spread_options,
                index=spread_options.index("month"), key="expense_spread",
            )
        e_name = st.text_input(
            "Expense name", placeholder="e.g. Salary, Fuel, Rent", key="expense_name"
        )
        ec3, ec4 = st.columns([1.25, 1.0])
        with ec3:
            e_cat = st.selectbox("Category", CATEGORIES, key="expense_category")
        with ec4:
            e_amt = st.number_input(
                "Amount (\u20a6)", min_value=0.0, step=1000.0, key="expense_amount"
            )
        e_note = st.text_input("Note (optional)", key="expense_note")
        if e_amt > 0:
            pv = expenses_lib.daily_preview(e_date, float(e_amt), e_spread)
            st.caption(
                f"Daily equivalent: \u20a6{pv['daily_amount']:,.2f}/day over {pv['days']} day(s) "
                f"({pv['start']:%d %b %Y} \u2192 {pv['end']:%d %b %Y})."
            )
        if st.button("Add expense", type="primary", key="add_expense_btn"):
            if not e_name.strip():
                st.warning("Enter an expense name first.")
            elif float(e_amt) <= 0:
                st.warning("Enter an amount greater than zero.")
            else:
                sid = store.add_expense(
                    e_date, e_cat, e_name.strip(), float(e_amt), e_spread, e_note.strip()
                )
                ss.expenses.append({
                    "id": sid,
                    "name": e_name.strip(),
                    "category": e_cat,
                    "amount": float(e_amt),
                    "date": e_date,
                    "spread": e_spread,
                    "note": e_note.strip(),
                })
                sync_uploaded_expenses()
                ss.expense_calendar_year = e_date.year
                ss.expense_month_open = e_date.strftime("%Y-%m")
                st.rerun()

        if ss.expenses:
            MONTH_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                           "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
            MONTH_NAMES = ["January", "February", "March", "April", "May", "June",
                           "July", "August", "September", "October", "November", "December"]

            def _expense_ts(item):
                raw_when = item.get("date")
                try:
                    ts = pd.Timestamp(raw_when)
                    return None if pd.isna(ts) else ts
                except (TypeError, ValueError):
                    return None

            def _expense_value(item):
                raw_amt = item.get("amount")
                try:
                    return 0.0 if raw_amt is None or pd.isna(raw_amt) else float(raw_amt)
                except (TypeError, ValueError):
                    return 0.0

            total_expenses = sum(_expense_value(it) for it in ss.expenses)
            expense_years = set()
            covered_months = set()
            for item in ss.expenses:
                ts = _expense_ts(item)
                if ts is not None:
                    expense_years.add(ts.year)
                    covered_months.add(ts.strftime("%Y-%m"))
            sales_years = set()
            if ss.uploaded_df is not None and "date" in ss.uploaded_df:
                sales_dates = pd.to_datetime(ss.uploaded_df["date"], errors="coerce").dropna()
                sales_years = {int(y) for y in sales_dates.dt.year.unique()}
            years = sorted(expense_years | sales_years)
            if not years:
                years = [pd.Timestamp.today().year]
            if ss.get("expense_calendar_year") not in years:
                ss.expense_calendar_year = max(expense_years) if expense_years else years[0]
            selected_year = int(ss.expense_calendar_year)

            month_groups = {m: [] for m in range(1, 13)}
            undated = []
            for idx, item in enumerate(ss.expenses):
                ts = _expense_ts(item)
                if ts is None:
                    undated.append((idx, item))
                elif ts.year == selected_year:
                    month_groups[ts.month].append((idx, item))

            selected_month = ss.get("expense_month_open")
            if selected_month:
                try:
                    sm_y, sm_m = (int(p) for p in str(selected_month).split("-"))
                    if sm_y != selected_year or not (1 <= sm_m <= 12):
                        selected_month = None
                except (TypeError, ValueError):
                    selected_month = None
            ss.expense_month_open = selected_month

            def render_expense_entries(entries, close_month_key=None):
                head_cols = st.columns([3.2, 1.5, 1.2, 1.0, 1.35, 0.55])
                for hcol, (head, right) in zip(
                    head_cols,
                    [("Expense", False), ("Category", False), ("Date", False),
                     ("Spread", False), ("Amount", True), ("", False)],
                ):
                    with hcol:
                        head_cls = "expense-head expense-amount" if right else "expense-head"
                        st.markdown(f'<div class="{head_cls}">{head}</div>', unsafe_allow_html=True)
                for i, item in entries:
                    with st.container(key=f"expense_row_{i}"):
                        rc = st.columns([3.2, 1.5, 1.2, 1.0, 1.35, 0.55])
                        with rc[0]:
                            st.markdown(
                                f'<div class="expense-cell">{html.escape(item.get("name", ""))}</div>',
                                unsafe_allow_html=True,
                            )
                        with rc[1]:
                            st.markdown(
                                f'<div class="expense-cell expense-cat">{html.escape(item.get("category", ""))}</div>',
                                unsafe_allow_html=True,
                            )
                        with rc[2]:
                            when = item.get("date")
                            when_text = when.strftime("%d %b %Y") if hasattr(when, "strftime") else "\u2014"
                            st.markdown(f'<div class="expense-cell expense-cat">{when_text}</div>', unsafe_allow_html=True)
                        with rc[3]:
                            st.markdown(
                                f'<div class="expense-cell expense-cat">{html.escape(item.get("spread", "day"))}</div>',
                                unsafe_allow_html=True,
                            )
                        with rc[4]:
                            amount = item.get("amount")
                            amount_text = (
                                f"\u20a6{float(amount):,.0f}" if amount is not None and pd.notna(amount) else "\u2014"
                            )
                            st.markdown(
                                f'<div class="expense-cell expense-amount">{amount_text}</div>',
                                unsafe_allow_html=True,
                            )
                        with rc[5]:
                            if st.button("", icon=":material/delete:", key=f"expense_del_{i}", help="Remove expense"):
                                removed = ss.expenses.pop(i)
                                if removed.get("id") is not None:
                                    store.delete_expense(int(removed["id"]))
                                sync_uploaded_expenses()
                                if close_month_key:
                                    still_has = any(
                                        (_expense_ts(x) is not None
                                         and _expense_ts(x).strftime("%Y-%m") == close_month_key)
                                        for x in ss.expenses
                                    )
                                    if not still_has:
                                        ss.expense_month_open = None
                                st.rerun()

            with st.container(key="expense_table"):
                st.markdown(
                    '<div class="expense-summary">'
                    f'<div><span>Total expenses</span><b>\u20a6{total_expenses:,.0f}</b></div>'
                    f'<div><span>Entries</span><b>{len(ss.expenses):,}</b></div>'
                    f'<div><span>Months covered</span><b>{len(covered_months):,}</b></div>'
                    '</div>'
                    '<div class="expense-group-label">Expenses by month \u2014 pick a month to view or remove entries</div>',
                    unsafe_allow_html=True,
                )
                yc = st.columns([0.55, 0.9, 0.55, 8.0], vertical_alignment="center", gap="small")
                year_idx = years.index(selected_year)
                with yc[0]:
                    if st.button(
                        "", icon=":material/chevron_left:", key="expense_year_prev",
                        disabled=year_idx == 0, help="Previous year",
                    ):
                        ss.expense_calendar_year = years[year_idx - 1]
                        ss.expense_month_open = None
                        st.rerun()
                with yc[1]:
                    st.markdown(
                        f'<div class="expense-year-label">{selected_year}</div>',
                        unsafe_allow_html=True,
                    )
                with yc[2]:
                    if st.button(
                        "", icon=":material/chevron_right:", key="expense_year_next",
                        disabled=year_idx == len(years) - 1, help="Next year",
                    ):
                        ss.expense_calendar_year = years[year_idx + 1]
                        ss.expense_month_open = None
                        st.rerun()

                with st.container(key="expense_calendar_grid"):
                    for start_month in (1, 5, 9):
                        row_cols = st.columns(4, gap="small")
                        for col, month_num in zip(row_cols, range(start_month, start_month + 4)):
                            entries = month_groups[month_num]
                            month_total = sum(_expense_value(it) for _, it in entries)
                            mk = f"{selected_year}-{month_num:02d}"
                            safe_mk = mk.replace("-", "_")
                            active = selected_month == mk
                            state = "on" if active else "off"
                            emptiness = "has" if entries else "empty"
                            if entries:
                                entry_word = "entry" if len(entries) == 1 else "entries"
                                label = (
                                    f"{MONTH_SHORT[month_num - 1]}\n"
                                    f"\u20a6{month_total:,.0f} \u00b7 {len(entries)} {entry_word}"
                                )
                            else:
                                label = f"{MONTH_SHORT[month_num - 1]}\nNo entries"
                            with col:
                                with st.container(key=f"expense_card_{safe_mk}_{state}_{emptiness}"):
                                    if st.button(
                                        label, key=f"expense_month_btn_{safe_mk}",
                                        width="stretch",
                                    ):
                                        ss.expense_month_open = None if active else mk
                                        st.rerun()

                if selected_month:
                    sm_y, sm_m = (int(p) for p in selected_month.split("-"))
                    entries = month_groups[sm_m]
                    month_total = sum(_expense_value(it) for _, it in entries)
                    entry_word = "entry" if len(entries) == 1 else "entries"
                    with st.container(key="expense_month_panel"):
                        st.markdown(
                            '<div class="expense-month-panel-head">'
                            f'<div><span class="expense-month-name">{MONTH_NAMES[sm_m - 1]} {sm_y}</span>'
                            f'<span class="expense-month-meta">{len(entries)} {entry_word}</span></div>'
                            f'<b>\u20a6{month_total:,.0f}</b>'
                            '</div>',
                            unsafe_allow_html=True,
                        )
                        if entries:
                            render_expense_entries(entries, close_month_key=selected_month)
                        else:
                            st.markdown(
                                '<div class="expense-empty-month">No entries in this month.</div>',
                                unsafe_allow_html=True,
                            )

                if undated:
                    undated_total = sum(_expense_value(it) for _, it in undated)
                    entry_word = "entry" if len(undated) == 1 else "entries"
                    with st.container(key="expense_undated_panel"):
                        st.markdown(
                            '<div class="expense-month-panel-head">'
                            f'<div><span class="expense-month-name">Undated</span>'
                            f'<span class="expense-month-meta">{len(undated)} {entry_word}</span></div>'
                            f'<b>\u20a6{undated_total:,.0f}</b>'
                            '</div>',
                            unsafe_allow_html=True,
                        )
                        render_expense_entries(undated)
            with st.expander("Edit expense ledger"):
                ledger_rows = []
                for item in ss.expenses:
                    ledger_rows.append({
                        "id": item.get("id"),
                        "date": item.get("date"),
                        "category": item.get("category"),
                        "detail": item.get("name"),
                        "amount": item.get("amount"),
                        "spread": item.get("spread") or "day",
                        "note": item.get("note") or "",
                    })
                ledger_df = pd.DataFrame(ledger_rows)
                edited_ledger = st.data_editor(
                    ledger_df,
                    column_config={
                        "id": st.column_config.NumberColumn("ID", disabled=True, format="%.0f"),
                        "date": st.column_config.DateColumn("Date"),
                        "category": st.column_config.SelectboxColumn("Category", options=CATEGORIES),
                        "detail": st.column_config.TextColumn("Expense"),
                        "amount": st.column_config.NumberColumn("Amount", min_value=0.0, format="%.2f"),
                        "spread": st.column_config.SelectboxColumn("Spread", options=list(expenses_lib.SPREAD_MODES)),
                        "note": st.column_config.TextColumn("Note"),
                    },
                    hide_index=True,
                    width="stretch",
                    key="expense_ledger_editor",
                )
                if st.button("Save expense changes", key="save_expense_changes"):
                    changed_any = False
                    for original, row in zip(ss.expenses, edited_ledger.to_dict("records")):
                        edits = {}
                        new_amount = row.get("amount")
                        old_amount = original.get("amount")
                        if pd.notna(new_amount):
                            if old_amount is None or pd.isna(old_amount) or float(new_amount) != float(old_amount):
                                edits["amount"] = float(new_amount)
                        new_date = row.get("date")
                        if new_date is not None and pd.notna(new_date):
                            parsed_date = pd.Timestamp(new_date).date()
                            if parsed_date != original.get("date"):
                                edits["date"] = parsed_date
                        if row.get("category") != original.get("category"):
                            edits["category"] = row.get("category") or "Miscellaneous"
                        if row.get("detail") != original.get("name"):
                            edits["detail"] = row.get("detail") or ""
                        if row.get("spread") != (original.get("spread") or "day"):
                            edits["spread"] = row.get("spread") or "day"
                        if (row.get("note") or "") != (original.get("note") or ""):
                            edits["note"] = row.get("note") or ""
                        if edits and original.get("id") is not None:
                            try:
                                updated = store.update_expense(int(original["id"]), **edits)
                            except (ValueError, KeyError) as exc:
                                st.error(f"Could not update {original.get('name', '')}: {exc}")
                                continue
                            original.update({
                                "name": updated.get("detail") or "",
                                "category": updated.get("category") or "",
                                "amount": updated.get("amount"),
                                "date": pd.Timestamp(updated["date"]).date() if updated.get("date") else original.get("date"),
                                "spread": updated.get("spread") or "day",
                                "note": updated.get("note") or "",
                            })
                            changed_any = True
                    if changed_any:
                        sync_uploaded_expenses()
                        st.rerun()
                    else:
                        st.info("No expense changes to save.")
        else:
            st.caption("No expenses added yet.")
        if st.button("Continue to dashboard", type="primary"):
            ss.step = 3
            ss.begun = True
            ss.dashboard_loader = True
            st.rerun()


def _load_custom_chart_pages():
    if "custom_chart_pages" in ss:
        return ss["custom_chart_pages"]
    pages = []
    try:
        store = get_store()
        raw = store.get_setting("custom_chart_pages", "[]")
        import json
        loaded = json.loads(raw or "[]")
        if isinstance(loaded, list):
            for i, item in enumerate(loaded):
                if isinstance(item, dict):
                    pages.append({
                        "id": str(item.get("id") or f"custom_{i+1}"),
                        "name": str(item.get("name") or f"Custom {i+1}"),
                        "state": item.get("state") if isinstance(item.get("state"), dict) else {},
                    })
    except Exception:
        pages = []
    ss["custom_chart_pages"] = pages
    return pages


def _save_custom_chart_pages(pages):
    ss["custom_chart_pages"] = pages
    try:
        store = get_store()
        import json
        store.set_setting("custom_chart_pages", json.dumps(pages))
    except Exception:
        pass


def _ask_sandwich_context(sales_df, expenses_df, ctx):
    import crm as crm_lib
    store = get_store()
    try:
        customers = store.list_customers()
    except Exception:
        customers = []
    try:
        attributions = store.list_transaction_attributions(status="matched")
    except Exception:
        attributions = []
    try:
        receipts_for_metrics = crm_lib.receipt_summaries(sales_df)
        if not receipts_for_metrics:
            receipts_for_metrics = store.list_receipt_summaries(limit=5000)
        rdf = pd.DataFrame(receipts_for_metrics)
        if not rdf.empty and "receipt_key" in rdf.columns:
            sales_for_metrics = rdf.rename(columns={"receipt_total": "line_total"})
            if "item_name" not in sales_for_metrics.columns:
                sales_for_metrics["item_name"] = "Receipt"
            if "qty" not in sales_for_metrics.columns:
                sales_for_metrics["qty"] = 1
        else:
            sales_for_metrics = sales_df
        customers = crm_lib.enrich_customers_with_linked_metrics(customers, sales_for_metrics, attributions)
    except Exception:
        pass
    return build_restaurant_context(
        restaurant=store.get_restaurant(),
        plan=ss.get("plan"),
        sales_df=sales_df,
        expenses_df=expenses_df,
        filter_context=ctx,
        customers=customers,
        attributions=attributions,
    )


def _render_ask_sandwich_body(*, sales_df, expenses_df, ctx) -> None:
    """Read-only AI guidance grounded in deterministic restaurant context."""
    st.caption(
        "Ask about sales, profit, customers, or run what-if calculations. "
        "Answers use your loaded data (deterministic). What-ifs are in-memory only ? no files/DB changed."
    )
    context = _ask_sandwich_context(sales_df, expenses_df, ctx)

    suggestions = [
        ("How are we doing?", "Give me a performance summary"),
        ("Why is net profit locked?", "Why is net profit locked?"),
        ("What if costs drop 5%?", "What if costs drop 5%?"),
        ("Receipt matching?", "How many receipts are linked to customers and what does it mean?"),
    ]
    st.markdown('<div class="crm-mini-label">Quick questions</div>', unsafe_allow_html=True)
    cols = st.columns(2, gap="small")
    for i, (label, question) in enumerate(suggestions):
        with cols[i % 2]:
            if st.button(label, key=f"ask_suggest_{i}", width="stretch"):
                ss["ask_sandwich_prompt"] = question
                ss["ask_sandwich_answer"] = answer_question(question, context, use_local_model=True)

    prompt = st.text_area(
        "Ask your own question",
        key="ask_sandwich_prompt",
        placeholder="e.g. What changed this period? What if prices go up 10%? How many consented customers do I have?",
        height=90,
    )
    c1, c2 = st.columns([1, 2])
    with c1:
        ask = st.button("Ask", key="ask_sandwich_run", type="primary", width="stretch")
    with c2:
        st.caption("Optional local model: SANDWICH_OLLAMA_MODEL. No Gemini/ChatGPT.")

    if ask:
        result = answer_question(prompt, context, use_local_model=True)
        ss["ask_sandwich_answer"] = result

    if not ss.get("ask_sandwich_answer"):
        ss["ask_sandwich_answer"] = answer_question("Give me a performance summary", context, use_local_model=False)

    result = ss.get("ask_sandwich_answer")
    if result:
        st.markdown("**Answer**")
        st.markdown(result.get("answer") or "")
        st.caption(f"Mode: {result.get('mode', 'deterministic')} ? read-only ? no files/DB changed")

    with st.expander("See context used (deterministic)", expanded=False):
        st.json({
            "restaurant": context.get("restaurant"),
            "filters": context.get("filters"),
            "data": context.get("data"),
            "kpis": context.get("kpis"),
            "gate": context.get("gate"),
            "crm": context.get("crm"),
            "top_items": context.get("top_items"),
        })


@st.dialog("Ask Sandwich", width="large")
def ask_sandwich_dialog(sales_df, expenses_df, ctx):
    _render_ask_sandwich_body(sales_df=sales_df, expenses_df=expenses_df, ctx=ctx)


THEME_PRESETS = {
    "Sandwich": {
        "label": "Sandwich (default)",
        "accent": "#E87500",
        "accent_hover": "#D46900",
        "accent_light": "#FFF4E6",
        "accent_border": "#F9DCC0",
        "bg": "#F6F7F9",
        "surface": "#FFFFFF",
        "text": "#1E222B",
        "muted": "#5A5F6A",
        "muted2": "#8A8F98",
        "line": "#E3E5E8",
    },
    "Ocean": {
        "label": "Ocean",
        "accent": "#0F766E",
        "accent_hover": "#115E59",
        "accent_light": "#ECFEFF",
        "accent_border": "#BEE3E6",
        "bg": "#F3F8FA",
        "surface": "#FFFFFF",
        "text": "#102A43",
        "muted": "#486581",
        "muted2": "#7B8794",
        "line": "#D9E2EC",
    },
    "Forest": {
        "label": "Forest",
        "accent": "#2F855A",
        "accent_hover": "#276749",
        "accent_light": "#F0FFF4",
        "accent_border": "#C6F6D5",
        "bg": "#F5F8F5",
        "surface": "#FFFFFF",
        "text": "#1C2B1F",
        "muted": "#4A5D50",
        "muted2": "#7C8F82",
        "line": "#DCE7DF",
    },
    "Midnight": {
        "label": "Midnight",
        "accent": "#F59E0B",
        "accent_hover": "#D97706",
        "accent_light": "#3A2A12",
        "accent_border": "#6B4A12",
        "bg": "#111827",
        "surface": "#1F2937",
        "text": "#F9FAFB",
        "muted": "#D1D5DB",
        "muted2": "#9CA3AF",
        "line": "#374151",
    },
}


def apply_saved_preferences() -> None:
    """Apply tenant settings (currency/theme) for signed-in sessions."""
    if not ss.get("authed", False):
        currency_lib.set_currency(currency_lib.DEFAULT_CURRENCY["code"], currency_lib.DEFAULT_CURRENCY["symbol"])
        return
    try:
        store = get_store()
        code = store.get_setting("currency_code", currency_lib.DEFAULT_CURRENCY["code"]) or "NGN"
        symbol = store.get_setting("currency_symbol", currency_lib.DEFAULT_CURRENCY["symbol"]) or "₦"
        currency_lib.set_currency(code, symbol)
        ss["theme_preset"] = store.get_setting("ui_theme_preset", "Sandwich") or "Sandwich"
    except Exception:
        currency_lib.set_currency(currency_lib.DEFAULT_CURRENCY["code"], currency_lib.DEFAULT_CURRENCY["symbol"])


def apply_theme_preset(preset_name: str | None = None) -> None:
    preset = THEME_PRESETS.get(preset_name or ss.get("theme_preset") or "Sandwich", THEME_PRESETS["Sandwich"])
    is_dark = (preset_name or ss.get("theme_preset") or "Sandwich") == "Midnight"
    try:
        from ui_components import set_chart_theme
        set_chart_theme(dark=is_dark)
    except Exception:
        pass
    header_bg = "rgba(17,24,39,.92)" if is_dark else "rgba(255,255,255,.92)"
    card_shadow = "0 1px 2px rgba(0,0,0,.35)" if is_dark else "0 1px 2px rgba(0,0,0,.03)"
    st.markdown(
        f"""
        <style>
        :root {{
          --accent: {preset['accent']};
          --accent-hover: {preset['accent_hover']};
          --accent-light: {preset['accent_light']};
          --accent-border: {preset.get('accent_border', preset['accent_light'])};
          --bg: {preset['bg']};
          --page: {preset['bg']};
          --surface: {preset['surface']};
          --text: {preset['text']};
          --ink: {preset['text']};
          --ink-2: {preset.get('muted', preset['text'])};
          --muted: {preset.get('muted', '#5A5F6A')};
          --muted-2: {preset.get('muted2', '#8A8F98')};
          --line: {preset.get('line', '#E3E5E8')};
        }}
        html, body, .stApp {{ background: {preset['bg']} !important; color: {preset['text']} !important; }}
        [data-testid="stAppViewContainer"], [data-testid="stHeader"], [data-testid="stSidebar"] {{
          background: {preset['bg']} !important; color: {preset['text']} !important;
        }}
        .st-key-site_header {{
          background: {header_bg} !important;
          border-bottom: 1px solid {preset.get('line', '#E3E5E8')} !important;
        }}
        .st-key-site_header button p,
        .st-key-site_header .logo-wordmark,
        .st-key-site_header [data-testid="stMarkdownContainer"] p {{
          color: {preset['text']} !important;
        }}
        .st-key-site_header .st-key-nav_signout button p {{ color: {preset.get('muted', '#5A5F6A')} !important; }}
        [data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] p,
        [data-testid="stMarkdownContainer"] li, [data-testid="stMarkdownContainer"] span,
        [data-testid="stMarkdownContainer"] h1, [data-testid="stMarkdownContainer"] h2,
        [data-testid="stMarkdownContainer"] h3, [data-testid="stMarkdownContainer"] h4,
        [data-testid="stMarkdownContainer"] strong,
        [data-testid="stText"], .stCaption, label, .stSelectbox label, .stTextInput label,
        .stTextArea label, .stDateInput label, .stMultiSelect label {{
          color: {preset['text']} !important;
        }}
        .stCaption, [data-testid="stCaptionContainer"] * {{
          color: {preset.get('muted', '#5A5F6A')} !important;
        }}
        .kpi-card, .chart-card, .table-card, .join-card, .crm-detail-card, .crm-passport-empty,
        .crm-locked, .crm-success, .st-key-crm_qr_card, .st-key-crm_passport, .st-key-card_table_customers,
        .st-key-dashboard [class*="st-key-chart_"], .st-key-dashboard [class*="st-key-card_"],
        .gate-panel, .expense-summary > div, [class*="st-key-expense_month_panel"],
        [class*="st-key-expense_undated_panel"], [class*="st-key-expense_card_"] .stButton button,
        .mini-kpi, .st-key-export_bar, .st-key-feature_band,
        .st-key-feature_1, .st-key-feature_2, .st-key-feature_3 {{
          background: {preset['surface']} !important;
          color: {preset['text']} !important;
          border-color: {preset.get('line', '#E3E5E8')} !important;
          box-shadow: {card_shadow} !important;
        }}
        [class*="st-key-expense_row_"]:hover, [class*="st-key-expense_row_"]:focus-within {{
          background: {preset.get('accent_light', '#FFF4E6')}22 !important;
        }}
        .kpi-grid {{ margin-bottom: 1rem !important; gap: 1rem !important; }}
        .st-key-dashboard [data-testid="stHorizontalBlock"] {{ row-gap: 0.8rem; }}
        .chart-card, [data-testid="stVerticalBlockBorderWrapper"] {{ margin-bottom: 0.25rem; }}
        .st-key-dashboard [data-testid="stDownloadButton"] button,
        .st-key-new_upload button, .st-key-demo_pricing button {{
          background: {preset['surface']} !important;
          color: {preset['text']} !important;
          border-color: {preset.get('line', '#E3E5E8')} !important;
        }}
        .st-key-dashboard [data-testid="stDownloadButton"] button p,
        .st-key-new_upload button p, .st-key-demo_pricing button p {{
          color: {preset['text']} !important;
        }}
        .kpi-label, .kpi-card .label, .chart-title, .chart-card-sub, .table-title, .crm-mini-label, .crm-detail-row span,
        .crm-passport-kicker, .dash-eyebrow, .eyebrow-text, .fact-row span, .export-head span,
        .gate-panel .gate-body, .gate-panel .gate-extra, .expense-cat, .expense-head, .step-label,
        .preview-eyebrow, .preview-chart-label {{
          color: {preset.get('muted2', '#8A8F98')} !important;
        }}
        .kpi-value, .kpi-card .value, .kpi-card .cap, .crm-detail-title, .crm-passport-empty-title, .dash-title, .section-h2,
        .fact-row b, .export-head b, .page-question, .gate-panel .gate-head,
        .expense-cell, .expense-amount, .expense-month-name, .expense-month-meta, .expense-year-label,
        .preview-title, .mini-kpi .value, .mini-kpi .label {{
          color: {preset['text']} !important;
        }}
        [data-testid="stDataFrame"], [data-testid="stTable"] {{
          background: {preset['surface']} !important;
        }}
        [data-testid="stMarkdownContainer"] table,
        [data-testid="stMarkdownContainer"] th,
        [data-testid="stMarkdownContainer"] td {{
          color: {preset['text']} !important;
          border-color: {preset.get('line', '#E3E5E8')} !important;
          background: transparent !important;
        }}
        [data-testid="stMarkdownContainer"] th {{
          background: {preset['surface']} !important;
          font-weight: 700 !important;
        }}
        [data-testid="stMarkdownContainer"] tr:nth-child(even) td {{
          background: {preset['surface']}22 !important;
        }}
        .stDataFrame, .stDataFrame * {{
          color: {preset['text']} !important;
        }}
        /* dialogs / modals (Ask Sandwich, etc.) */
        [data-testid="stDialog"], [data-testid="stDialog"] > div, [role="dialog"] {{
          background: {preset['surface']} !important;
          color: {preset['text']} !important;
        }}
        [data-testid="stDialog"] p, [data-testid="stDialog"] span, [data-testid="stDialog"] label,
        [data-testid="stDialog"] h1, [data-testid="stDialog"] h2, [data-testid="stDialog"] h3,
        [data-testid="stDialog"] li, [data-testid="stDialog"] div {{
          color: {preset['text']};
        }}
        [data-testid="stDialog"] [data-testid="stCaptionContainer"] * {{
          color: {preset.get('muted', '#5A5F6A')} !important;
        }}
        [data-testid="stDialog"] .stButton > button {{
          background: {preset['surface']} !important;
          color: {preset['text']} !important;
          border-color: {preset.get('line', '#E3E5E8')} !important;
        }}
        [data-testid="stDialog"] .stButton > button p {{
          color: {preset['text']} !important;
        }}
        /* plotly text */
        .js-plotly-plot .plotly text {{ fill: {preset.get('muted', '#5A5F6A')} !important; }}
        /* alerts / expanders / misc */
        [data-testid="stAlert"] * {{ color: inherit !important; }}
        [data-testid="stExpander"] details,
        .st-key-dashboard [data-testid="stExpander"],
        .st-key-dashboard_filters [data-testid="stExpander"] {{
          background: {preset['surface']} !important;
          border-color: {preset.get('line', '#E3E5E8')} !important;
          color: {preset['text']} !important;
        }}
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary p,
        .st-key-dashboard [data-testid="stExpander"] summary p,
        .st-key-dashboard_filters [data-testid="stExpander"] summary p {{
          color: {preset['text']} !important;
        }}
        .st-key-dashboard [data-testid="stExpander"] [data-baseweb="select"] > div,
        .st-key-dashboard_filters [data-testid="stExpander"] [data-baseweb="select"] > div,
        .st-key-dashboard [data-testid="stExpander"] [data-baseweb="input"] > div {{
          background: {preset['surface']} !important;
          border-color: {preset.get('line', '#E3E5E8')} !important;
          color: {preset['text']} !important;
        }}
        .st-key-dashboard [data-testid="stExpander"] .stButton button,
        .st-key-dashboard_filters [data-testid="stExpander"] .stButton button {{
          background: {preset['surface']} !important;
          color: {preset['text']} !important;
          border-color: {preset.get('line', '#E3E5E8')} !important;
        }}
        .stTabs [data-baseweb="tab-list"] {{ background: transparent !important; }}
        div[data-baseweb="popover"], div[data-baseweb="popover"] * {{
          color: {preset['text']} !important;
        }}
        div[data-baseweb="popover"] > div {{
          background: {preset['surface']} !important;
          border-color: {preset.get('line', '#E3E5E8')} !important;
        }}
        li[role="option"] {{ color: {preset['text']} !important; background: {preset['surface']} !important; }}
        /* form controls */
        div[data-baseweb="input"] > div, div[data-baseweb="select"] > div,
        div[data-baseweb="base-input"] > div, textarea {{
          background: {preset['surface']} !important;
          color: {preset['text']} !important;
          border-color: {preset.get('line', '#E3E5E8')} !important;
        }}
        input, textarea {{ color: {preset['text']} !important; }}
        /* buttons (secondary) */
        .stButton > button {{
          border-color: {preset.get('line', '#E3E5E8')} !important;
          background: {preset['surface']} !important;
          color: {preset['text']} !important;
        }}
        .stButton > button p, .stButton > button span, .stButton > button div {{
          color: {preset['text']} !important;
        }}
        [class*="st-key-dash_tab_"] button,
        [class*="st-key-dash_tab_"] button p,
        [class*="st-key-dash_tab_"] button span,
        .st-key-dash_add_chart_page button,
        .st-key-dash_add_chart_page button p,
        .st-key-dash_add_chart_page button span {{
          color: {preset['text']} !important;
        }}
        [class*="st-key-dash_tab_"] button,
        .st-key-dash_add_chart_page button {{
          background: {preset['surface']} !important;
          border-color: {preset.get('line', '#E3E5E8')} !important;
        }}
        [class*="st-key-dash_tab_"] button[kind="primary"],
        [class*="st-key-dash_tab_"] button[data-testid="stBaseButton-primary"],
        [class*="st-key-dash_tab_"] button[kind="primary"] p,
        [class*="st-key-dash_tab_"] button[data-testid="stBaseButton-primary"] p {{
          color: #FFFFFF !important;
          background: {preset['accent']} !important;
          border-color: {preset['accent']} !important;
        }}
        .stButton > button[kind="primary"],
        .stButton > button[data-testid="stBaseButton-primary"] {{
          background: {preset['accent']} !important;
          color: #FFFFFF !important;
          border-color: {preset['accent']} !important;
        }}
        .stButton > button[kind="primary"] p, .stButton > button[kind="primary"] span, .stButton > button[kind="primary"] div,
        .stButton > button[data-testid="stBaseButton-primary"] p, .stButton > button[data-testid="stBaseButton-primary"] span, .stButton > button[data-testid="stBaseButton-primary"] div {{
          color: #FFFFFF !important;
        }}
        /* keep primary/accent buttons readable */
        .st-key-home_cta_primary button, .st-key-home_cta_primary button *,
        .st-key-nav_launch button, .st-key-nav_launch button *,
        .st-key-demo_use_own button, .st-key-demo_use_own button *,
        .st-key-ws_signin button, .st-key-ws_signin button *,
        .st-key-cta_band button, .st-key-cta_band button *,
        .st-key-plan_Growth button, .st-key-plan_Growth button *,
        .st-key-auth_card [data-testid="stFormSubmitButton"] button,
        .st-key-auth_card [data-testid="stFormSubmitButton"] button *,
        .st-key-checkout_card [data-testid="stFormSubmitButton"] button,
        .st-key-checkout_card [data-testid="stFormSubmitButton"] button *,
        .st-key-join_page [data-testid="stFormSubmitButton"] button,
        .st-key-join_page [data-testid="stFormSubmitButton"] button *,
        [data-testid="stFileUploaderDropzone"] button,
        [data-testid="stFileUploaderDropzone"] button * {{
          color: #FFFFFF !important;
        }}
        /* file uploader / dropzone */
        [data-testid="stFileUploader"], [data-testid="stFileUploader"] * {{
          color: {preset['text']} !important;
        }}
        [data-testid="stFileUploaderDropzone"] {{
          background: {preset['surface']} !important;
          border: 1px dashed {preset.get('muted2', '#8A8F98')} !important;
        }}
        [data-testid="stFileUploaderDropzone"] small,
        [data-testid="stFileUploaderDropzone"] span,
        [data-testid="stFileUploaderDropzone"] p {{
          color: {preset.get('muted', '#5A5F6A')} !important;
        }}
        [data-testid="stFileUploaderDropzone"] button {{
          background: {preset['accent']} !important;
          color: #FFFFFF !important;
          border: none !important;
        }}
        [data-testid="stFileUploaderDropzone"] button * {{
          color: #FFFFFF !important;
        }}
        /* metrics / tabs / expanders */
        [data-testid="stMetricValue"], [data-testid="stMetricLabel"] p,
        [data-testid="stExpander"] summary, [data-testid="stExpander"] summary * {{
          color: {preset['text']} !important;
        }}
        [data-testid="stMetricLabel"] p {{ color: {preset.get('muted', '#5A5F6A')} !important; }}
        button[data-baseweb="tab"] {{ color: {preset.get('muted', '#5A5F6A')} !important; }}
        button[data-baseweb="tab"][aria-selected="true"] {{ color: {preset['text']} !important; }}
        .step-pill, .step-pill span, .step-pill p {{ color: inherit; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_settings():
    if not ss.get("authed", False):
        st.info("Sign in to manage settings.")
        return
    store = get_store()
    st.markdown(
        '<div class="dash-head"><span class="dash-eyebrow">Settings</span>'
        '<div class="dash-title">Workspace settings</div>'
        '<p class="dash-sub">Change how your dashboard looks and how money is displayed.</p></div>',
        unsafe_allow_html=True,
    )

    current_theme = store.get_setting("ui_theme_preset", ss.get("theme_preset", "Sandwich")) or "Sandwich"
    cur_code = store.get_setting("currency_code", currency_lib.currency_code()) or "NGN"
    cur_symbol = store.get_setting("currency_symbol", currency_lib.currency_symbol()) or "₦"

    with st.form("settings_form"):
        st.markdown("### Appearance")
        theme_labels = {k: v["label"] for k, v in THEME_PRESETS.items()}
        theme_key = st.selectbox(
            "Color template",
            options=list(THEME_PRESETS.keys()),
            format_func=lambda k: theme_labels.get(k, k),
            index=list(THEME_PRESETS.keys()).index(current_theme) if current_theme in THEME_PRESETS else 0,
            key="settings_theme",
        )

        st.markdown("### Currency")
        preset_codes = [p["code"] for p in currency_lib.PRESETS] + ["CUSTOM"]
        default_code = cur_code if cur_code in preset_codes else "CUSTOM"
        code_choice = st.selectbox("Currency code/format", options=preset_codes, index=preset_codes.index(default_code), key="settings_currency_code")
        custom_code = st.text_input("Custom currency code", value=cur_code if default_code == "CUSTOM" else "", key="settings_custom_code")
        preset_symbol = next((p["symbol"] for p in currency_lib.PRESETS if p["code"] == code_choice), cur_symbol)
        symbol = st.text_input("Currency symbol", value=cur_symbol or preset_symbol, key="settings_currency_symbol")
        st.caption(f"Preview: {symbol}12,345,678 ({(custom_code.strip().upper() if code_choice == 'CUSTOM' else code_choice)})")

        saved = st.form_submit_button("Save settings", type="primary")
    if saved:
        final_code = (custom_code.strip().upper() if code_choice == "CUSTOM" else code_choice) or "NGN"
        final_symbol = symbol.strip() or "₦"
        store.set_setting("ui_theme_preset", theme_key)
        store.set_setting("currency_code", final_code)
        store.set_setting("currency_symbol", final_symbol)
        currency_lib.set_currency(final_code, final_symbol)
        ss["theme_preset"] = theme_key
        st.success("Settings saved. Charts and money displays will use the new currency/theme.")
        st.rerun()


def render_ask_sandwich(*, sales_df, expenses_df, ctx) -> None:
    """Floating launcher for Ask Sandwich."""
    st.markdown(
        """
        <style>
        .ask-fab-hint {
          position: fixed;
          right: 1.25rem;
          bottom: calc(1.25rem + 62px);
          z-index: 1001;
          background: #FFFFFF;
          color: #1E222B;
          border: 1px solid var(--line);
          border-radius: 999px;
          padding: .45rem .8rem;
          font-size: .78rem;
          font-weight: 600;
          box-shadow: 0 8px 20px rgba(30,34,43,.10);
          pointer-events: none;
        }
        .ask-fab-hint:after {
          content: "";
          position: absolute;
          right: 1.4rem;
          bottom: -6px;
          width: 10px;
          height: 10px;
          background: #FFFFFF;
          border-right: 1px solid var(--line);
          border-bottom: 1px solid var(--line);
          transform: rotate(45deg);
        }
        .st-key-ask_sandwich_fab {
          position: fixed !important;
          right: 1.25rem !important;
          bottom: calc(1.25rem + 5px) !important;
          z-index: 1001 !important;
          width: auto !important;
        }
        .st-key-ask_sandwich_fab button {
          border-radius: 999px !important;
          padding: 0.82rem 1.15rem !important;
          box-shadow: 0 10px 24px rgba(232,117,0,.28) !important;
          font-weight: 700 !important;
          white-space: nowrap !important;
          gap: .45rem !important;
        }
        </style>
        <div class="ask-fab-hint">Ask me anything</div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("??  Ask Sandwich", key="ask_sandwich_fab", type="primary"):
        ask_sandwich_dialog(sales_df, expenses_df, ctx)


def render_workspace():
    if not ss.get("authed", False):
        st.markdown(
            """
            <div class="page-head">
              <span class="eyebrow-text">My data</span>
              <h1>Sign in to use your own data</h1>
              <p>Your uploads, analytics and customer book are protected by a login.</p>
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

    head1, head2 = st.columns([2.55, 1.6], vertical_alignment="bottom", gap="small")
    with head1:
        st.markdown(
            '<div class="dash-head"><span class="dash-eyebrow">My data</span>'
            '<div class="dash-title">My analytics dashboard</div>'
            f'<p class="dash-sub">{ss.user} &middot; {ss.plan or "Demo"} plan &middot; '
            'Customer CRM lives under Customers</p></div>',
            unsafe_allow_html=True,
        )
    with head2:
        hc1, hc2 = st.columns(2, gap="small")
        with hc1:
            if st.button("Edit costs & expenses", key="edit_costs_btn", width="stretch"):
                ss.begun = False
                ss.step = 2
                ss.cost_phase = "costs"
                ss.pending_upload = None
                ss.reupload_open = False
                st.rerun()
        with hc2:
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
                ss.pending_cost_save = None
                ss.upload_analysis = None
                clear_filters()
                st.rerun()
    if ss.uploaded_df is None:
        df_demo, ex_demo = demo_dataset()
        render_dashboard(df_demo, ex_demo, demo=True)
        return
    if ss.get("dashboard_loader"):
        ss.dashboard_loader = False
        with loading("Building your dashboard…"):
            render_dashboard(ss.uploaded_df, ss.uploaded_ex, demo=False)
        return
    render_dashboard(ss.uploaded_df, ss.uploaded_ex, demo=False)


def render_public_join_route(slug):
    default_store = get_store()
    restaurant = default_store.get_restaurant_by_slug(slug)
    if restaurant is None:
        st.markdown(
            """
            <div class="join-head" style="margin-top:3rem">
              <span class="eyebrow-text">Table signup</span>
              <h1>This signup link is not active</h1>
              <p>Ask the restaurant for a fresh QR code or signup link.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return
    store = default_store if restaurant["id"] == APP_RESTAURANT_ID else get_store(restaurant)
    render_public_join(restaurant, store, logo_html())


def render_customers():
    if not ss.get("authed", False):
        st.markdown(
            """
            <div class="page-head">
              <span class="eyebrow-text">Customers</span>
              <h1>Sign in to open the customer book</h1>
              <p>Customer records are private to the restaurant and protected by a login.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        c1, c2, c3 = st.columns([1.6, 1.0, 1.6])
        with c2:
            if st.button("Sign in", key="crm_signin", width="stretch"):
                ss.account_mode = "Sign in"
                navigate("Account")
        return
    store = get_store()
    sales_df = ss.get("uploaded_df")
    render_customers_page(
        store,
        plan=ss.get("plan"),
        user=ss.get("user") or "",
        restaurant=store.get_restaurant(),
        public_base_url=public_base_url(),
        sales_df=sales_df,
    )


# ---- App shell ----
join_slug = st.query_params.get("join")
if isinstance(join_slug, (list, tuple)):
    join_slug = join_slug[0] if join_slug else None

apply_saved_preferences()

if join_slug:
    page_style("public")
    render_public_join_route(str(join_slug))
else:
    page = ss.get("page", "Home")

    # Signed-in users should stay in the app workspace, not marketing pages.
    if ss.get("authed", False) and page in ("Home", "Pricing", "Analytics"):
        ss.page = "Workspace"
        st.rerun()

    if page in ("Home", "Pricing", "Account"):
        page_style("public")
    elif page in ("Analytics", "Workspace", "Customers", "Settings"):
        page_style("app")

    top_nav()
    if ss.get("authed", False):
        apply_theme_preset(ss.get("theme_preset"))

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
    elif page == "Customers":
        render_customers()
    elif page == "Settings":
        render_settings()
    else:
        ss.page = "Workspace" if ss.get("authed", False) else "Home"
        st.rerun()

    show_footer = (
        page in ("Home", "Pricing", "Account", "Analytics", "Customers")
        or (page == "Workspace" and ss.get("begun", False))
    )
    if show_footer:
        site_footer()
