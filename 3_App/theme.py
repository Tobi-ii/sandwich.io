"""Design tokens and CSS for the Sandwich restaurant BI interface."""

COLORS = {
    "page_bg": "#F6F7F9",
    "surface": "#FFFFFF",
    "ink": "#1E222B",
    "muted": "#5A6270",
    "border": "#E5E7EB",
    "border_soft": "#F1F3F5",
    "accent": "#E87500",
    "accent_hover": "#CF6800",
    "accent_light": "#FFF3E6",
    "accent_border": "#F7D7B5",
    "accent_soft": "#F7C99E",
    "success": "#059669",
    "error": "#DC2626",
    "warning": "#9A6700",
    "record": "#9A6700",
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

:root {
  --ink:#1E222B; --muted:#5A6270; --line:#E5E7EB; --line-soft:#F1F3F5;
  --page:#F6F7F9; --surface:#FFFFFF;
  --accent:#E87500; --accent-hover:#CF6800; --accent-light:#FFF3E6;
  --accent-border:#F7D7B5; --accent-soft:#F7C99E;
  --pass:#059669; --review:#9A6700; --fix:#DC2626; --note:#4B5563;
  --display:'Plus Jakarta Sans','Inter',system-ui,sans-serif;
  --body:'Inter',system-ui,-apple-system,'Segoe UI',sans-serif;
  --shadow-sm:0 1px 2px rgba(30,34,43,.05);
  --shadow-md:0 8px 24px rgba(30,34,43,.07);
  --shadow-xl:0 24px 60px rgba(30,34,43,.12);
}

html, body, .stApp { font-family:var(--body); }
.stApp { background-color:var(--page); color:var(--ink); }
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp .font-display {
  font-family:var(--display); letter-spacing:-.02em;
}
a { color:var(--accent); }
/* Streamlit injects invisible anchors next to headings; remove them from the hit target. */
a[aria-label="Link to heading"] { display:none !important; pointer-events:none !important; }

/* Keep the Streamlit chrome out of the way; we render our own header/footer.
   Dashboard filters live in an in-page expander, so no sidebar toggle is needed. */
header[data-testid="stHeader"] { display:none !important; }
[data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer { display:none !important; }
/* Style-only markdown blocks are zero-height but still consume a flex gap. */
[data-testid="stElementContainer"]:has(style) { display:none !important; }

.block-container, [data-testid="stMainBlockContainer"] {
  max-width:1180px;
  padding:0.75rem 1.75rem 2.75rem;
}

/* ---------- Site header ---------- */
[data-testid="stLayoutWrapper"]:has(.st-key-site_header) {
  position:sticky; top:0.75rem; z-index:999;
}
.st-key-site_header {
  position:relative; z-index:999;
  background:rgba(255,255,255,.92);
  -webkit-backdrop-filter:blur(12px); backdrop-filter:blur(12px);
  border-bottom:1px solid var(--line-soft);
  box-sizing:border-box;
  margin:-0.75rem 0 1.75rem;
  padding:0.55rem 0;
}
.st-key-site_header [data-testid="stHorizontalBlock"] { gap:0.25rem; align-items:center; }
.st-key-site_header .stButton { margin:0; }
.st-key-site_header button {
  background:transparent !important; border:none !important; box-shadow:none !important;
  color:var(--muted) !important; font-family:var(--body) !important; font-weight:500 !important;
  font-size:0.88rem !important; padding:0.5rem 0.7rem !important; min-height:2.35rem !important;
  border-radius:10px !important; width:100%; justify-content:center;
}
.st-key-site_header button:hover { color:var(--ink) !important; background:var(--page) !important; }
.st-key-site_header [class*="st-key-navactive_"] button {
  color:var(--ink) !important; font-weight:700 !important; background:transparent !important;
}
.st-key-site_header button p { font-size:inherit !important; font-weight:inherit !important; color:inherit !important; }
.st-key-site_header .st-key-nav_signin button { color:var(--ink) !important; font-weight:600 !important; }
.st-key-site_header .st-key-nav_signout button { color:var(--muted) !important; font-weight:500 !important; }
.st-key-site_header .st-key-nav_launch button {
  background:var(--ink) !important; color:#fff !important; font-weight:600 !important;
  border-radius:11px !important; padding:0.55rem 1rem !important;
  box-shadow:0 1px 2px rgba(30,34,43,.18) !important;
}
.st-key-site_header .st-key-nav_launch button:hover { background:#0F1218 !important; color:#fff !important; }
.st-key-site_header .st-key-nav_launch button p { color:#fff !important; }

.brand-lockup { display:flex; align-items:center; gap:0.62rem; height:2.15rem; }
.brand-icon {
  width:2.15rem; height:2.15rem; border-radius:11px; background:var(--accent);
  display:flex; align-items:center; justify-content:center; color:#fff; flex-shrink:0;
  box-shadow:0 3px 8px rgba(232,117,0,.28);
}
.brand-icon svg { width:1.22rem; height:1.22rem; display:block; }
.brand-word {
  font-family:var(--display); font-weight:800; font-size:1.42rem;
  letter-spacing:-.045em; color:var(--ink); line-height:1;
}

/* ---------- Public hero (Home) ---------- */
.home-hero { text-align:center; max-width:800px; margin:1.2rem auto 0; padding:2.6rem 0 0.4rem; }
.hero-pill {
  display:inline-flex; align-items:center; gap:0.48rem;
  background:var(--accent-light); border:1px solid var(--accent-border);
  color:var(--accent); font-size:0.69rem; font-weight:700; letter-spacing:.09em;
  text-transform:uppercase; padding:0.42rem 0.9rem; border-radius:999px; margin-bottom:1.55rem;
}
.hero-pill .dot { width:6px; height:6px; border-radius:50%; background:var(--accent); display:inline-block; }
.hero-title {
  font-family:var(--display); font-weight:800; font-size:clamp(2.55rem,5.5vw,4rem);
  line-height:1.07; letter-spacing:-.045em; color:var(--ink); margin:0 0 1.15rem;
}
.hero-title .accent { color:var(--accent); }
.hero-sub {
  font-size:1.1rem; line-height:1.68; color:var(--muted);
  max-width:650px; margin:0 auto 2rem;
}

/* ---------- Sandwich loader ---------- */
.loader-intro {
  position:fixed; inset:0; z-index:9999; display:grid; place-items:center;
  background:rgba(246,247,249,.92); backdrop-filter:blur(8px);
  pointer-events:none;
  animation:loader-intro-out .45s ease 4.8s forwards;
}
.sandwich-loader {
  --ldr-cycle:5s;
  width:100%; max-width:360px; margin:0.35rem auto 0.9rem;
  background:#fff; border:1px solid var(--line); border-radius:18px;
  padding:0.6rem 0.8rem 0.8rem; box-shadow:var(--shadow-sm);
  display:flex; flex-direction:column; align-items:center; gap:0.15rem;
}
.loader-intro .sandwich-loader {
  max-width:380px; padding:0.8rem 1rem 0.95rem;
  box-shadow:0 28px 70px rgba(30,34,43,.16), 0 2px 8px rgba(30,34,43,.06);
}
.loader-art { width:100%; max-width:340px; }
.loader-intro .loader-art { max-width:360px; }
.loader-art svg { display:block; width:100%; height:auto; overflow:visible; }
.loader-caption {
  display:flex; align-items:center; gap:0.45rem;
  color:var(--muted); font-size:0.8rem; font-weight:500;
}
.loader-pulse {
  width:6px; height:6px; border-radius:50%; background:var(--accent);
  animation:loader-pulse 1.1s ease-in-out infinite;
}
/* 5s loop: side explode (0-44%) -> top burger fans to a row (44-100%). */
.ldr-side { opacity:1; animation:ldr-side-vis var(--ldr-cycle,5s) linear infinite; }
.ldr-top { opacity:0; transform:translateY(9px); animation:ldr-top-vis var(--ldr-cycle,5s) linear infinite; }
.ldr-side-layer {
  animation:ldr-side-layer var(--ldr-cycle,5s) cubic-bezier(.4,0,.2,1) var(--ldr-delay,0s) infinite;
}
.ldr-top-layer {
  transform-box:fill-box; transform-origin:center;
  animation:ldr-top-fan var(--ldr-cycle,5s) cubic-bezier(.4,0,.2,1) var(--ldr-delay,0s) infinite;
}
.ldr-row-labels text {
  font-family:var(--body); font-size:10px; font-weight:700; letter-spacing:.04em;
  fill:#5A6270;
  animation:ldr-label-vis var(--ldr-cycle,5s) ease var(--ldr-delay,0s) infinite;
}
@keyframes ldr-side-vis {
  0%,42% { opacity:1; }
  46%,94% { opacity:0; }
  100% { opacity:1; }
}
@keyframes ldr-top-vis {
  0%,42% { opacity:0; }
  46%,94% { opacity:1; }
  100% { opacity:0; }
}
@keyframes ldr-side-layer {
  0%,5% { transform:translateY(0); }
  18%,32% { transform:translateY(var(--split,0px)); }
  44%,100% { transform:translateY(0); }
}
@keyframes ldr-top-fan {
  0%,54% { transform:translate(0,0) scale(1); }
  72%,86% { transform:translate(var(--tx,0px),0) scale(var(--sc,1)); }
  96%,100% { transform:translate(0,0) scale(1); }
}
@keyframes ldr-label-vis {
  0%,68% { opacity:0; transform:translateY(6px); }
  76%,86% { opacity:1; transform:translateY(0); }
  94%,100% { opacity:0; transform:translateY(6px); }
}
/* CRM assemble mode: the row of ingredients gathers into the burger and
   settles, then opens back out for the next loop. */
.ldr-mode-assemble .ldr-side { opacity:0; animation:none; }
.ldr-mode-assemble .ldr-top { opacity:1; transform:none; animation:none; }
.ldr-mode-assemble .ldr-top-layer {
  animation-name:ldr-top-assemble;
}
.ldr-mode-assemble .ldr-row-labels text {
  animation-name:ldr-label-assemble;
}
@keyframes ldr-top-assemble {
  0%,8% { transform:translate(var(--tx,0px),0) scale(var(--sc,1)); }
  30%,74% { transform:translate(0,0) scale(1); }
  90%,100% { transform:translate(var(--tx,0px),0) scale(var(--sc,1)); }
}
@keyframes ldr-label-assemble {
  0%,10% { opacity:1; transform:translateY(0); }
  30%,76% { opacity:0; transform:translateY(6px); }
  92%,100% { opacity:1; transform:translateY(0); }
}
@keyframes loader-pulse {
  0%,100% { opacity:.35; transform:scale(.8); }
  50% { opacity:1; transform:scale(1); }
}
@keyframes loader-intro-out {
  to { opacity:0; visibility:hidden; }
}
@media (prefers-reduced-motion: reduce) {
  .ldr-side, .ldr-top, .ldr-side-layer, .ldr-top-layer,
  .ldr-row-labels text, .loader-pulse { animation:none !important; }
  .ldr-top { opacity:0 !important; }
  .ldr-side { opacity:1 !important; }
  .ldr-side-layer { transform:translateY(0) !important; }
  .ldr-mode-assemble .ldr-top { opacity:1 !important; }
  .ldr-mode-assemble .ldr-side { opacity:0 !important; }
  .ldr-mode-assemble .ldr-top-layer { transform:translate(0,0) scale(1) !important; }
  .ldr-mode-assemble .ldr-row-labels text { opacity:0 !important; }
  .loader-intro { animation:loader-intro-out .3s ease 1.6s forwards !important; }
}
@media (max-width: 560px) {
  .sandwich-loader { max-width:100%; }
  .loader-intro .sandwich-loader { max-width:calc(100vw - 2rem); }
  .ldr-row-labels text { font-size:8px; letter-spacing:.02em; }
}

.st-key-home_cta_primary button {
  background:var(--accent) !important; color:#fff !important; border:none !important;
  border-radius:12px !important; padding:0.85rem 1.3rem !important; min-height:3.15rem;
  font-weight:600 !important; font-size:0.97rem !important;
  box-shadow:0 8px 20px rgba(232,117,0,.24) !important;
}
.st-key-home_cta_primary button:hover { background:var(--accent-hover) !important; }
.st-key-home_cta_primary button p { color:#fff !important; }
.st-key-home_cta_secondary button {
  background:#fff !important; color:var(--ink) !important; border:1px solid var(--line) !important;
  border-radius:12px !important; padding:0.85rem 1.3rem !important; min-height:3.15rem;
  font-weight:600 !important; font-size:0.97rem !important; box-shadow:var(--shadow-sm) !important;
}
.st-key-home_cta_secondary button:hover { border-color:#C6CDD7 !important; background:#fff !important; }

/* ---------- Home preview / browser chrome ---------- */
.st-key-home_preview {
  background:#fff !important; border:1px solid var(--line) !important; border-radius:20px !important;
  padding:0 !important; overflow:hidden;
  box-shadow:0 28px 70px rgba(30,34,43,.12), 0 2px 8px rgba(30,34,43,.05) !important;
  margin:2.9rem 0 0.5rem !important;
}
.browser-bar {
  display:flex; align-items:center; gap:0.75rem;
  background:#FBFBFC; border-bottom:1px solid var(--line-soft);
  padding:0.62rem 1rem;
}
.browser-dots { display:flex; gap:0.32rem; }
.browser-dots span { width:8px; height:8px; border-radius:50%; background:#DDE1E7; display:block; }
.browser-url {
  flex:1; max-width:300px; margin:0 auto; text-align:center;
  background:#fff; border:1px solid var(--line-soft); border-radius:7px;
  color:var(--muted); font-size:0.68rem; font-weight:500; padding:0.28rem 0.7rem;
}
.preview-body { padding:1.4rem 1.5rem 1.1rem; }
.preview-head-wrap { padding:1.4rem 1.5rem 0; }
.st-key-preview_body { padding:0 1.5rem 1.1rem !important; }
.preview-head { display:flex; align-items:flex-start; justify-content:space-between; gap:1rem; margin-bottom:1rem; }
.preview-eyebrow { color:var(--muted); font-size:0.67rem; font-weight:700; letter-spacing:.09em; text-transform:uppercase; margin:0; }
.preview-title { font-family:var(--display); font-weight:800; font-size:1.35rem; letter-spacing:-.035em; color:var(--ink); margin:0.18rem 0 0; }
.preview-pill { background:var(--accent-light); border:1px solid var(--accent-border); color:var(--accent); border-radius:8px; padding:0.3rem 0.62rem; font-size:0.68rem; font-weight:700; white-space:nowrap; }
.mini-kpi {
  background:var(--page); border:1px solid var(--line-soft); border-radius:12px;
  padding:0.72rem 0.85rem; height:100%;
}
.mini-kpi .label { color:var(--muted); font-size:0.62rem; font-weight:700; letter-spacing:.07em; text-transform:uppercase; line-height:1.25; }
.mini-kpi .value { font-family:var(--display); font-weight:800; font-size:1.2rem; letter-spacing:-.03em; color:var(--ink); margin-top:0.25rem; line-height:1.1; font-variant-numeric:tabular-nums; }
.mini-kpi .value.accent { color:var(--accent); }
.preview-chart-label { color:var(--muted); font-size:0.7rem; font-weight:600; letter-spacing:.05em; text-transform:uppercase; margin:1rem 0 0; }

/* ---------- Feature band ---------- */
.st-key-feature_band {
  background:#fff !important; border:1px solid var(--line) !important; border-radius:22px !important;
  padding:2.5rem 2rem 2.2rem !important; margin-top:2.5rem !important;
  box-shadow:var(--shadow-sm) !important;
}
.section-head { text-align:center; max-width:640px; margin:0 auto 1.9rem; }
.section-head .eyebrow-text { display:block; margin-bottom:0.55rem; }
.section-head h2 {
  font-family:var(--display); font-weight:800; font-size:clamp(1.7rem,3.2vw,2.35rem);
  letter-spacing:-.04em; color:var(--ink); margin:0 0 0.6rem; line-height:1.14;
}
.section-head p { color:var(--muted); font-size:0.98rem; line-height:1.6; margin:0; }
.st-key-feature_1, .st-key-feature_2, .st-key-feature_3 {
  background:var(--page) !important; border:1px solid var(--line-soft) !important;
  border-radius:16px !important; padding:1.4rem 1.35rem !important; height:100%;
  transition:transform .18s ease, border-color .18s ease, box-shadow .18s ease;
}
.st-key-feature_1:hover, .st-key-feature_2:hover, .st-key-feature_3:hover {
  border-color:var(--accent-border) !important; box-shadow:var(--shadow-md) !important;
  transform:translateY(-2px);
}
.feature-num {
  display:inline-flex; align-items:center; justify-content:center;
  width:2rem; height:2rem; border-radius:9px; background:var(--accent-light);
  color:var(--accent); font-family:var(--display); font-size:0.76rem; font-weight:800;
  margin-bottom:1rem;
}
.feature-card h3 { font-family:var(--display); font-size:1.02rem; font-weight:700; letter-spacing:-.02em; color:var(--ink); margin:0 0 0.5rem; line-height:1.3; }
.feature-card p { color:var(--muted); font-size:0.88rem; line-height:1.62; margin:0; }

/* ---------- Dark CTA band ---------- */
.st-key-cta_band {
  background:var(--ink) !important; border:1px solid var(--ink) !important; border-radius:22px !important;
  padding:2.2rem 2.3rem !important; margin-top:2.4rem !important;
  box-shadow:0 22px 50px rgba(30,34,43,.18) !important;
}
.cta-band-title { font-family:var(--display); font-weight:800; font-size:clamp(1.5rem,2.8vw,2rem); letter-spacing:-.04em; color:#fff; margin:0 0 0.35rem; line-height:1.15; }
.cta-band-sub { color:#B9C0CA; font-size:0.93rem; line-height:1.55; margin:0; }
.st-key-cta_band .stButton { margin:0; }
.st-key-cta_band button {
  width:100%; background:var(--accent) !important; color:#fff !important; border:none !important;
  border-radius:11px !important; padding:0.75rem 1.1rem !important; min-height:2.9rem;
  font-weight:600 !important; font-size:0.9rem !important;
  box-shadow:0 2px 4px rgba(0,0,0,.18) !important;
}
.st-key-cta_band button:hover { background:var(--accent-hover) !important; }
.st-key-cta_band button p { color:#fff !important; }

/* ---------- Shared page headings ---------- */
.eyebrow-text { color:var(--accent); font-size:0.71rem; font-weight:700; letter-spacing:.1em; text-transform:uppercase; }
.page-head { text-align:center; max-width:760px; margin:2.2rem auto 2rem; }
.page-head h1 {
  font-family:var(--display); font-weight:800; font-size:clamp(2.05rem,4.7vw,3.05rem);
  letter-spacing:-.045em; line-height:1.1; color:var(--ink); margin:0.5rem 0 0.75rem;
}
.page-head p { color:var(--muted); font-size:1rem; line-height:1.65; margin:0; }
.dash-head { display:flex; flex-direction:column; gap:0.22rem; margin:0.35rem 0 0.2rem; }
.dash-eyebrow { color:var(--accent); font-size:0.69rem; font-weight:700; letter-spacing:.1em; text-transform:uppercase; }
.dash-title { font-family:var(--display); font-weight:800; font-size:clamp(1.9rem,3.4vw,2.45rem); letter-spacing:-.045em; color:var(--ink); margin:0; line-height:1.12; }
.dash-sub { color:var(--muted); font-size:0.9rem; margin:0.15rem 0 0; line-height:1.5; }
.dash-actions .stButton { margin:0; }

.st-key-demo_use_own button, .st-key-ws_signin button {
  background:var(--accent) !important; color:#fff !important; border:none !important;
  border-radius:11px !important; padding:0.62rem 0.95rem !important; font-weight:600 !important;
  font-size:0.85rem !important; box-shadow:0 1px 2px rgba(232,117,0,.2) !important;
}
.st-key-demo_use_own button:hover, .st-key-ws_signin button:hover { background:var(--accent-hover) !important; }
.st-key-demo_use_own button p, .st-key-ws_signin button p { color:#fff !important; }
.st-key-demo_pricing button, .st-key-new_upload button {
  background:#fff !important; color:var(--ink) !important; border:1px solid var(--line) !important;
  border-radius:11px !important; padding:0.62rem 0.95rem !important; font-weight:600 !important;
  font-size:0.85rem !important; box-shadow:var(--shadow-sm) !important;
}
.st-key-demo_pricing button:hover, .st-key-new_upload button:hover {
  border-color:var(--accent) !important; color:var(--accent) !important;
}

.demo-banner {
  display:flex; align-items:center; gap:0.6rem;
  background:var(--accent-light); border:1px solid var(--accent-border);
  border-radius:12px; padding:0.7rem 1rem; margin:1.1rem 0 1.2rem;
  color:#8A4A0B; font-size:0.83rem; line-height:1.45;
}
.demo-banner b { color:#7A3E06; }
.demo-banner span { color:#9A6A35; }

/* ---------- Pricing ---------- */
.billing-wrap { display:flex; flex-direction:column; align-items:center; gap:0.55rem; margin:0 auto 2.1rem; }
.st-key-billing_toggle { max-width:340px; width:100%; margin:0 auto !important; }
.st-key-billing_toggle [data-testid="stHorizontalBlock"] {
  gap:4px !important; background:#fff !important; border:1px solid var(--line) !important;
  border-radius:14px !important; padding:5px !important; box-shadow:var(--shadow-sm) !important;
}
.st-key-billing_toggle [data-testid="stColumn"] { padding:0 !important; }
.st-key-billing_toggle .stButton { margin:0 !important; }
.st-key-billing_toggle button {
  width:100% !important; min-height:2.7rem !important; border-radius:10px !important;
  border:none !important; background:transparent !important; box-shadow:none !important;
  color:var(--muted) !important; font-weight:600 !important; font-size:0.95rem !important;
  padding:0.6rem 1.1rem !important; display:flex !important;
  align-items:center !important; justify-content:center !important;
}
.st-key-billing_toggle button p { font-size:0.95rem !important; font-weight:600 !important; line-height:1 !important; }
.st-key-billing_toggle button:hover { background:var(--page) !important; color:var(--ink) !important; }
.st-key-billing_toggle button:hover p { color:var(--ink) !important; }
.st-key-bill_monthly_on button, .st-key-bill_annual_on button,
.st-key-bill_monthly_on button:hover, .st-key-bill_annual_on button:hover {
  background:var(--ink) !important; color:#fff !important;
}
.st-key-bill_monthly_on button p, .st-key-bill_annual_on button p,
.st-key-bill_monthly_on button:hover p, .st-key-bill_annual_on button:hover p { color:#fff !important; }
.billing-note { color:var(--muted); font-size:0.76rem; margin:0; }
.billing-note b { color:var(--accent); }

.st-key-plan_Starter, .st-key-plan_Growth, .st-key-plan_Pro {
  border-radius:20px !important; padding:2rem 1.8rem 1.65rem !important; min-height:455px;
}
.st-key-plan_Starter, .st-key-plan_Pro {
  background:#fff !important; border:1px solid var(--line) !important; box-shadow:var(--shadow-sm) !important;
}
.st-key-plan_Growth {
  background:var(--ink) !important; border:1px solid var(--ink) !important;
  box-shadow:0 24px 55px rgba(30,34,43,.22) !important;
  position:relative; overflow:hidden;
}
.st-key-plan_Growth::before {
  content:""; position:absolute; top:-80px; right:-70px; width:200px; height:200px;
  border-radius:50%; background:rgba(232,117,0,.14); pointer-events:none;
}
.plan-top { display:flex; align-items:center; justify-content:space-between; gap:0.6rem; }
.plan-name { font-family:var(--display); font-weight:700; font-size:1.28rem; letter-spacing:-.03em; color:var(--ink); margin:0; }
.st-key-plan_Growth .plan-name { color:#fff; }
.plan-badge {
  background:var(--accent); color:#fff; border-radius:999px; padding:0.22rem 0.62rem;
  font-size:0.62rem; font-weight:700; letter-spacing:.07em; text-transform:uppercase; white-space:nowrap;
}
.plan-price-row { display:flex; align-items:baseline; gap:0.35rem; margin:0.75rem 0 0; flex-wrap:wrap; }
.plan-amount { font-family:var(--display); font-weight:800; font-size:2.2rem; letter-spacing:-.045em; color:var(--ink); line-height:1; }
.st-key-plan_Growth .plan-amount { color:#fff; }
.plan-per { color:var(--muted); font-size:0.83rem; }
.st-key-plan_Growth .plan-per { color:#9CA3AF; }
.plan-was { color:#9CA3AF; font-size:0.78rem; text-decoration:line-through; margin-left:0.1rem; }
.plan-desc { color:var(--muted); font-size:0.9rem; line-height:1.55; margin:0.85rem 0 1.2rem; min-height:2.6rem; }
.st-key-plan_Growth .plan-desc { color:#B8BFC9; }
.plan-feats { list-style:none; padding:0; margin:0; display:flex; flex-direction:column; gap:0.55rem; }
.plan-feats li { display:flex; gap:0.55rem; color:var(--muted); font-size:0.87rem; line-height:1.45; }
.st-key-plan_Growth .plan-feats li { color:#D5D9DF; }
.plan-feats .tick { color:var(--accent); font-weight:800; flex-shrink:0; }
.st-key-plan_Starter .stButton, .st-key-plan_Growth .stButton, .st-key-plan_Pro .stButton { margin-top:1.55rem; }
.st-key-choose_Starter, .st-key-choose_Growth, .st-key-choose_Pro { margin-top:auto !important; }
.st-key-plan_Starter button, .st-key-plan_Pro button {
  width:100%; background:#fff !important; color:var(--ink) !important;
  border:1px solid var(--line) !important; border-radius:11px !important;
  padding:0.75rem 1rem !important; font-weight:600 !important; font-size:0.86rem !important;
  box-shadow:none !important;
}
.st-key-plan_Starter button:hover, .st-key-plan_Pro button:hover {
  border-color:var(--accent) !important; color:var(--accent) !important;
}
.st-key-plan_Growth button {
  width:100%; background:var(--accent) !important; color:#fff !important; border:none !important;
  border-radius:11px !important; padding:0.75rem 1rem !important; font-weight:600 !important;
  font-size:0.86rem !important; box-shadow:0 2px 4px rgba(0,0,0,.18) !important;
}
.st-key-plan_Growth button:hover { background:var(--accent-hover) !important; }
.st-key-plan_Growth button p { color:#fff !important; }
.pricing-foot { text-align:center; color:var(--muted); font-size:0.78rem; margin-top:1.5rem; line-height:1.6; }

/* ---------- Auth / checkout card ---------- */
.st-key-auth_card, .st-key-checkout_card {
  background:#fff !important; border:1px solid var(--line) !important; border-radius:22px !important;
  padding:1.9rem 2rem 1.55rem !important; max-width:445px; width:100%;
  margin:1.2rem auto 0 !important;
  box-shadow:var(--shadow-xl) !important;
}
.st-key-checkout_card { max-width:500px; }
.st-key-auth_card .brand-lockup, .st-key-checkout_card .brand-lockup {
  justify-content:center; margin:0 auto 1rem;
}
.auth-brand { display:flex; align-items:center; gap:0.55rem; margin-bottom:1.15rem; }
.auth-title { font-family:var(--display); font-weight:800; font-size:1.5rem; letter-spacing:-.035em; color:var(--ink); margin:0 0 0.32rem; }
.auth-sub { color:var(--muted); font-size:0.85rem; line-height:1.5; margin:0 0 1.15rem; }
.st-key-auth_card [data-testid="stElementContainer"]:has([data-testid="stFormSubmitButton"]),
.st-key-checkout_card [data-testid="stElementContainer"]:has([data-testid="stFormSubmitButton"]),
.st-key-auth_card [data-testid="stFormSubmitButton"],
.st-key-checkout_card [data-testid="stFormSubmitButton"] { width:100% !important; }
.st-key-auth_card [data-testid="stFormSubmitButton"] button,
.st-key-checkout_card [data-testid="stFormSubmitButton"] button {
  width:100% !important; background:var(--accent) !important; color:#fff !important; border:none !important;
  border-radius:11px !important; padding:0.75rem 1rem !important; font-weight:600 !important;
  font-size:0.9rem !important; box-shadow:0 1px 2px rgba(232,117,0,.2) !important;
  justify-content:center !important;
}
.st-key-auth_card [data-testid="stFormSubmitButton"] button:hover,
.st-key-checkout_card [data-testid="stFormSubmitButton"] button:hover { background:var(--accent-hover) !important; }
.st-key-auth_card [data-testid="stFormSubmitButton"] button p,
.st-key-checkout_card [data-testid="stFormSubmitButton"] button p { color:#fff !important; }
.st-key-auth_card label p, .st-key-checkout_card label p {
  font-size:0.65rem !important; font-weight:700 !important; text-transform:uppercase !important;
  letter-spacing:.07em !important; color:var(--muted) !important;
}
.st-key-auth_card input, .st-key-checkout_card input {
  border-radius:11px !important; border:1px solid var(--line) !important; background:#fff !important;
  padding:0.7rem 0.85rem !important; font-size:0.9rem !important; color:var(--ink) !important;
  box-shadow:none !important;
}
.st-key-auth_card input:focus, .st-key-checkout_card input:focus {
  border-color:var(--accent) !important; box-shadow:0 0 0 3px rgba(232,117,0,.12) !important;
}
.st-key-auth_card [data-baseweb="select"] > div, .st-key-checkout_card [data-baseweb="select"] > div {
  border-radius:11px !important; border-color:var(--line) !important; min-height:44px; font-size:0.9rem;
}
.st-key-auth_card [data-testid="stCaptionContainer"], .st-key-checkout_card [data-testid="stCaptionContainer"] {
  text-align:center; color:var(--muted); font-size:0.76rem;
}
.st-key-auth_card [data-testid="stForm"], .st-key-checkout_card [data-testid="stForm"] { border:none; padding:0; }
.st-key-auth_mode { max-width:100%; margin-bottom:0.4rem !important; }
.st-key-auth_mode [data-testid="stButtonGroup"] > div {
  background:var(--page) !important; border:1px solid var(--line-soft) !important;
  border-radius:11px !important; padding:4px !important; gap:2px !important;
}
.st-key-auth_mode [data-testid="stButtonGroup"] button {
  border-radius:8px !important; border:none !important; color:var(--muted) !important;
  font-weight:600 !important; font-size:0.82rem !important; min-height:2.05rem !important;
  background:transparent !important;
}
.st-key-auth_mode [data-testid="stButtonGroup"] button[aria-checked="true"] {
  background:#fff !important; color:var(--ink) !important; box-shadow:var(--shadow-sm) !important;
}
.st-key-auth_mode [data-testid="stButtonGroup"] button[aria-checked="true"] p { color:var(--ink) !important; }
.st-key-pay_demo button {
  width:100%; background:var(--accent) !important; color:#fff !important; border:none !important;
  border-radius:11px !important; padding:0.75rem 1rem !important; font-weight:600 !important;
  font-size:0.9rem !important; box-shadow:0 1px 2px rgba(232,117,0,.2) !important;
}
.st-key-pay_demo button:hover { background:var(--accent-hover) !important; }
.st-key-pay_demo button p { color:#fff !important; }
.st-key-cancel_checkout button {
  width:100%; background:#fff !important; color:var(--ink) !important; border:1px solid var(--line) !important;
  border-radius:11px !important; padding:0.75rem 1rem !important; font-weight:600 !important;
  font-size:0.9rem !important; box-shadow:none !important;
}
.st-key-cancel_checkout button:hover { border-color:var(--ink) !important; }
.checkout-title { font-family:var(--display); font-weight:800; font-size:1.42rem; letter-spacing:-.035em; color:var(--ink); margin:0 0 0.3rem; }
.checkout-sub { color:var(--muted); font-size:0.86rem; margin:0 0 1.1rem; }
.checkout-line { display:flex; justify-content:space-between; gap:1rem; padding:0.68rem 0; border-bottom:1px solid var(--line-soft); font-size:0.88rem; color:var(--muted); }
.checkout-line b { color:var(--ink); font-weight:600; }
.checkout-total { display:flex; justify-content:space-between; gap:1rem; padding:0.9rem 0 1rem; font-size:1.02rem; color:var(--ink); font-weight:700; }
.checkout-note { color:var(--muted); font-size:0.78rem; line-height:1.55; margin:0.85rem 0 0; }
.checkout-note b { color:var(--ink); }

/* ---------- Dashboard filter panel (in-page expander) ---------- */
.st-key-dashboard [data-testid="stExpander"] {
  background:#fff !important; border:1px solid var(--line) !important;
  border-radius:14px !important; box-shadow:var(--shadow-sm) !important;
  margin:0 0 1rem !important;
}
.st-key-dashboard [data-testid="stExpander"] summary {
  padding:0.6rem 0.95rem !important;
}
.st-key-dashboard [data-testid="stExpander"] summary p {
  font-family:var(--display); font-weight:700; font-size:0.86rem; color:var(--ink);
}
.st-key-dashboard [data-testid="stExpander"] [data-testid="stExpanderDetails"] {
  padding:0.3rem 0.95rem 0.9rem !important;
}
.st-key-dashboard [data-testid="stExpander"] label p {
  font-size:0.65rem !important; font-weight:700 !important; text-transform:uppercase !important;
  letter-spacing:.06em !important; color:var(--muted) !important;
}
.st-key-dashboard [data-testid="stExpander"] [data-baseweb="select"] > div {
  border-radius:9px !important; border-color:var(--line) !important; background:#fff !important;
  min-height:38px; font-size:0.8rem;
}
.st-key-dashboard [data-testid="stExpander"] .stButton button {
  border-radius:9px !important; border:1px solid var(--line) !important; background:#fff !important;
  color:var(--ink) !important; font-weight:600 !important; font-size:0.8rem !important;
  padding:0.42rem 0.8rem !important; min-height:38px; box-shadow:none !important; width:auto !important;
}
.st-key-dashboard [data-testid="stExpander"] .stButton button:hover {
  border-color:var(--accent) !important; color:var(--accent) !important;
}

/* ---------- Dashboard cards, KPIs, tabs ---------- */
.st-key-dashboard { margin-top:0.35rem; }
.st-key-dashboard_page_menu [data-testid="stHorizontalBlock"],
.st-key-dashboard_custom_page_menu [data-testid="stHorizontalBlock"] {
  gap: 0.35rem !important;
  align-items: stretch;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 0.4rem;
  width: 100%;
  max-width: 100%;
  flex-wrap: wrap !important;
}
.st-key-dashboard_page_menu [data-testid="column"],
.st-key-dashboard_custom_page_menu [data-testid="column"] {
  padding: 0 !important;
  min-width: 0;
  display: flex;
}
.st-key-dashboard_page_menu .stButton, .st-key-dashboard_custom_page_menu .stButton { margin: 0 !important; width: 100%; }
.st-key-dashboard_page_menu .stButton > button,
.st-key-dashboard_custom_page_menu .stButton > button {
  border-radius: 9px !important;
  min-height: 2.45rem !important;
  padding: 0.45rem 0.9rem !important;
  box-shadow: none !important;
  font-size: 0.84rem !important;
  white-space: nowrap !important;
  width: 100% !important;
  margin: 0 !important;
}
.custom-pages-label {
  color: var(--muted);
  font-size: 0.72rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: .06em;
  margin: 0.35rem 0 0.25rem 0.1rem;
}

/* Keep filters reachable while the dashboard is scrolled. */
[data-testid="stLayoutWrapper"]:has(> .st-key-dashboard_filters) {
  position:sticky; top:4.25rem; z-index:950;
}
.st-key-dashboard_filters [data-testid="stExpander"] {
  background:#fff !important; border:1px solid var(--line) !important;
  border-radius:14px !important; box-shadow:0 8px 24px rgba(30,34,43,.10) !important;
  margin:0 0 1rem !important;
}
.st-key-export_bar {
  background:#fff; border:1px solid var(--line); border-radius:15px;
  padding:0.85rem 1rem 0.9rem; margin:0.2rem 0 1rem; box-shadow:var(--shadow-sm);
}
.export-head { display:flex; flex-wrap:wrap; align-items:baseline; gap:0.45rem 0.8rem; margin-bottom:0.55rem; }
.export-head b { font-family:var(--display); font-size:0.93rem; letter-spacing:-.02em; color:var(--ink); }
.export-head span { color:var(--muted); font-size:0.76rem; line-height:1.4; }
.st-key-export_bar .stDownloadButton button { white-space:nowrap; min-height:2.5rem; }
@media (max-width: 560px) {
  .st-key-export_bar .stDownloadButton button { white-space:normal; min-height:2.7rem; }
}
.kpi-card {
  background:#fff; border:1px solid var(--line); border-radius:15px; padding:1.05rem 1.15rem;
  height:100%; box-shadow:var(--shadow-sm);
}
.kpi-card .label {
  color:var(--muted); font-size:0.64rem; font-weight:700; letter-spacing:.075em;
  text-transform:uppercase; margin:0 0 0.42rem; line-height:1.3;
}
.kpi-card .value {
  font-family:var(--display); font-weight:800; font-size:1.62rem; letter-spacing:-.035em;
  font-variant-numeric:tabular-nums; color:var(--ink); line-height:1.12;
}
.kpi-card .value.tone-accent { color:var(--accent); }
.kpi-card .value.tone-positive { color:var(--pass); }
.kpi-card .value.tone-negative { color:var(--fix); }
.kpi-card .value.small { font-size:1.1rem; letter-spacing:-.015em; }
.kpi-card .cap { color:var(--muted); font-size:0.74rem; line-height:1.4; margin-top:0.42rem; }
.kpi-grid { display:grid; gap:1rem; grid-auto-rows:1fr; width:100%; margin:0 0 1rem 0; }
.kpi-grid .kpi-card { display:flex; flex-direction:column; min-width:0; height:100%; box-sizing:border-box; }
.kpi-grid .kpi-card .value { overflow-wrap:anywhere; }

.st-key-dashboard [class*="st-key-chart_"],
.st-key-dashboard [class*="st-key-card_"] {
  background:var(--surface) !important; border:1px solid var(--line) !important; border-radius:15px !important;
  padding:1.05rem 1.15rem 0.85rem !important; box-shadow:var(--shadow-sm) !important;
  margin-bottom:0.9rem !important;
}
.chart-title { font-family:var(--display); font-weight:700; font-size:0.93rem; letter-spacing:-.02em; color:var(--ink); margin:0 0 0.15rem; }
.chart-card-sub { color:var(--muted); font-size:0.72rem; margin:0 0 0.35rem; }
.page-question {
  font-family:var(--display); font-weight:700; font-size:1.08rem; letter-spacing:-.02em;
  color:var(--ink); margin:0 0 0.85rem;
}
.fact-list { display:flex; flex-direction:column; gap:0.65rem; margin-top:0.55rem; }
.fact-row { display:flex; align-items:baseline; justify-content:space-between; gap:1rem; border-bottom:1px solid var(--line-soft); padding-bottom:0.55rem; }
.fact-row:last-child { border-bottom:none; padding-bottom:0; }
.fact-row span { color:var(--muted); font-size:0.78rem; }
.fact-row b { color:var(--ink); font-size:0.86rem; font-weight:600; text-align:right; }

.gate-panel {
  border:1px solid var(--line); border-left:4px solid var(--review); border-radius:13px;
  padding:0.9rem 1.05rem; background:#fff; box-shadow:var(--shadow-sm); margin:0.25rem 0 1rem;
}
.gate-panel.unlocked { border-left-color:var(--pass); }
.gate-panel .gate-head { font-weight:600; color:var(--ink); font-size:0.88rem; }
.gate-panel .gate-body { color:var(--muted); font-size:0.82rem; margin-top:0.15rem; }
.gate-panel .gate-extra { color:var(--muted); font-size:0.8rem; margin-top:0.2rem; }

/* ---------- Expense list with hover delete ---------- */
.st-key-expense_table { margin-top:0.35rem; }
.st-key-expense_table .expense-head {
  color:var(--muted); font-size:0.64rem; font-weight:700; letter-spacing:.075em;
  text-transform:uppercase; padding:0 0.5rem 0.45rem; line-height:1.3;
}
.st-key-expense_table .expense-cell {
  font-size:0.86rem; color:var(--ink); padding:0.5rem 0.15rem; line-height:1.35;
}
.st-key-expense_table .expense-cat { color:var(--muted); font-size:0.8rem; }
.st-key-expense_table .expense-amount { text-align:right; font-variant-numeric:tabular-nums; font-weight:600; }
.st-key-expense_table .expense-head.expense-amount { font-weight:700; }
[class*="st-key-expense_row_"] {
  border-top:1px solid var(--line-soft); border-radius:9px;
  padding:0 0.35rem; margin:0 -0.35rem;
  transition:background .15s ease;
}
[class*="st-key-expense_row_"]:hover,
[class*="st-key-expense_row_"]:focus-within { background:#FAFAF8; }
[class*="st-key-expense_row_"] [data-testid="stHorizontalBlock"] { align-items:center; }
[class*="st-key-expense_row_"] .stButton { margin:0; display:flex; justify-content:flex-end; }
[class*="st-key-expense_row_"] .stButton button {
  opacity:0; transform:translateX(3px);
  min-height:1.9rem !important; width:1.9rem !important; height:1.9rem !important; padding:0 !important;
  border-radius:8px !important; border:1px solid transparent !important; background:transparent !important;
  color:var(--muted) !important; box-shadow:none !important;
  transition:opacity .15s ease, transform .15s ease, background .15s ease, color .15s ease, border-color .15s ease;
}
[class*="st-key-expense_row_"]:hover .stButton button,
[class*="st-key-expense_row_"]:focus-within .stButton button,
[class*="st-key-expense_row_"] .stButton button:focus-visible { opacity:1; transform:translateX(0); }
[class*="st-key-expense_row_"] .stButton button:hover {
  background:#FEF2F2 !important; border-color:#FECACA !important; color:var(--fix) !important;
}
[class*="st-key-expense_row_"] .stButton button:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
@media (hover: none) {
  [class*="st-key-expense_row_"] .stButton button { opacity:1; transform:none; }
}

/* ---------- Grouped expense summary (month calendar) ---------- */
.expense-summary {
  display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:0.55rem;
  margin:0.5rem 0 0.85rem;
}
.expense-summary > div {
  border:1px solid var(--line); border-radius:11px; background:#fff;
  padding:0.55rem 0.75rem; box-shadow:var(--shadow-sm);
}
.expense-summary span {
  display:block; color:var(--muted); font-size:0.62rem; font-weight:700;
  letter-spacing:.065em; text-transform:uppercase; line-height:1.3;
}
.expense-summary b {
  display:block; margin-top:0.12rem; color:var(--ink); font-size:0.98rem;
  font-weight:650; font-variant-numeric:tabular-nums;
}
.expense-group-label {
  color:var(--muted); font-size:0.64rem; font-weight:700; letter-spacing:.065em;
  text-transform:uppercase; margin:0 0 0.4rem;
}
.st-key-expense_year_prev button, .st-key-expense_year_next button {
  min-height:2rem !important; width:2rem !important; height:2rem !important; padding:0 !important;
  border-radius:8px !important; border:1px solid var(--line) !important; background:#fff !important;
  color:var(--muted) !important; box-shadow:none !important;
}
.st-key-expense_year_prev button:hover:not(:disabled),
.st-key-expense_year_next button:hover:not(:disabled) {
  border-color:var(--accent) !important; color:var(--accent) !important;
}
.st-key-expense_year_prev button:disabled, .st-key-expense_year_next button:disabled {
  opacity:.35 !important;
}
.expense-year-label {
  font-family:var(--display); font-weight:700; font-size:1rem; color:var(--ink);
  text-align:center; line-height:2rem; font-variant-numeric:tabular-nums;
}
.st-key-expense_calendar_grid [data-testid="stHorizontalBlock"] { gap:0.55rem; margin-bottom:0.55rem; }
.st-key-expense_calendar_grid .stButton { margin:0; }
[class*="st-key-expense_card_"] .stButton button {
  width:100% !important; min-height:4.6rem; align-items:flex-start; justify-content:center;
  text-align:left; padding:0.7rem 0.8rem !important; border-radius:12px !important;
  border:1px solid var(--line) !important; background:#fff !important; color:var(--ink) !important;
  box-shadow:var(--shadow-sm) !important; white-space:pre-line;
  transition:border-color .15s ease, box-shadow .15s ease, background .15s ease, transform .15s ease;
}
[class*="st-key-expense_card_"] .stButton button p {
  margin:0 !important; white-space:pre-line; text-align:left; line-height:1.45 !important;
  font-size:0.8rem !important; font-weight:600 !important; color:var(--ink) !important;
  font-variant-numeric:tabular-nums;
}
[class*="st-key-expense_card_"] .stButton button:hover {
  border-color:var(--accent-border) !important; background:#FFFDF9 !important;
  transform:translateY(-1px);
}
[class*="st-key-expense_card_"][class*="_on"] .stButton button,
[class*="st-key-expense_card_"][class*="_on"] .stButton button:hover {
  border-color:var(--accent) !important; background:var(--accent-light) !important;
  box-shadow:0 0 0 1px rgba(232,117,0,.15) !important;
}
[class*="st-key-expense_card_"][class*="_empty"] .stButton button {
  background:#FAFAFB !important;
}
[class*="st-key-expense_card_"][class*="_empty"] .stButton button p { color:var(--muted) !important; }
[class*="st-key-expense_month_panel"] {
  border:1px solid var(--accent-border); border-radius:13px; background:#fff;
  padding:0.85rem 0.95rem 0.65rem; margin-top:0.75rem; box-shadow:var(--shadow-sm);
}
[class*="st-key-expense_undated_panel"] {
  border:1px solid var(--line); border-radius:13px; background:#fff;
  padding:0.85rem 0.95rem 0.65rem; margin-top:0.75rem; box-shadow:var(--shadow-sm);
}
.expense-month-panel-head {
  display:flex; justify-content:space-between; align-items:baseline; gap:1rem;
  padding:0 0.15rem 0.55rem; border-bottom:1px solid var(--line-soft); margin-bottom:0.4rem;
}
.expense-month-name {
  font-family:var(--display); font-weight:700; font-size:0.98rem; color:var(--ink);
}
.expense-month-meta { color:var(--muted); font-size:0.76rem; margin-left:0.55rem; }
.expense-month-panel-head b {
  font-variant-numeric:tabular-nums; font-size:0.95rem; color:var(--ink);
}
.expense-empty-month { color:var(--muted); font-size:0.84rem; padding:0.35rem 0.15rem 0.45rem; }

.st-key-dashboard .stTabs { margin-top:0.15rem; }
.st-key-dashboard .stTabs [data-baseweb="tab-list"],
.st-key-dashboard .stTabs [role="tablist"] {
  gap:2px; background:#fff; border:1px solid var(--line); border-radius:13px;
  padding:5px; box-shadow:var(--shadow-sm); width:fit-content; max-width:100%;
  overflow-x:auto; height:auto; display:flex; align-items:center;
}
.st-key-dashboard .stTabs [data-baseweb="tab"],
.st-key-dashboard .stTabs [role="tab"] {
  height:auto; min-height:2.05rem; padding:0.42rem 0.95rem; border-radius:9px;
  background:transparent; color:var(--muted); font-weight:500; font-size:0.84rem;
  border:none; white-space:nowrap; cursor:pointer; display:flex; align-items:center;
}
.st-key-dashboard .stTabs [data-baseweb="tab"]:hover,
.st-key-dashboard .stTabs [role="tab"]:hover { color:var(--ink); }
.st-key-dashboard .stTabs [aria-selected="true"] { background:var(--ink) !important; color:#fff !important; font-weight:600 !important; }
.st-key-dashboard .stTabs [aria-selected="true"] p { color:#fff !important; font-weight:600 !important; }
.st-key-dashboard .stTabs [data-baseweb="tab-highlight"],
.st-key-dashboard .stTabs [data-baseweb="tab-border"],
.st-key-dashboard .stTabs .react-aria-SelectionIndicator { display:none !important; }
.st-key-dashboard .stTabs [data-baseweb="tab-panel"],
.st-key-dashboard .stTabs [data-testid="stTabPanel"] { padding-top:1.05rem; }

.st-key-dashboard [data-testid="stProgress"] > div > div > div { background:var(--accent) !important; }
.st-key-dashboard [data-testid="stProgress"] p { color:var(--muted) !important; font-size:0.76rem; }

.st-key-dashboard table { width:100%; border-collapse:collapse; font-size:0.82rem; }
.st-key-dashboard thead th {
  text-align:left; text-transform:uppercase; letter-spacing:.05em; font-size:0.63rem;
  font-weight:700; color:var(--muted); padding:0.55rem 0.75rem; border-bottom:1px solid var(--line);
  background:var(--page);
}
.st-key-dashboard tbody td { padding:0.55rem 0.75rem; border-bottom:1px solid var(--line-soft); color:var(--ink); }
.st-key-dashboard tbody tr:last-child td { border-bottom:none; }
.st-key-dashboard h3 { font-size:0.98rem; font-weight:700; margin:0.9rem 0 0.45rem; }
.st-key-dashboard [data-testid="stDownloadButton"] button {
  background:#fff !important; color:var(--ink) !important; border:1px solid var(--line) !important;
  border-radius:9px !important; padding:0.5rem 0.85rem !important; font-weight:600 !important;
  font-size:0.8rem !important; box-shadow:none !important;
}
.st-key-dashboard [data-testid="stDownloadButton"] button:hover { border-color:var(--accent) !important; color:var(--accent) !important; }

/* ---------- Customer CRM: public QR signup ---------- */
.st-key-join_page { max-width:580px; margin:1.8rem auto 0; }
.join-brand { display:flex; justify-content:center; margin-bottom:1.2rem; }
.join-head { text-align:center; margin:0 0 1.25rem; }
.join-head h1 { font-family:var(--display); font-weight:800; font-size:clamp(1.9rem,5vw,2.5rem); letter-spacing:-.04em; color:var(--ink); margin:.35rem 0 .55rem; line-height:1.12; }
.join-head p { color:var(--muted); font-size:.94rem; line-height:1.55; margin:0; }
.st-key-join_page [data-testid="stForm"] {
  background:#fff !important; border:1px solid var(--line) !important; border-radius:18px !important;
  padding:1.35rem 1.35rem 1.2rem !important; box-shadow:var(--shadow-xl) !important;
}
.st-key-join_page label p {
  font-size:.68rem !important; font-weight:700 !important; letter-spacing:.06em !important;
  text-transform:uppercase !important; color:var(--muted) !important;
}
.st-key-join_page input {
  border-radius:11px !important; border:1px solid var(--line) !important;
  padding:.72rem .85rem !important; font-size:.95rem !important; min-height:46px;
}
.st-key-join_page [data-testid="stFormSubmitButton"] button {
  width:100% !important; background:var(--accent) !important; color:#fff !important;
  border:none !important; border-radius:11px !important; padding:.78rem 1rem !important;
  font-weight:700 !important; font-size:.95rem !important; justify-content:center !important;
}
.st-key-join_page [data-testid="stFormSubmitButton"] button:hover { background:var(--accent-hover) !important; }
.st-key-join_page [data-testid="stFormSubmitButton"] button p { color:#fff !important; }
.st-key-join_page [data-testid="stCaptionContainer"] { text-align:center; margin-top:.8rem; }
.join-result {
  background:#fff; border:1px solid var(--accent-border); border-radius:18px;
  padding:1.4rem 1.35rem 1.25rem; text-align:center; box-shadow:var(--shadow-xl);
}
.join-result-title { font-family:var(--display); font-weight:800; font-size:1.35rem; letter-spacing:-.03em; color:var(--ink); margin:0 0 .35rem; }
.join-result p { color:var(--muted); font-size:.88rem; line-height:1.5; margin:0 0 .95rem; }
.join-offer { display:inline-block; background:var(--accent-light); color:#8A4A0B; border:1px solid var(--accent-border); border-radius:999px; padding:.25rem .7rem; font-size:.8rem; font-weight:700; margin-bottom:.85rem; }
.join-code { font-family:var(--display); font-weight:800; font-size:clamp(1.7rem,6vw,2.3rem); letter-spacing:.08em; color:var(--ink); background:var(--page); border:1px dashed var(--line); border-radius:12px; padding:.65rem .5rem; margin:.15rem 0 .8rem; user-select:all; }
.join-code-status { font-size:.83rem; font-weight:600; border-radius:10px; padding:.55rem .7rem; line-height:1.45; }
.join-code-status.ready { color:#065F46; background:#ECFDF5; border:1px solid #A7F3D0; }
.join-code-status.used { color:#7F1D1D; background:#FEF2F2; border:1px solid #FECACA; }

/* ---------- Customer CRM: admin workspace ---------- */
.crm-section-head { margin:1.5rem 0 .7rem; }
.crm-section-head h2 { font-family:var(--display); font-weight:800; font-size:1.25rem; letter-spacing:-.03em; color:var(--ink); margin:.22rem 0 0; }
.crm-mini-label { color:var(--muted); font-size:.66rem; font-weight:700; letter-spacing:.08em; text-transform:uppercase; margin:0 0 .35rem; }
.st-key-crm_qr_card {
  background:#fff !important; border:1px solid var(--line) !important; border-radius:16px !important;
  padding:1.15rem 1.2rem !important; box-shadow:var(--shadow-sm) !important;
}
.st-key-crm_qr_card [data-testid="stForm"] { border:none !important; padding:0 !important; }
.qr-box { display:flex; justify-content:center; align-items:center; background:#fff; border:1px solid var(--line-soft); border-radius:12px; padding:.45rem; }
.qr-box img { width:100%; max-width:190px; height:auto; display:block; }
.crm-detail-card {
  background:#fff; border:1px solid var(--line); border-radius:14px; padding:1rem 1.1rem;
  margin:.9rem 0 .75rem; box-shadow:var(--shadow-sm);
}
.st-key-crm_passport { align-self:flex-start; }
.crm-passport-card {
  margin-top:0; border-radius:14px; border:1px solid var(--line);
  box-shadow:var(--shadow-sm); background:#fff; padding:1rem 1rem .9rem;
}
.crm-passport-head {
  display:flex; justify-content:space-between; align-items:flex-start; gap:.9rem;
  padding-bottom:.75rem; margin-bottom:.15rem; border-bottom:1px solid var(--line-soft);
}
.crm-passport-name-wrap { min-width:0; }
.crm-passport-kicker { color:var(--muted); font-size:.64rem; font-weight:700; letter-spacing:.08em; text-transform:uppercase; margin-bottom:.2rem; }
.crm-passport-badges { display:flex; flex-wrap:wrap; gap:.35rem; justify-content:flex-end; }
.crm-passport-badge { display:inline-block; border-radius:999px; padding:.18rem .55rem; font-size:.67rem; font-weight:600; border:1px solid var(--line); color:var(--muted); background:#FAFAFA; white-space:nowrap; }
.crm-passport-badge.ok { color:#166534; background:#F0FDF4; border-color:#BBF7D0; }
.crm-passport-badge.used { color:#991B1B; background:#FEF2F2; border-color:#FECACA; }
.crm-passport-badge.off { color:#6B7280; background:#F9FAFB; border-color:#E5E7EB; }
.crm-passport-rows { margin-top:.1rem; }
.crm-detail-title { font-family:var(--display); font-weight:700; font-size:1.2rem; color:var(--ink); margin:0; line-height:1.2; }
.crm-detail-row { display:flex; justify-content:space-between; gap:1rem; padding:.55rem 0; border-bottom:1px solid var(--line-soft); font-size:.84rem; color:var(--muted); }
.crm-detail-row:last-child { border-bottom:none; padding-bottom:.1rem; }
.crm-detail-row b { color:var(--ink); font-weight:600; text-align:right; word-break:break-word; }
.crm-passport-empty {
  background:#FCFCFD; border:1px dashed var(--line); border-radius:14px;
  padding:1.25rem 1rem; color:var(--muted); min-height:180px;
  display:flex; flex-direction:column; justify-content:center;
}
.crm-passport-empty-title { font-family:var(--display); font-size:1rem; font-weight:700; color:var(--ink); margin-bottom:.2rem; }
.crm-passport-empty p { margin:0; font-size:.84rem; line-height:1.55; }
.crm-outreach-summary {
  background:#fff; border:1px solid var(--line); border-radius:12px; padding:.65rem .85rem;
  margin:.35rem 0 .75rem; color:var(--muted); font-size:.84rem; line-height:1.5;
}
.crm-outreach-summary b { color:var(--ink); }
.crm-locked, .crm-stub {
  background:#fff; border:1px dashed var(--line); border-radius:14px; padding:1.05rem 1.15rem;
  margin:1.1rem 0 .5rem; color:var(--muted);
}
.crm-locked { border-style:dashed; }
.crm-stub { background:var(--accent-light); border:1px solid var(--accent-border); color:#8A4A0B; }
.crm-locked-title { font-family:var(--display); font-weight:700; font-size:.95rem; color:var(--ink); margin:0 0 .25rem; }
.crm-stub .crm-locked-title { color:#7A3E06; }
.crm-locked p, .crm-stub p { margin:0; font-size:.84rem; line-height:1.55; }

/* ---------- Footer ---------- */
.st-key-site_footer {
  border-top:1px solid var(--line); margin-top:2.8rem; padding:1.15rem 0 0.3rem;
  background:transparent;
}
.footer-inner { display:flex; align-items:center; justify-content:space-between; gap:1rem; flex-wrap:wrap; }
.footer-brand { display:flex; align-items:center; gap:0.62rem; height:2.15rem; }
.footer-copy { color:var(--muted); font-size:0.74rem; line-height:1.5; }

@media (max-width: 900px) {
  .st-key-plan_Starter, .st-key-plan_Growth, .st-key-plan_Pro { min-height:0; }
  .kpi-grid { grid-template-columns:repeat(2,minmax(0,1fr)) !important; }
}
@media (max-width: 560px) {
  .kpi-grid { grid-template-columns:1fr !important; }
  .expense-summary { grid-template-columns:1fr; }
  [class*="st-key-expense_month_panel"], [class*="st-key-expense_undated_panel"] { padding:0.75rem 0.7rem 0.5rem; }
  .st-key-billing_toggle [data-testid="stHorizontalBlock"] { flex-wrap:nowrap !important; }
  .st-key-billing_toggle [data-testid="stColumn"] {
    flex:1 1 0 !important; width:auto !important; min-width:0 !important;
  }
  .st-key-billing_toggle button { padding:0.55rem 0.6rem !important; }
}
@media (max-width: 760px) {
  .block-container, [data-testid="stMainBlockContainer"] { padding-left:1rem; padding-right:1rem; }
  .st-key-site_header { margin:-0.75rem 0 1.1rem; padding:0.4rem 0; }
  .st-key-site_header [data-testid="stHorizontalBlock"] {
    flex-wrap:nowrap !important; overflow-x:auto; gap:0.1rem !important;
    align-items:center !important; scrollbar-width:none;
  }
  .st-key-site_header [data-testid="stHorizontalBlock"]::-webkit-scrollbar { display:none; }
  .st-key-site_header [data-testid="stColumn"] {
    flex:0 0 auto !important; width:auto !important; min-width:0 !important;
  }
  .st-key-site_header .brand-word { display:none; }
  .st-key-site_header .brand-lockup { height:2rem; }
  .st-key-site_header .brand-icon { width:2rem; height:2rem; border-radius:9px; }
  .st-key-site_header .brand-icon svg { width:1.1rem; height:1.1rem; }
  .st-key-site_header button {
    width:auto !important; white-space:nowrap;
    padding:0.4rem 0.55rem !important; min-height:2.1rem !important;
    font-size:0.8rem !important;
  }
  .st-key-site_header .st-key-nav_launch button { padding:0.45rem 0.7rem !important; }
  [data-testid="stLayoutWrapper"]:has(> .st-key-dashboard_filters) { top:3.85rem; }
  .st-key-export_bar { padding:0.8rem 0.85rem 0.85rem; }
  .st-key-export_bar [data-testid="stHorizontalBlock"] { flex-wrap:wrap !important; }
  .st-key-export_bar [data-testid="stColumn"] {
    flex:1 1 100% !important; width:100% !important; min-width:0 !important;
  }
  .st-key-expense_calendar_grid [data-testid="stHorizontalBlock"] { flex-wrap:wrap !important; }
  .st-key-expense_calendar_grid [data-testid="stColumn"] {
    flex:1 1 calc(50% - 0.35rem) !important; width:auto !important; min-width:0 !important;
  }
  .home-hero { padding-top:1.8rem; }
  .st-key-feature_band, .st-key-cta_band { padding:1.6rem 1.3rem !important; }
  .preview-body { padding:1.1rem 1rem 0.9rem; }
  .st-key-auth_card, .st-key-checkout_card { padding:1.5rem 1.3rem 1.2rem !important; }
  .st-key-join_page { margin-top:.8rem; }
  .st-key-join_page [data-testid="stForm"] { padding:1.1rem 1rem !important; }
  .st-key-crm_passport { position:static; }
  .crm-detail-row { flex-direction:column; gap:.15rem; }
  .crm-detail-row b { text-align:left; }
}
</style>
"""

PLOTLY_LAYOUT = dict(
    font=dict(family="Inter, system-ui, sans-serif", color="#1E222B"),
    paper_bgcolor="#FFFFFF",
    plot_bgcolor="#FFFFFF",
    colorway=["#E87500"],
)

PY = "Inter, system-ui, sans-serif"
