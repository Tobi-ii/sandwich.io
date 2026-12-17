"""Design tokens for the Sandwich UI (SANDWICH_UI_UX blueprint §2.2)."""

COLORS = {
    "primary_text": "#252A35",
    "secondary_text": "#667085",
    "background": "#FFFFFF",
    "secondary_background": "#F7F8FA",
    "border": "#E5E7EB",
    "accent": "#B84F08",
    "success": "#16845B",
    "warning": "#B7791F",
    "error": "#C0392B",
    "chart_neutral": "#8A9AAF",
    "chart_highlight": "#D94B42",
}

# Streamlit config.toml equivalents (approximate: plotly + css).
CSS = """
.st { background-color: #FFFFFF; color: #252A35; font-family: Inter, 'Segoe UI', sans-serif; }
h1, h2, h3 { color: #252A35; }
[data-testid="stMetricValue"] { font-size: 1.75rem; font-weight: 600; }
[data-testid="stMarkdown"] p { color: #252A35; }
"""

PY = "Inter, 'Segoe UI', sans-serif"