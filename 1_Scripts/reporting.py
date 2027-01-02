"""M5 - reporting and export (PRD FR-9).

All export construction lives outside the Streamlit layer:

* six-page PDF report (one page per dashboard page, in PRD order), with the
  active filter description and generation timestamp on every page;
* CSV export of the current filtered sales rows;
* CSV export of the current filtered ranked menu;
* deterministic file names ``sandwich_<restaurant>_<start>_<end>_<timestamp>``.

The PDF uses the same KPI card builders and page datasets as the on-screen
dashboard, so exported values equal the screen at export time. Building happens
in memory only: a failed export cannot mutate or corrupt the loaded data.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
import os
import re
from typing import Any
from xml.sax.saxutils import escape as _xml_escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

import metrics as M
import currency as currency_lib
from dashboard import PAGE_NAMES, build_page_data
from filters import FilterContext

PAGE_QUESTIONS: dict[str, str] = {
    "Overview": "How is the restaurant performing?",
    "Sales": "Where is revenue coming from?",
    "Menu": "Which products are performing?",
    "Customers": "Who is buying?",
    "Operations": "When and how is the restaurant operating?",
    "Profitability": "How much is the business actually making?",
}

DEFAULT_RESTAURANT = "Demo Restaurant"
NAIRA = "\u20a6"
DASH = "\u2014"

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ASSET_FONT_DIR = os.path.join(_ROOT, "3_App", "assets", "fonts")
_FONT_CACHE: dict[str, Any] = {}


# ---------------------------------------------------------------------------
# Formatting shared with the screen
# ---------------------------------------------------------------------------

def format_money(value: Any) -> str:
    """Format a headline money value using the active currency setting."""
    return currency_lib.format_money(value)


def format_optional_money(value: Any) -> str:
    if value is None:
        return DASH
    try:
        if pd.isna(value):
            return DASH
    except (TypeError, ValueError):
        pass
    return format_money(value)


def format_ratio(value: Any, digits: int = 1) -> str:
    if value is None:
        return DASH
    try:
        if pd.isna(value):
            return DASH
    except (TypeError, ValueError):
        pass
    return f"{float(value):.{digits}%}"


def page_kpi_cards(
    page: str,
    data: dict[str, Any],
    measures: dict[str, Any],
    ctx: FilterContext | None = None,
) -> list[dict[str, Any]]:
    """Return the on-screen KPI cards for one dashboard page.

    Both the Streamlit renderer and the PDF report call this function so the
    exported headline values are the same strings shown on screen.
    """
    m = measures
    ctx = ctx or FilterContext()
    if page == "Overview":
        return [
            {"label": "Revenue", "value": format_money(m["Revenue"]), "tone": "accent"},
            {"label": "Receipts", "value": f"{m['Receipts']:,}"},
            {"label": "Avg Ticket", "value": format_optional_money(m["Avg Ticket"])},
            {"label": "Revenue per Trading Day",
             "value": format_money(m["Revenue per Trading Day"]) if m["Revenue per Trading Day"] else DASH},
            {"label": "Cost Status", "value": m["Cost Status"], "small": True},
        ]
    if page == "Sales":
        return [
            {"label": "Revenue", "value": format_money(m["Revenue"]), "tone": "accent"},
            {"label": "Units Sold", "value": f"{m['Units Sold']:,.0f}"},
            {"label": "Avg Selling Price", "value": format_optional_money(data["avg_selling_price"])},
        ]
    if page == "Menu":
        return [
            {"label": "Menu Income", "value": format_money(m["Menu Income"]), "tone": "accent"},
            {"label": "Menu Units", "value": f"{m['Menu Units']:,.0f}"},
            {"label": "Avg Menu Price", "value": format_optional_money(m["Avg Menu Price"])},
            {"label": "Menu Share",
             "value": format_ratio(m["Menu Share"]) if m["Menu Share"] is not None else DASH},
        ]
    if page == "Customers":
        return [
            {"label": "Receipts", "value": f"{m['Receipts']:,}", "tone": "accent"},
            {"label": "Avg Ticket", "value": format_optional_money(m["Avg Ticket"])},
            {"label": "Items per Receipt",
             "value": f"{data['items_per_receipt']:.2f}" if data["items_per_receipt"] is not None else DASH},
            {"label": "Menu Items per Receipt",
             "value": f"{m['Menu Items per Receipt']:.2f}" if m["Menu Items per Receipt"] is not None else DASH},
        ]
    if page == "Operations":
        return [
            {"label": "Trading Days", "value": f"{m['Trading Days']:,}", "tone": "accent"},
            {"label": "Best Weekday", "value": m["Best Weekday"] or DASH},
            {"label": "Peak Hour", "value": m["Peak Hour"] or DASH},
        ]
    if page == "Profitability":
        gp = m["Gross Profit"]
        net = m["Net Profit"]
        gm = m["Gross Margin %"]
        nm = m["Net Margin %"]
        locked_reason = "Locked until 95.00% cost coverage"
        net_reason = (
            "Blank: Category, Payment, or Daypart filter active"
            if ctx.blocks_net_profit() else locked_reason
        )
        return [
            {"label": "Revenue", "value": format_money(m["Revenue"]), "tone": "accent"},
            {"label": "OPEX", "value": format_money(m["OPEX"])},
            {"label": "After OPEX, before food cost", "value": format_money(m["After OPEX, before food cost"])},
            {"label": "Cost Coverage %", "value": format_ratio(m["Cost Coverage %"], digits=2),
             "caption": "target 95.00%"},
            {"label": "Gross Profit", "value": format_optional_money(gp),
             "caption": None if gp is not None else locked_reason,
             "tone": ("positive" if gp >= 0 else "negative") if gp is not None else None},
            {"label": "Gross Margin %",
             "value": format_ratio(gm) if gm is not None else DASH,
             "caption": None if gm is not None else locked_reason},
            {"label": "Net Profit", "value": format_optional_money(net),
             "caption": None if net is not None else net_reason,
             "tone": ("positive" if net >= 0 else "negative") if net is not None else None},
            {"label": "Net Margin %",
             "value": format_ratio(nm) if nm is not None else DASH,
             "caption": None if nm is not None else net_reason},
            {"label": "Cost Status", "value": m["Cost Status"], "small": True},
        ]
    raise ValueError(f"Unknown dashboard page: {page}")


def format_pnl_table(pl: pd.DataFrame | None) -> pd.DataFrame:
    """Format the monthly P&L as displayed in the UI and PDF (gated cells = dash)."""
    columns = ["Month", "Revenue", "COGS", "Gross Profit", "OPEX", "Net Profit"]
    if pl is None or pl.empty:
        return pd.DataFrame(columns=columns)

    def cell(value: Any) -> str:
        return DASH if value is None or pd.isna(value) else format_money(value)

    return pd.DataFrame({
        "Month": pl["Month"],
        "Revenue": pl["Revenue"].map(format_money),
        "COGS": pl["COGS"].map(cell),
        "Gross Profit": pl["Gross Profit"].map(cell),
        "OPEX": pl["OPEX"].map(format_money),
        "Net Profit": pl["Net Profit"].map(cell),
    }, columns=columns)


# ---------------------------------------------------------------------------
# Filters, timestamps and file names
# ---------------------------------------------------------------------------

def describe_filters(ctx: FilterContext | None) -> str:
    """Human-readable active filter description for the report header."""
    if ctx is None or ctx.active_count == 0:
        return "None (all data)"
    parts: list[str] = []
    if ctx.date_start is not None or ctx.date_end is not None:
        start = ctx.date_start.isoformat() if ctx.date_start else "start"
        end = ctx.date_end.isoformat() if ctx.date_end else "end"
        parts.append(f"Date range: {start} to {end}")
    if ctx.categories:
        parts.append("Category: " + ", ".join(str(v) for v in ctx.categories))
    if ctx.payments:
        parts.append("Payment: " + ", ".join(str(v) for v in ctx.payments))
    if ctx.dayparts:
        parts.append("Daypart: " + ", ".join(str(v) for v in ctx.dayparts))
    if ctx.weekdays:
        parts.append("Weekday: " + ", ".join(str(v) for v in ctx.weekdays))
    return "; ".join(parts) if parts else "None (all data)"


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", (value or "").strip().lower()).strip("_")
    return cleaned or "restaurant"


def _data_bounds(
    df: pd.DataFrame | None,
    ctx: FilterContext | None,
) -> tuple[str, str]:
    start = end = None
    if df is not None and not df.empty and "date" in df.columns:
        dates = pd.to_datetime(df["date"], errors="coerce").dropna()
        if not dates.empty:
            start, end = dates.min().date(), dates.max().date()
    if start is None and ctx is not None:
        start = ctx.date_start
    if end is None and ctx is not None:
        end = ctx.date_end
    fmt = lambda value: value.strftime("%Y%m%d") if value is not None else "all"
    return fmt(start), fmt(end)


def export_basename(
    restaurant_name: str,
    df: pd.DataFrame | None,
    ctx: FilterContext | None = None,
    generated_at: datetime | None = None,
) -> str:
    """Return ``sandwich_<restaurant>_<start>_<end>_<timestamp>``."""
    when = generated_at or datetime.now()
    start, end = _data_bounds(df, ctx)
    return (
        f"sandwich_{_slug(restaurant_name)}_{start}_{end}_"
        f"{when.strftime('%Y%m%d_%H%M%S')}"
    )


def export_filename(
    kind: str,
    restaurant_name: str,
    df: pd.DataFrame | None,
    ctx: FilterContext | None = None,
    generated_at: datetime | None = None,
) -> str:
    """Return the download filename for ``pdf``, ``sales`` or ``ranked_menu``."""
    base = export_basename(restaurant_name, df, ctx, generated_at)
    suffixes = {
        "pdf": ".pdf",
        "sales": "_sales.csv",
        "ranked_menu": "_ranked_menu.csv",
    }
    try:
        return base + suffixes[kind]
    except KeyError as exc:
        raise ValueError(f"Unknown export kind: {kind}") from exc


# ---------------------------------------------------------------------------
# CSV exports
# ---------------------------------------------------------------------------

def build_sales_csv(df: pd.DataFrame) -> bytes:
    """Export the currently filtered row-level sales table as UTF-8 CSV."""
    frame = df if df is not None else pd.DataFrame()
    return frame.to_csv(index=False).encode("utf-8-sig")


def build_ranked_menu_csv(ranked: pd.DataFrame | None) -> bytes:
    """Export the currently filtered full ranked menu as UTF-8 CSV."""
    frame = ranked if ranked is not None else pd.DataFrame()
    return frame.to_csv(index=False).encode("utf-8-sig")


# ---------------------------------------------------------------------------
# PDF report
# ---------------------------------------------------------------------------

def _register_fonts() -> tuple[str, str]:
    if _FONT_CACHE.get("done"):
        return _FONT_CACHE["regular"], _FONT_CACHE["bold"]
    candidates = [
        (
            os.environ.get("SANDWICH_PDF_FONT_REGULAR"),
            os.environ.get("SANDWICH_PDF_FONT_BOLD"),
        ),
        (
            os.path.join(_ASSET_FONT_DIR, "DejaVuSansCondensed.ttf"),
            os.path.join(_ASSET_FONT_DIR, "DejaVuSansCondensed-Bold.ttf"),
        ),
        (
            r"C:\Windows\Fonts\DejaVuSansCondensed.ttf",
            r"C:\Windows\Fonts\DejaVuSansCondensed-Bold.ttf",
        ),
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ),
    ]
    for regular_path, bold_path in candidates:
        if not regular_path or not os.path.exists(regular_path):
            continue
        try:
            pdfmetrics.registerFont(TTFont("SandwichSans", regular_path))
            if bold_path and os.path.exists(bold_path):
                pdfmetrics.registerFont(TTFont("SandwichSans-Bold", bold_path))
                bold_name = "SandwichSans-Bold"
            else:
                bold_name = "SandwichSans"
            pdfmetrics.registerFontFamily(
                "SandwichSans",
                normal="SandwichSans",
                bold=bold_name,
                italic="SandwichSans",
                boldItalic=bold_name,
            )
            _FONT_CACHE.update(
                {"done": True, "regular": "SandwichSans", "bold": bold_name}
            )
            return "SandwichSans", bold_name
        except Exception:
            continue
    _FONT_CACHE.update({"done": True, "regular": "Helvetica", "bold": "Helvetica-Bold"})
    return "Helvetica", "Helvetica-Bold"


def _make_styles(regular: str, bold: str) -> dict[str, ParagraphStyle]:
    ink = colors.HexColor("#1F2328")
    muted = colors.HexColor("#5A6270")
    accent = colors.HexColor("#E87500")
    return {
        "brand": ParagraphStyle(
            "SandwichBrand", fontName=bold, fontSize=9, leading=11,
            textColor=accent, spaceAfter=6, spaceBefore=0,
        ),
        "title": ParagraphStyle(
            "SandwichTitle", fontName=bold, fontSize=20, leading=24,
            textColor=ink, spaceAfter=2,
        ),
        "meta": ParagraphStyle(
            "SandwichMeta", fontName=regular, fontSize=8.5, leading=12,
            textColor=muted, spaceAfter=1,
        ),
        "question": ParagraphStyle(
            "SandwichQuestion", fontName=bold, fontSize=11, leading=14,
            textColor=ink, spaceBefore=8, spaceAfter=8,
        ),
        "section": ParagraphStyle(
            "SandwichSection", fontName=bold, fontSize=10, leading=13,
            textColor=ink, spaceBefore=8, spaceAfter=4,
        ),
        "note": ParagraphStyle(
            "SandwichNote", fontName=regular, fontSize=7.5, leading=10,
            textColor=muted, spaceBefore=3,
        ),
        "cell": ParagraphStyle(
            "SandwichCell", fontName=regular, fontSize=8, leading=10.5,
            textColor=ink,
        ),
        "cell_bold": ParagraphStyle(
            "SandwichCellBold", fontName=bold, fontSize=8, leading=10.5,
            textColor=ink,
        ),
        "cell_right": ParagraphStyle(
            "SandwichCellRight", fontName=regular, fontSize=8, leading=10.5,
            textColor=ink, alignment=2,
        ),
        "head": ParagraphStyle(
            "SandwichHead", fontName=bold, fontSize=8, leading=10.5,
            textColor=ink,
        ),
        "head_right": ParagraphStyle(
            "SandwichHeadRight", fontName=bold, fontSize=8, leading=10.5,
            textColor=ink, alignment=2,
        ),
    }


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(_xml_escape("" if text is None else str(text)), style)


def _table(
    rows: list[list[Any]],
    widths: list[float],
    styles: dict[str, ParagraphStyle],
    right_cols: set[int] | None = None,
    total_row: bool = False,
) -> Table:
    """Build a compact ReportLab table with wrapped text cells."""
    right_cols = right_cols or set()
    wrapped: list[list[Any]] = []
    for r_idx, row in enumerate(rows):
        cells: list[Any] = []
        for c_idx, value in enumerate(row):
            if r_idx == 0:
                style = styles["head_right"] if c_idx in right_cols else styles["head"]
            elif total_row and r_idx == len(rows) - 1:
                style = styles["cell_bold"]
            else:
                style = styles["cell_right"] if c_idx in right_cols else styles["cell"]
            cells.append(_p(value, style))
        wrapped.append(cells)
    table = Table(wrapped, colWidths=widths, repeatRows=1, hAlign="LEFT")
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F6F7F9")),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor("#D9DDE3")),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2.4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.4),
    ]
    if total_row:
        commands.append(
            ("LINEABOVE", (0, -1), (-1, -1), 0.5, colors.HexColor("#D9DDE3"))
        )
    table.setStyle(TableStyle(commands))
    return table


def _kpi_table(
    cards: list[dict[str, Any]],
    styles: dict[str, ParagraphStyle],
    width: float,
) -> Table:
    rows: list[list[Any]] = [["Metric", "Value", "Note"]]
    for card in cards:
        rows.append([card.get("label", ""), card.get("value", ""), card.get("caption") or ""])
    table = _table(rows, [width * 0.36, width * 0.27, width * 0.37], styles, right_cols={1})
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#FFF4E6")),
        ("LINEBELOW", (0, 0), (-1, 0), 0.75, colors.HexColor("#F2C999")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FCFCFD")]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def _series_rows(series: pd.Series | None, label: str, money: bool = True) -> list[list[Any]]:
    rows: list[list[Any]] = [[label, "Value"]]
    if series is None or len(series) == 0:
        rows.append([DASH, DASH])
        return rows
    for key, value in series.items():
        if value is None or pd.isna(value):
            formatted = DASH
        elif money:
            formatted = format_money(value)
        else:
            formatted = f"{int(round(float(value))):,}"
        rows.append([str(key), formatted])
    return rows


def _page_tables(
    page: str,
    data: dict[str, Any],
    measures: dict[str, Any],
    styles: dict[str, ParagraphStyle],
    width: float,
) -> list[Any]:
    """Return the page-specific tables and notes for the PDF."""
    flow: list[Any] = []
    m = measures
    if page == "Overview":
        top = data.get("top_dishes")
        rows: list[list[Any]] = [["Rank", "Dish", "Category", "Menu Income"]]
        if top is not None and not top.empty:
            for _, row in top.head(8).iterrows():
                rows.append([
                    int(row["Menu Rank"]),
                    row["Dish"],
                    row["Category"],
                    format_money(row["Menu Income"]),
                ])
        else:
            rows.append([DASH, DASH, DASH, DASH])
        flow.append(_p("Top 8 dishes by Menu Income", styles["section"]))
        flow.append(_table(
            rows,
            [width * 0.10, width * 0.36, width * 0.30, width * 0.24],
            styles,
            right_cols={3},
        ))
        flow.append(_p("Sales before discounts.", styles["note"]))
        return flow

    if page == "Sales":
        blocks = [
            ("Revenue by category", data.get("revenue_by_category")),
            ("Revenue by payment", data.get("revenue_by_payment")),
            ("Revenue by daypart", data.get("revenue_by_daypart")),
        ]
        for title, series in blocks:
            flow.append(_p(title, styles["section"]))
            flow.append(_table(
                _series_rows(series, title.replace("Revenue by ", "").title()),
                [width * 0.62, width * 0.38],
                styles,
                right_cols={1},
            ))
        cash = m.get("Cash Share")
        if cash is not None:
            flow.append(_p(f"Cash Share: {cash:.1%}", styles["note"]))
        return flow

    if page == "Menu":
        ranked = data.get("ranked_menu")
        rows = [[
            "Menu Rank", "Dish", "Category", "Menu Income", "Menu Units",
            "Avg Menu Price", "Menu Share",
        ]]
        if ranked is not None and not ranked.empty:
            for _, row in ranked.head(10).iterrows():
                rows.append([
                    int(row["Menu Rank"]),
                    row["Dish"],
                    row["Category"],
                    format_money(row["Menu Income"]),
                    f"{row['Menu Units']:,.0f}",
                    format_optional_money(row["Avg Menu Price"]),
                    format_ratio(row["Menu Share"]),
                ])
            rows.append([
                "",
                "Total",
                "",
                format_money(m["Menu Income"]),
                f"{m['Menu Units']:,.0f}",
                format_optional_money(m["Avg Menu Price"]),
                format_ratio(data.get("menu_share_total")),
            ])
            note = (
                f"Showing top {min(10, len(ranked))} of {len(ranked)} dishes; "
                "the full ranked menu is available as CSV."
            )
        else:
            rows.append([DASH, DASH, DASH, DASH, DASH, DASH, DASH])
            note = "No ranked menu rows for the current filters."
        flow.append(_p("Ranked menu - top 10", styles["section"]))
        flow.append(_table(
            rows,
            [
                width * 0.08, width * 0.28, width * 0.22, width * 0.14,
                width * 0.10, width * 0.11, width * 0.07,
            ],
            styles,
            right_cols={0, 3, 4, 5, 6},
            total_row=True,
        ))
        flow.append(_p(note, styles["note"]))
        return flow

    if page == "Customers":
        flow.append(_p("Receipts by payment", styles["section"]))
        flow.append(_table(
            _series_rows(data.get("receipts_by_payment"), "Payment", money=False),
            [width * 0.62, width * 0.38],
            styles,
            right_cols={1},
        ))
        flow.append(_p("Average ticket by daypart", styles["section"]))
        flow.append(_table(
            _series_rows(data.get("avg_ticket_by_daypart"), "Daypart", money=True),
            [width * 0.62, width * 0.38],
            styles,
            right_cols={1},
        ))
        flow.append(_p(
            "No customer identity exists in the data; this page describes baskets, not people.",
            styles["note"],
        ))
        return flow

    if page == "Operations":
        flow.append(_p("Revenue per trading day by weekday", styles["section"]))
        flow.append(_table(
            _series_rows(data.get("weekday_per_trading_day"), "Weekday", money=True),
            [width * 0.62, width * 0.38],
            styles,
            right_cols={1},
        ))
        summary = data.get("daypart_summary")
        rows = [["Daypart", "Revenue", "Receipts", "Avg Ticket"]]
        if summary is not None and not summary.empty:
            for _, row in summary.iterrows():
                rows.append([
                    row["Daypart"],
                    format_money(row["Revenue"]),
                    f"{int(row['Receipts']):,}",
                    format_optional_money(row["Avg Ticket"]),
                ])
        else:
            rows.append([DASH, DASH, DASH, DASH])
        flow.append(_p("Daypart summary", styles["section"]))
        flow.append(_table(
            rows,
            [width * 0.30, width * 0.26, width * 0.20, width * 0.24],
            styles,
            right_cols={1, 2, 3},
        ))
        outside = data.get("outside_hours") or {"lines": 0, "revenue": 0.0}
        if outside.get("lines"):
            flow.append(_p(
                f"{int(outside['lines']):,} line(s) outside 08:00-22:00 excluded "
                f"from the hour chart ({format_money(outside['revenue'])}).",
                styles["note"],
            ))
        return flow

    if page == "Profitability":
        table = format_pnl_table(data.get("pnl_by_month"))
        rows = [list(table.columns)] + table.astype(str).values.tolist()
        if len(rows) == 1:
            rows.append([DASH] * len(table.columns))
        flow.append(_p("P&L by month", styles["section"]))
        flow.append(_table(
            rows,
            [width * 0.15, width * 0.18, width * 0.16, width * 0.19, width * 0.16, width * 0.16],
            styles,
            right_cols={1, 2, 3, 4, 5},
        ))
        caption = "Gated cells below 95.00% cost coverage render as \u2014."
        ctx_note = ""
        if m.get("Net Profit") is None and m.get("Gross Profit") is not None:
            ctx_note = " Net Profit is blank: Category, Payment, or Daypart filter active."
        flow.append(_p(caption + ctx_note, styles["note"]))
        return flow

    raise ValueError(f"Unknown dashboard page: {page}")


def _draw_page_chrome(canvas, doc, regular: str, bold: str, total_pages: int, restaurant_name: str) -> None:
    canvas.saveState()
    width, height = A4
    left = 16 * mm
    right = width - 16 * mm
    # top accent bar
    canvas.setFillColor(colors.HexColor("#E87500"))
    canvas.rect(0, height - 6 * mm, width, 6 * mm, stroke=0, fill=1)
    canvas.setFont(bold, 8)
    canvas.setFillColor(colors.white)
    canvas.drawString(left, height - 4.1 * mm, "SANDWICH")
    canvas.setFont(regular, 7.5)
    canvas.drawRightString(right, height - 4.1 * mm, f"{restaurant_name}  ?  Restaurant intelligence")

    # footer
    canvas.setStrokeColor(colors.HexColor("#E5E7EB"))
    canvas.setLineWidth(0.6)
    canvas.line(left, 13 * mm, right, 13 * mm)
    canvas.setFont(regular, 7)
    canvas.setFillColor(colors.HexColor("#5A6270"))
    canvas.drawString(left, 9 * mm, "Sandwich  ?  Confidential report")
    canvas.drawRightString(right, 9 * mm, f"Page {canvas.getPageNumber()} of {total_pages}")
    canvas.restoreState()


def build_report_pdf(
    df: pd.DataFrame,
    expenses_df: pd.DataFrame | None = None,
    ctx: FilterContext | None = None,
    restaurant_name: str = DEFAULT_RESTAURANT,
    generated_at: datetime | None = None,
    measures: dict[str, Any] | None = None,
    page_data: dict[str, dict[str, Any]] | None = None,
) -> bytes:
    """Build the six-page dashboard PDF and return the bytes.

    The function is pure with respect to the caller's data (no mutation) and
    renders everything into an in-memory buffer. Any exception propagates to
    the caller, which can show an error without touching loaded data.
    """
    when = generated_at or datetime.now()
    timestamp = when.strftime("%Y-%m-%d %H:%M:%S")
    m = measures if measures is not None else M.all_measures(df, expenses_df, ctx)
    snapshots = page_data
    if snapshots is None:
        snapshots = {
            page: build_page_data(page, df, expenses_df, ctx, measures=m)
            for page in PAGE_NAMES
        }
    regular, bold = _register_fonts()
    styles = _make_styles(regular, bold)
    filter_text = describe_filters(ctx)
    buffer = BytesIO()
    left = right = 16 * mm
    usable_width = A4[0] - left - right
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=left,
        rightMargin=right,
        topMargin=20 * mm,
        bottomMargin=18 * mm,
        title=f"Sandwich report - {restaurant_name}",
        author="Sandwich",
        subject=filter_text,
    )
    story: list[Any] = []
    for index, page in enumerate(PAGE_NAMES):
        data = snapshots[page]
        story.append(Spacer(1, 2 * mm))
        story.append(_p("SANDWICH REPORT", styles["brand"]))
        story.append(_p(page, styles["title"]))
        story.append(_p(f"Restaurant: {restaurant_name}", styles["meta"]))
        story.append(_p(f"Filters: {filter_text}", styles["meta"]))
        story.append(_p(f"Generated: {timestamp}", styles["meta"]))
        story.append(Spacer(1, 2 * mm))
        story.append(_p(PAGE_QUESTIONS[page], styles["question"]))
        story.append(_p("Headline numbers", styles["section"]))
        cards = page_kpi_cards(page, data, m, ctx)
        story.append(_kpi_table(cards, styles, usable_width))
        story.append(Spacer(1, 2 * mm))
        story.extend(_page_tables(page, data, m, styles, usable_width))
        if index < len(PAGE_NAMES) - 1:
            story.append(PageBreak())
    total_pages = len(PAGE_NAMES)
    doc.build(
        story,
        onFirstPage=lambda canvas, doc: _draw_page_chrome(canvas, doc, regular, bold, total_pages, restaurant_name),
        onLaterPages=lambda canvas, doc: _draw_page_chrome(canvas, doc, regular, bold, total_pages, restaurant_name),
    )
    return buffer.getvalue()
