import os, sys, hashlib, hmac, html
from datetime import datetime
import pandas as pd
import streamlit as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "1_Scripts"))

from ingest import validate as _validate, same_period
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
import costs as costs_lib
import expenses as expenses_lib
import reporting as reporting_lib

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
DB_PATH = os.environ.get("SANDWICH_DB") or os.path.join(ROOT, "2_Data", "sandwich.db")


def get_store():
    """Open the local persistence adapter (SQLite in Phase 0)."""
    return SqliteStore(DB_PATH)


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


def _accept_upload(raw, name, h, period=None):
    ss.raw, ss.name, ss.size, ss.fhash = raw, name, len(raw), h
    ss.upload_period = period
    ss.begun, ss.step = False, 0
    ss.uploaded_df = None
    ss.uploaded_ex = None
    ss.expenses = []
    ss.pending_cost_save = None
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
        <div class="hero-stage">
          <div class="hero-bg" aria-hidden="true">
            <svg viewBox="0 0 1120 430" role="presentation" focusable="false" xmlns="http://www.w3.org/2000/svg">
              <g class="sandwich-layer hero-layer-topbun" style="--stack:148px;--delay:.04s">
                <g class="sandwich-float" style="--drift:-4px;--float-delay:0s">
                  <path d="M406 132 C406 82 462 54 560 54 C658 54 714 82 714 132 C714 139 709 143 701 143 L419 143 C411 143 406 139 406 132 Z" fill="#E9B26B" stroke="#C98A45" stroke-width="2"/>
                  <path d="M414 128 C448 116 500 112 560 112 C620 112 672 116 706 128" fill="none" stroke="#C98A45" stroke-width="1.4" opacity=".55"/>
                  <ellipse cx="470" cy="112" rx="7" ry="2.6" fill="#FFF3D6" transform="rotate(-20 470 112)"/>
                  <ellipse cx="512" cy="88" rx="7" ry="2.6" fill="#FFF3D6" transform="rotate(-12 512 88)"/>
                  <ellipse cx="560" cy="78" rx="7" ry="2.6" fill="#FFF3D6"/>
                  <ellipse cx="608" cy="88" rx="7" ry="2.6" fill="#FFF3D6" transform="rotate(12 608 88)"/>
                  <ellipse cx="650" cy="112" rx="7" ry="2.6" fill="#FFF3D6" transform="rotate(20 650 112)"/>
                  <ellipse cx="536" cy="106" rx="6" ry="2.3" fill="#FFF3D6" transform="rotate(-6 536 106)"/>
                  <ellipse cx="590" cy="104" rx="6" ry="2.3" fill="#FFF3D6" transform="rotate(7 590 104)"/>
                </g>
              </g>
              <g class="sandwich-layer hero-layer-lettuce" style="--stack:110px;--delay:.1s">
                <g class="sandwich-float" style="--drift:3px;--float-delay:.3s">
                  <path d="M396 186 C410 168 430 168 446 182 C462 170 482 170 498 184 C514 170 534 170 550 184 C566 170 586 170 602 184 C618 170 638 170 654 184 C670 170 690 170 706 184 C714 176 720 180 724 186 L718 204 C704 214 688 212 676 202 C662 214 642 214 628 202 C614 214 594 214 580 202 C566 214 546 214 532 202 C518 214 498 214 484 202 C470 214 450 214 436 202 C424 212 408 212 400 202 Z" fill="#8FBF7F" stroke="#6A9C5C" stroke-width="2"/>
                  <path d="M436 188 C452 196 468 196 484 188 M516 190 C532 198 548 198 564 190 M596 190 C612 198 628 198 644 190" fill="none" stroke="#6A9C5C" stroke-width="1.4" opacity=".55"/>
                </g>
              </g>
              <g class="sandwich-layer hero-layer-tomato" style="--stack:78px;--delay:.16s">
                <g class="sandwich-float" style="--drift:-3px;--float-delay:.6s">
                  <rect x="422" y="216" width="276" height="32" rx="16" fill="#E27D60" stroke="#C45F46" stroke-width="2"/>
                  <rect x="434" y="223" width="252" height="18" rx="9" fill="#EE9A80" opacity=".65"/>
                  <ellipse cx="470" cy="232" rx="7" ry="3.4" fill="#F8D3A6"/>
                  <ellipse cx="520" cy="232" rx="7" ry="3.4" fill="#F8D3A6"/>
                  <ellipse cx="570" cy="232" rx="7" ry="3.4" fill="#F8D3A6"/>
                  <ellipse cx="620" cy="232" rx="7" ry="3.4" fill="#F8D3A6"/>
                  <ellipse cx="662" cy="232" rx="6" ry="3" fill="#F8D3A6"/>
                </g>
              </g>
              <g class="sandwich-layer hero-layer-cheese" style="--stack:50px;--delay:.22s">
                <g class="sandwich-float" style="--drift:3px;--float-delay:.9s">
                  <path d="M408 262 Q408 258 412 258 L708 258 Q712 258 712 262 L712 280 L688 280 C684 296 670 300 666 288 C664 280 658 280 652 280 L588 280 C584 300 566 305 562 288 C560 280 554 280 548 280 L486 280 C482 298 466 302 462 288 C460 280 454 280 448 280 L408 280 Z" fill="#F2C14E" stroke="#D3A12F" stroke-width="2"/>
                  <circle cx="510" cy="268" r="4.2" fill="#E3AE35"/>
                  <circle cx="616" cy="268" r="5" fill="#E3AE35"/>
                  <circle cx="668" cy="270" r="2.8" fill="#E3AE35"/>
                </g>
              </g>
              <g class="sandwich-layer hero-layer-patty" style="--stack:20px;--delay:.28s">
                <g class="sandwich-float" style="--drift:-3px;--float-delay:1.2s">
                  <rect x="418" y="310" width="284" height="34" rx="17" fill="#8D6040" stroke="#6F472B" stroke-width="2"/>
                  <path d="M446 320 H674 M446 328 H674 M446 336 H674" stroke="#6F472B" stroke-width="3" stroke-linecap="round" stroke-dasharray="22 16" opacity=".5"/>
                  <circle cx="452" cy="314" r="1.6" fill="#B98862"/>
                  <circle cx="520" cy="312" r="1.4" fill="#B98862"/>
                  <circle cx="640" cy="313" r="1.6" fill="#B98862"/>
                </g>
              </g>
              <g class="sandwich-layer hero-layer-bottombun" style="--stack:0px;--delay:.34s">
                <g class="sandwich-float" style="--drift:2px;--float-delay:1.5s">
                  <path d="M414 364 L706 364 L706 386 C706 398 697 406 685 408 L435 408 C423 406 414 398 414 386 Z" fill="#E5A85E" stroke="#C48643" stroke-width="2"/>
                  <path d="M426 376 H694" stroke="#C48643" stroke-width="1.4" opacity=".5"/>
                </g>
              </g>
              <g class="hero-label hero-label-left" style="--label-delay:.82s;--label-from:8px">
                <line x1="162" y1="98" x2="394" y2="98"/>
                <circle cx="404" cy="98" r="3.2"/>
                <text x="148" y="102" text-anchor="end">TOP BUN</text>
              </g>
              <g class="hero-label hero-label-right" style="--label-delay:.9s;--label-from:-8px">
                <line x1="716" y1="186" x2="956" y2="186"/>
                <circle cx="716" cy="186" r="3.2"/>
                <text x="970" y="190" text-anchor="start">LETTUCE</text>
              </g>
              <g class="hero-label hero-label-left" style="--label-delay:.98s;--label-from:8px">
                <line x1="162" y1="232" x2="404" y2="232"/>
                <circle cx="404" cy="232" r="3.2"/>
                <text x="148" y="236" text-anchor="end">TOMATO</text>
              </g>
              <g class="hero-label hero-label-right" style="--label-delay:1.06s;--label-from:-8px">
                <line x1="716" y1="278" x2="956" y2="278"/>
                <circle cx="716" cy="278" r="3.2"/>
                <text x="970" y="282" text-anchor="start">CHEESE</text>
              </g>
              <g class="hero-label hero-label-left" style="--label-delay:1.14s;--label-from:8px">
                <line x1="162" y1="327" x2="398" y2="327"/>
                <circle cx="404" cy="327" r="3.2"/>
                <text x="148" y="331" text-anchor="end">PATTY</text>
              </g>
              <g class="hero-label hero-label-right" style="--label-delay:1.22s;--label-from:-8px">
                <line x1="716" y1="384" x2="956" y2="384"/>
                <circle cx="716" cy="384" r="3.2"/>
                <text x="970" y="388" text-anchor="start">BOTTOM BUN</text>
              </g>
            </svg>
          </div>
          <div class="home-hero">
            <div class="hero-pill"><span class="dot"></span>Business Intelligence, Unpacked</div>
            <h1 class="hero-title">See what's actually <span class="accent">inside</span> your numbers.</h1>
            <p class="hero-sub">Upload your restaurant POS sales, add unit costs, and see exactly where
            revenue, margin, and operating cost are hiding. Six clear dashboards, built for independent kitchens.</p>
          </div>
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
            fig = peak_figure(monthly, height=235)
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
                '<p class="cta-band-sub">Create an account, upload a CSV, and keep the dashboard that follows.</p>',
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


def _bar_card(title, series, horizontal=False, height=240, empty_message="No data for the current filters."):
    if series is None or len(series) == 0 or series.dropna().empty or float(series.abs().sum()) == 0:
        chart_empty(title, empty_message)
        return
    chart_card(title, peak_figure(series, horizontal=horizontal), height=height)


def _hist_card(title, distribution):
    if distribution is None or distribution.empty or distribution["receipts"].sum() == 0:
        chart_empty(title, "No receipts for the current filters.")
        return
    series = distribution.set_index("label")["receipts"]
    fig = peak_figure(series, height=250)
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
    tabs = st.tabs(["Overview", "Sales", "Menu", "Customers", "Operations", "Profitability"])
    with tabs[0]:
        _render_overview_page(fdf, ex, ctx, m, data=snapshots["Overview"],
                              snapshots=snapshots, demo=demo)
    with tabs[1]:
        _render_sales_page(fdf, ex, ctx, m, data=snapshots["Sales"])
    with tabs[2]:
        _render_menu_page(fdf, ex, ctx, m, data=snapshots["Menu"], demo=demo)
    with tabs[3]:
        _render_customers_page(fdf, ex, ctx, m, data=snapshots["Customers"])
    with tabs[4]:
        _render_operations_page(fdf, ex, ctx, m, data=snapshots["Operations"])
    with tabs[5]:
        _render_profitability_page(fdf, ex, ctx, m, data=snapshots["Profitability"])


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
                store.record_upload(
                    ss.name or "upload.csv",
                    ss.fhash or "",
                    report.summary.get("first"),
                    report.summary.get("last"),
                )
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

        if st.button("Continue to costs", type="primary", disabled=not report.ok_to_continue):
            ss.step = 2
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
                st.rerun()

        if ss.expenses:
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
            month_groups = {}
            for idx, item in enumerate(ss.expenses):
                ts = _expense_ts(item)
                mk = ts.strftime("%Y-%m") if ts is not None else "undated"
                month_groups.setdefault(mk, []).append((idx, item))
            month_keys = sorted([k for k in month_groups if k != "undated"], reverse=True)
            if "undated" in month_groups:
                month_keys.append("undated")
            with st.container(key="expense_table"):
                st.markdown(
                    '<div class="expense-summary">'
                    f'<div><span>Total expenses</span><b>\u20a6{total_expenses:,.0f}</b></div>'
                    f'<div><span>Entries</span><b>{len(ss.expenses):,}</b></div>'
                    f'<div><span>Months covered</span><b>{len([k for k in month_keys if k != "undated"]):,}</b></div>'
                    '</div>'
                    '<div class="expense-group-label">Expenses by month \u2014 expand a month to view or remove entries</div>',
                    unsafe_allow_html=True,
                )
                for mk in month_keys:
                    entries = month_groups[mk]
                    month_total = sum(_expense_value(it) for _, it in entries)
                    month_label = (pd.Timestamp(mk + "-01").strftime("%B %Y")
                                   if mk != "undated" else "Undated")
                    safe_key = mk.replace("-", "_")
                    with st.container(key=f"expense_month_{safe_key}"):
                        month_summary = (
                            f"{month_label}  \u00b7  {len(entries)} "
                            f"{'entry' if len(entries) == 1 else 'entries'}  \u00b7  "
                            f"\u20a6{month_total:,.0f}"
                        )
                        with st.expander(month_summary):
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
                                            st.rerun()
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
            st.rerun()


def render_workspace():
    if not ss.get("authed", False):
        st.markdown(
            """
            <div class="page-head">
              <span class="eyebrow-text">My data</span>
              <h1>Sign in to use your own data</h1>
              <p>Your upload and analytics workspace is protected by a login.</p>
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
            f'<p class="dash-sub">{ss.user} &middot; {ss.plan or "Demo"} plan</p></div>',
            unsafe_allow_html=True,
        )
    with head2:
        hc1, hc2 = st.columns(2, gap="small")
        with hc1:
            if st.button("Edit costs & expenses", key="edit_costs_btn", width="stretch"):
                ss.begun = False
                ss.step = 2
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
                clear_filters()
                st.rerun()
    if ss.uploaded_df is None:
        df_demo, ex_demo = demo_dataset()
        render_dashboard(df_demo, ex_demo, demo=True)
        return
    render_dashboard(ss.uploaded_df, ss.uploaded_ex, demo=False)


# ---- App shell ----
page = ss.get("page", "Home")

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
