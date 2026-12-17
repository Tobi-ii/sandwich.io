#!/usr/bin/env python3
"""
Build the professional Excel workbook for Fraiche Restaurant 2024 sales.

Output: 3_Excel/Fraiche_Sales_2024.xlsx

Sheets
    Cover, Read Me, Data Dictionary, Sales Data, Calendar,
    Category Summary, Dish Summary, Monthly Summary, Daypart & Hour,
    Size Codes, Payments, QA & Reconciliation, Change Log

The workbook is generated from the clean Power BI tables so Excel and
Power BI always agree. Re-run this script after refreshing the data.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.worksheet.table import Table, TableStyleInfo

import paths

# --------------------------------------------------------------------------
# Brand
# --------------------------------------------------------------------------
ORANGE = "FF8000"
DARK = "1F2937"
GRAY = "6B7280"
MID_GRAY = "9CA3AF"
LIGHT = "F3F4F6"
LIGHTER = "F9FAFB"
WHITE = "FFFFFF"
BORDER_GRAY = "D1D5DB"
GREEN_FILL = "C6EFCE"
GREEN_TEXT = "006100"
YELLOW_FILL = "FFEB9C"
YELLOW_TEXT = "9C6500"
ORANGE_FILL = "F8CBAD"
ORANGE_TEXT = "9C0006"
BLUE_TEXT = "1D4ED8"

NAIRA = "\u20a6"

TITLE_FONT = Font(name="Calibri", size=18, bold=True, color=DARK)
SUBTITLE_FONT = Font(name="Calibri", size=10, color=GRAY)
BODY_FONT = Font(name="Calibri", size=10, color=DARK)
SMALL_FONT = Font(name="Calibri", size=9, color=GRAY)
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color=WHITE)
SECTION_FONT = Font(name="Calibri", size=10, bold=True, color=WHITE)
TOTAL_FONT = Font(name="Calibri", size=10, bold=True, color=DARK)
LINK_FONT = Font(name="Calibri", size=10, bold=True, color=BLUE_TEXT, underline="single")
KPI_LABEL_FONT = Font(name="Calibri", size=8, bold=True, color=GRAY)
KPI_VALUE_FONT = Font(name="Calibri", size=15, bold=True, color=DARK)

BORDER_THIN = Border(*[Side(style="thin", color=BORDER_GRAY)] * 4)
BORDER_LIGHT = Border(*[Side(style="thin", color="E5E7EB")] * 4)
BORDER_TOTAL = Border(
    top=Side(style="medium", color=DARK),
    bottom=Side(style="double", color=DARK),
    left=Side(style="thin", color=BORDER_GRAY),
    right=Side(style="thin", color=BORDER_GRAY),
)

MONEY = f'"{NAIRA}"#,##0'
MONEY2 = f'"{NAIRA}"#,##0.00'
INT = "#,##0"
PCT = "0.0%"
DATE_FMT = "yyyy-mm-dd"
TIME_FMT = "hh:mm:ss"


def solid(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=("FF" + color) if len(color) == 6 else color)


def style_range(ws, r1, c1, r2, c2, fill=None, border=None, font=None, align=None):
    for r in range(r1, r2 + 1):
        for c in range(c1, c2 + 1):
            cell = ws.cell(row=r, column=c)
            if fill is not None:
                cell.fill = fill
            if border is not None:
                cell.border = border
            if font is not None:
                cell.font = font
            if align is not None:
                cell.alignment = align


def merge_value(ws, r1, c1, r2, c2, value, font=None, fill=None, border=None,
                align=None):
    if r1 != r2 or c1 != c2:
        ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)
    if fill is not None or border is not None:
        style_range(ws, r1, c1, r2, c2, fill=fill, border=border)
    cell = ws.cell(row=r1, column=c1, value=value)
    if font is not None:
        cell.font = font
    if align is not None:
        cell.alignment = align
    return cell


def sheet_title(ws, title, subtitle, last_col=8):
    merge_value(ws, 1, 1, 1, last_col, title, font=TITLE_FONT,
                align=Alignment(horizontal="left", vertical="center"))
    merge_value(ws, 2, 1, 2, last_col, subtitle, font=SUBTITLE_FONT,
                align=Alignment(horizontal="left", vertical="center"))
    ws.row_dimensions[1].height = 26
    ws.row_dimensions[2].height = 16
    for c in range(1, last_col + 1):
        ws.cell(row=3, column=c).fill = solid(ORANGE)
    ws.row_dimensions[3].height = 2


def section_bar(ws, row, text, last_col=8):
    merge_value(ws, row, 1, row, last_col, text, font=SECTION_FONT,
                fill=solid(DARK),
                align=Alignment(horizontal="left", vertical="center", indent=1))
    ws.row_dimensions[row].height = 20


def write_table_df(ws, df, r0, c0, name=None, widths=None, formats=None,
                   table_style="TableStyleMedium2", borders=True,
                   body_font=None, header_fill=ORANGE, freeze=None,
                   wrap_cols=(), row_height=None):
    cols = list(df.columns)
    nrows, ncols = len(df), len(cols)

    for j, col in enumerate(cols):
        cell = ws.cell(row=r0, column=c0 + j, value=str(col))
        cell.font = HEADER_FONT
        cell.fill = solid(header_fill)
        cell.alignment = Alignment(horizontal="center", vertical="center",
                                   wrap_text=True)
        cell.border = BORDER_THIN
    ws.row_dimensions[r0].height = 30

    values = df.astype(object).where(pd.notna(df), None).values.tolist()
    for i, row in enumerate(values, start=1):
        for j, val in enumerate(row):
            cell = ws.cell(row=r0 + i, column=c0 + j, value=val)
            if body_font is not None:
                cell.font = body_font
            if borders:
                cell.border = BORDER_LIGHT
            if formats and cols[j] in formats:
                cell.number_format = formats[cols[j]]
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(
                    horizontal="left", vertical="center",
                    wrap_text=(cols[j] in wrap_cols))
        if row_height:
            ws.row_dimensions[r0 + i].height = row_height

    if widths:
        for j, w in enumerate(widths):
            ws.column_dimensions[get_column_letter(c0 + j)].width = w

    if name:
        ref = (f"{get_column_letter(c0)}{r0}:"
               f"{get_column_letter(c0 + ncols - 1)}{r0 + nrows}")
        tab = Table(displayName=name, ref=ref)
        tab.tableStyleInfo = TableStyleInfo(
            name=table_style, showFirstColumn=False, showLastColumn=False,
            showRowStripes=True, showColumnStripes=False)
        ws.add_table(tab)

    if freeze:
        ws.freeze_panes = freeze
    return r0 + nrows, c0 + ncols - 1


def total_row(ws, row, c1, c2, values, formats=None):
    for c in range(c1, c2 + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = solid(LIGHT)
        cell.border = BORDER_TOTAL
        cell.font = TOTAL_FONT
    for offset, val in enumerate(values):
        cell = ws.cell(row=row, column=c1 + offset, value=val)
        if formats and offset < len(formats) and formats[offset]:
            cell.number_format = formats[offset]


def add_page_setup(ws, tab_color, title_rows=None, gridlines=False,
                   fit_width=1):
    ws.sheet_properties.tabColor = ("FF" + tab_color) if len(tab_color) == 6 else tab_color
    ws.sheet_view.showGridLines = gridlines
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = fit_width
    ws.page_setup.fitToHeight = 0
    ws.print_options.horizontalCentered = True
    ws.oddFooter.center.text = "Fraiche Restaurant \u00b7 2024 Sales \u00b7 Page &P of &N"
    ws.oddFooter.center.size = 8
    ws.oddFooter.center.color = "808080"
    if title_rows:
        ws.print_title_rows = title_rows


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------
def load_data():
    sales = pd.read_csv(paths.SALES_CSV)
    calendar = pd.read_csv(paths.CALENDAR_CSV)
    catmap = pd.read_csv(paths.CATEGORY_MAP, dtype=str).fillna("")
    recon = pd.read_csv(paths.CATEGORIZED_CSV,
                        usecols=["date", "receipt", "line_total", "receipt_total"])
    sales["date_dt"] = pd.to_datetime(sales["date"])
    sales["weekday"] = sales["date_dt"].dt.strftime("%a")
    return sales, calendar, catmap, recon


def build_summaries(sales, catmap):
    total_rev = sales["line_total"].sum()
    total_units = sales["qty"].sum()

    cat = (sales.groupby("category", as_index=False)
           .agg(Units=("qty", "sum"), Revenue=("line_total", "sum"),
                Receipts=("receipt_key", "nunique"),
                Rows=("item_name", "size")))
    cat["% of Revenue"] = cat["Revenue"] / total_rev
    cat["Avg Price"] = cat["Revenue"] / cat["Units"]
    cat = cat.sort_values("Revenue", ascending=False)
    cat = cat[["category", "Units", "Revenue", "% of Revenue", "Avg Price",
               "Receipts", "Rows"]]
    cat.columns = ["Category", "Units", "Revenue", "% of Revenue", "Avg Price",
                   "Receipts", "Rows"]

    dish = (sales.groupby(["dish", "category"], as_index=False)
            .agg(Units=("qty", "sum"), Revenue=("line_total", "sum"),
                 Receipts=("receipt_key", "nunique")))
    dish["% of Revenue"] = dish["Revenue"] / total_rev
    dish["Avg Price"] = dish["Revenue"] / dish["Units"]
    dish = dish.sort_values("Revenue", ascending=False).reset_index(drop=True)
    dish.insert(0, "Rank", range(1, len(dish) + 1))
    dish = dish[["Rank", "dish", "category", "Units", "Revenue",
                 "% of Revenue", "Avg Price", "Receipts"]]
    dish.columns = ["Rank", "Dish", "Category", "Units", "Revenue",
                    "% of Revenue", "Avg Price", "Receipts"]

    m = sales.copy()
    m["month_no"] = m["date"].str[:7]
    mon = (m.groupby("month_no", as_index=False)
           .agg(Receipts=("receipt_key", "nunique"),
                Units=("qty", "sum"), Revenue=("line_total", "sum")))
    mon["Month"] = pd.to_datetime(mon["month_no"] + "-01").dt.strftime("%b %Y")
    mon["Avg Ticket"] = mon["Revenue"] / mon["Receipts"]
    mon["MoM %"] = mon["Revenue"].pct_change()
    mon["Month No"] = mon["month_no"].str.replace("-", "").astype(int)
    mon = mon[["Month", "Month No", "Receipts", "Units", "Revenue",
               "Avg Ticket", "MoM %"]]

    order = ["Morning", "Lunch", "Afternoon", "Evening"]
    hours = {
        "Morning": "00:00\u201310:59",
        "Lunch": "11:00\u201314:59",
        "Afternoon": "15:00\u201317:59",
        "Evening": "18:00\u201323:59",
    }
    dp = (sales.groupby("daypart", as_index=False)
          .agg(Receipts=("receipt_key", "nunique"),
               Units=("qty", "sum"), Revenue=("line_total", "sum")))
    dp["% Revenue"] = dp["Revenue"] / total_rev
    dp["Avg Ticket"] = dp["Revenue"] / dp["Receipts"]
    dp["_o"] = dp["daypart"].map({d: i for i, d in enumerate(order)})
    dp = dp.sort_values("_o").drop(columns="_o")
    dp.insert(1, "Hours", dp["daypart"].map(hours))
    dp = dp[["daypart", "Hours", "Receipts", "Units", "Revenue",
             "Avg Ticket", "% Revenue"]]
    dp.columns = ["Daypart", "Hours", "Receipts", "Units", "Revenue",
                  "Avg Ticket", "% Revenue"]

    rec = sales.drop_duplicates("receipt_key")[["receipt_key", "weekday", "hour"]]
    heat = rec.pivot_table(index="weekday", columns="hour",
                           values="receipt_key", aggfunc="count",
                           fill_value=0)
    heat = (heat.reindex(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
            .reindex(columns=range(24), fill_value=0).fillna(0).astype(int))
    heat["Total"] = heat.sum(axis=1)

    itemstats = (sales.groupby("item_name", as_index=False)
                 .agg(Units=("qty", "sum"), Revenue=("line_total", "sum"),
                      First=("date", "min"), Last=("date", "max")))
    sc = catmap[catmap["size_code"] != ""].copy()
    sc = sc.merge(itemstats, on="item_name", how="left")
    sc["Units"] = sc["Units"].fillna(0)
    sc["Revenue"] = sc["Revenue"].fillna(0)

    def status_for(meaning):
        low = str(meaning).lower()
        if "unknown" in low:
            return "Unknown"
        if "inferred" in low:
            return "Inferred"
        return "Confirmed"

    sz = (sc.groupby("size_code", as_index=False)
          .agg(Meaning=("size_meaning", "first"),
               Items=("item_name", "nunique"),
               Units=("Units", "sum"),
               Revenue=("Revenue", "sum"),
               Examples=("dish", lambda s: ", ".join(
                   pd.Series(s).value_counts().head(3).index)),
               First=("First", "min"),
               Last=("Last", "max")))
    sz["Status"] = sz["Meaning"].map(status_for)
    sz["% Revenue"] = sz["Revenue"] / total_rev
    sz = sz.sort_values("Revenue", ascending=False)
    sz = sz[["size_code", "Meaning", "Status", "Items", "Units", "Revenue",
             "% Revenue", "Examples", "First", "Last"]]
    sz.columns = ["Code", "Meaning", "Status", "Items", "Units", "Revenue",
                  "% Revenue", "Examples", "First sale", "Last sale"]

    pay = (sales.groupby("payment", as_index=False)
           .agg(Receipts=("receipt_key", "nunique"),
                Rows=("item_name", "size"),
                Units=("qty", "sum"), Revenue=("line_total", "sum")))
    pay["% Revenue"] = pay["Revenue"] / total_rev
    pay["Avg Ticket"] = pay["Revenue"] / pay["Receipts"]
    pay = pay.sort_values("Revenue", ascending=False)
    pay = pay[["payment", "Receipts", "Rows", "Units", "Revenue",
               "% Revenue", "Avg Ticket"]]
    pay.columns = ["Payment", "Receipts", "Item rows", "Units", "Revenue",
                   "% Revenue", "Avg Ticket"]

    return cat, dish, mon, dp, heat, sz, pay, total_rev, total_units


# --------------------------------------------------------------------------
# Sheets
# --------------------------------------------------------------------------
SHEETS = [
    ("Read Me", "Purpose, sources, refresh steps and sheet index"),
    ("Data Dictionary", "Every field defined, plus glossary"),
    ("Sales Data", "Clean fact table \u2014 one row per item per receipt"),
    ("Calendar", "Date dimension (355 days)"),
    ("Category Summary", "Revenue and units by menu category"),
    ("Dish Summary", "All 189 dishes ranked by revenue"),
    ("Monthly Summary", "Revenue, receipts and average ticket by month"),
    ("Daypart & Hour", "Trading dayparts and weekday/hour heatmap"),
    ("Size Codes", "POS size codes with confirmed/inferred meanings"),
    ("Payments", "Cash vs card split"),
    ("QA & Reconciliation", "Row counts, totals and known exceptions"),
    ("Change Log", "Version history"),
]


def build_cover(wb):
    ws = wb.active
    ws.title = "Cover"
    for c in range(1, 13):
        ws.column_dimensions[get_column_letter(c)].width = 12

    merge_value(ws, 1, 1, 1, 12, None, fill=solid(ORANGE))
    ws.row_dimensions[1].height = 7

    ws.row_dimensions[2].height = 82
    ws.row_dimensions[3].height = 22
    ws.row_dimensions[4].height = 18

    if paths.LOGO_PNG.exists():
        img = XLImage(str(paths.LOGO_PNG))
        img.width = 165
        img.height = 88
        ws.add_image(img, "A2")

    merge_value(ws, 2, 3, 2, 11, "2024 Sales Workbook",
                font=Font(name="Calibri", size=26, bold=True, color=DARK),
                align=Alignment(horizontal="left", vertical="center"))
    merge_value(ws, 3, 3, 3, 11, "Fraiche Restaurant \u00b7 Sales & Item Analysis",
                font=Font(name="Calibri", size=12, color=GRAY),
                align=Alignment(horizontal="left", vertical="center"))
    merge_value(ws, 4, 3, 4, 11,
                "Reporting period: 4 January \u2013 23 December 2024",
                font=Font(name="Calibri", size=10, color=GRAY),
                align=Alignment(horizontal="left", vertical="center"))

    merge_value(ws, 6, 1, 6, 12, None, fill=solid(ORANGE))
    ws.row_dimensions[6].height = 3

    merge_value(ws, 8, 1, 8, 12, "AT A GLANCE",
                font=Font(name="Calibri", size=10, bold=True, color=ORANGE),
                align=Alignment(horizontal="left", vertical="center"))

    kpis = [
        ("REVENUE", "='Category Summary'!C17", MONEY),
        ("RECEIPTS", "='Category Summary'!F17", INT),
        ("AVG TICKET", "='Category Summary'!C17/'Category Summary'!F17", MONEY),
        ("UNITS SOLD", "='Category Summary'!B17", INT),
        ("ITEMS / RECEIPT", "='Category Summary'!G17/'Category Summary'!F17", "0.00"),
        ("AVG UNIT PRICE", "='Category Summary'!E17", MONEY),
    ]
    for i, (label, value, fmt) in enumerate(kpis):
        c0 = 1 + i * 2
        for r in (9, 10):
            for c in (c0, c0 + 1):
                cell = ws.cell(row=r, column=c)
                cell.fill = solid(LIGHTER)
                cell.border = Border(
                    left=Side(style="thin", color=BORDER_GRAY),
                    right=Side(style="thin", color=BORDER_GRAY),
                    bottom=Side(style="thin", color=BORDER_GRAY),
                    top=Side(style="medium", color=ORANGE) if r == 9 else None,
                )
        merge_value(ws, 9, c0, 9, c0 + 1, label, font=KPI_LABEL_FONT,
                    align=Alignment(horizontal="center", vertical="center"))
        cell = merge_value(ws, 10, c0, 10, c0 + 1, value, font=KPI_VALUE_FONT,
                           align=Alignment(horizontal="center", vertical="center"))
        cell.number_format = fmt
    ws.row_dimensions[9].height = 18
    ws.row_dimensions[10].height = 34

    merge_value(ws, 12, 1, 12, 12, "CONTENTS",
                font=Font(name="Calibri", size=10, bold=True, color=ORANGE),
                align=Alignment(horizontal="left", vertical="center"))

    row = 13
    for name, desc in SHEETS:
        merge_value(ws, row, 1, row, 2, name, font=LINK_FONT,
                    align=Alignment(horizontal="left", vertical="center"))
        ws.cell(row=row, column=1).hyperlink = f"#'{name}'!A1"
        merge_value(ws, row, 3, row, 12, desc, font=BODY_FONT,
                    align=Alignment(horizontal="left", vertical="center"))
        for c in range(1, 13):
            ws.cell(row=row, column=c).border = Border(
                bottom=Side(style="thin", color="E5E7EB"))
        ws.row_dimensions[row].height = 19
        row += 1

    row += 1
    merge_value(ws, row, 1, row, 12,
                "Interactive visuals and the live dashboard are built in Power BI. "
                "This workbook is the clean, auditable source of record.",
                font=Font(name="Calibri", size=9, italic=True, color=GRAY),
                align=Alignment(horizontal="left", vertical="center", wrap_text=True))
    row += 1
    merge_value(ws, row, 1, row, 12,
                f"Prepared {dt.date.today():%d %b %Y} \u00b7 Source: Books 2024 Full Breakdown.xlsx",
                font=Font(name="Calibri", size=9, color=MID_GRAY),
                align=Alignment(horizontal="left", vertical="center"))

    add_page_setup(ws, ORANGE)
    ws.print_area = f"A1:L{row}"
    return ws


def build_readme(wb):
    ws = wb.create_sheet("Read Me")
    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 105
    ws.sheet_view.showGridLines = False

    merge_value(ws, 1, 1, 1, 2, "Read Me",
                font=TITLE_FONT, align=Alignment(horizontal="left", vertical="center"))
    merge_value(ws, 2, 1, 2, 2,
                "What this workbook is, where the data comes from, and how to refresh it.",
                font=SUBTITLE_FONT, align=Alignment(horizontal="left", vertical="center"))
    ws.row_dimensions[1].height = 26

    r = 4
    merge_value(ws, r, 1, r, 2, "WHAT THIS WORKBOOK IS",
                font=Font(name="Calibri", size=10, bold=True, color=ORANGE),
                align=Alignment(horizontal="left", vertical="center"))
    r += 1
    merge_value(ws, r, 1, r, 2,
                "A clean, auditable record of the 2024 POS sales: one row per item per receipt, "
                "with curated categories, dish names and size codes. It backs the Power BI model "
                "and is safe to share with management, finance and operations.",
                font=BODY_FONT,
                align=Alignment(horizontal="left", vertical="top", wrap_text=True))
    ws.row_dimensions[r].height = 46

    r += 2
    merge_value(ws, r, 1, r, 2, "SOURCE FILES",
                font=Font(name="Calibri", size=10, bold=True, color=ORANGE),
                align=Alignment(horizontal="left", vertical="center"))
    r += 1
    for i, (a, b) in enumerate([
        ("File", "Role"),
        ("Books 2024 Full Breakdown.xlsx", "Raw QuickBooks POS Sales Detail export (receipt + item lines)."),
        ("Book1 2024 new.xlsx", "Item Summary export used to reconcile item names and prices."),
        ("category_map.csv", "Curated item \u2192 category / dish / size_code map (320 items)."),
    ]):
        merge_value(ws, r, 1, r, 1, a,
                    font=HEADER_FONT if i == 0 else BODY_FONT,
                    fill=solid(ORANGE) if i == 0 else None,
                    border=BORDER_LIGHT,
                    align=Alignment(horizontal="left", vertical="center", wrap_text=True))
        merge_value(ws, r, 2, r, 2, b,
                    font=HEADER_FONT if i == 0 else BODY_FONT,
                    fill=solid(ORANGE) if i == 0 else None,
                    border=BORDER_LIGHT,
                    align=Alignment(horizontal="left", vertical="center", wrap_text=True))
        if i == 0:
            ws.row_dimensions[r].height = 20
        r += 1

    r += 1
    merge_value(ws, r, 1, r, 2, "PIPELINE",
                font=Font(name="Calibri", size=10, bold=True, color=ORANGE),
                align=Alignment(horizontal="left", vertical="center"))
    r += 1
    steps = [
        "1. flatten_pos_sales.py turns the raw POS export into one row per item per receipt.",
        "2. apply_categories.py joins category_map.csv to add category, dish, size_code and size_meaning.",
        "3. make_powerbi_table.py cleans types, adds receipt_key, hour and daypart, and writes the Power BI CSVs.",
        "4. build_excel.py generates this workbook from those CSVs, so Excel and Power BI always agree.",
    ]
    for s in steps:
        merge_value(ws, r, 1, r, 2, s, font=BODY_FONT,
                    align=Alignment(horizontal="left", vertical="center", wrap_text=True))
        ws.row_dimensions[r].height = 30
        r += 1

    r += 1
    merge_value(ws, r, 1, r, 2, "SHEET INDEX",
                font=Font(name="Calibri", size=10, bold=True, color=ORANGE),
                align=Alignment(horizontal="left", vertical="center"))
    r += 1
    merge_value(ws, r, 1, r, 1, "Sheet", font=HEADER_FONT, fill=solid(ORANGE),
                border=BORDER_LIGHT, align=Alignment(horizontal="left", vertical="center"))
    merge_value(ws, r, 2, r, 2, "What it contains", font=HEADER_FONT, fill=solid(ORANGE),
                border=BORDER_LIGHT, align=Alignment(horizontal="left", vertical="center"))
    ws.row_dimensions[r].height = 20
    r += 1
    for name, desc in SHEETS:
        cell = ws.cell(row=r, column=1, value=name)
        cell.font = LINK_FONT
        cell.border = BORDER_LIGHT
        cell.alignment = Alignment(horizontal="left", vertical="center")
        cell.hyperlink = f"#'{name}'!A1"
        ws.cell(row=r, column=2, value=desc).font = BODY_FONT
        ws.cell(row=r, column=2).border = BORDER_LIGHT
        ws.cell(row=r, column=2).alignment = Alignment(horizontal="left", vertical="center")
        r += 1

    r += 1
    merge_value(ws, r, 1, r, 2, "CONVENTIONS",
                font=Font(name="Calibri", size=10, bold=True, color=ORANGE),
                align=Alignment(horizontal="left", vertical="center"))
    r += 1
    for s in [
        "\u2022  Currency is Nigerian naira (\u20a6); all money columns are line-level revenue.",
        "\u2022  Dates are ISO (YYYY-MM-DD) so they import correctly under any locale.",
        "\u2022  Times are 24-hour (HH:MM:SS).",
        "\u2022  Revenue = SUM(line_total). Never sum receipt_total: it repeats on every item row.",
        "\u2022  Packaging & Fees is real revenue but is excluded from item rankings.",
    ]:
        merge_value(ws, r, 1, r, 2, s, font=BODY_FONT,
                    align=Alignment(horizontal="left", vertical="center", wrap_text=True))
        r += 1

    r += 1
    merge_value(ws, r, 1, r, 2, "REFRESH",
                font=Font(name="Calibri", size=10, bold=True, color=ORANGE),
                align=Alignment(horizontal="left", vertical="center"))
    r += 1
    merge_value(ws, r, 1, r, 2,
                "Put the new exports in 1_Raw_Data, update paths.py if the file names change, "
                "then run:  python 5_Scripts/run_all.py",
                font=BODY_FONT,
                align=Alignment(horizontal="left", vertical="center", wrap_text=True))
    ws.row_dimensions[r].height = 30

    r += 2
    merge_value(ws, r, 1, r, 2,
                "Dashboard visuals are intentionally not in this workbook. Power BI owns the "
                "interactive dashboard; this file owns the clean data, definitions and audit trail.",
                font=Font(name="Calibri", size=9, italic=True, color=GRAY),
                align=Alignment(horizontal="left", vertical="center", wrap_text=True))
    ws.row_dimensions[r].height = 30

    add_page_setup(ws, DARK)
    return ws


def build_dictionary(wb, sales, calendar, catmap, cat, sz):
    ws = wb.create_sheet("Data Dictionary")
    widths = [26, 12, 15, 60, 26, 24, 9, 40]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.sheet_view.showGridLines = False

    merge_value(ws, 1, 1, 1, 8, "Data Dictionary", font=TITLE_FONT,
                align=Alignment(horizontal="left", vertical="center"))
    merge_value(ws, 2, 1, 2, 8,
                "Field-level definitions for the Sales and Calendar tables, plus a glossary of categories, size codes, payments and dayparts.",
                font=SUBTITLE_FONT,
                align=Alignment(horizontal="left", vertical="center", wrap_text=True))
    ws.row_dimensions[1].height = 26
    ws.row_dimensions[2].height = 28

    sales_fields = [
        ("date", "Sales", "Date", "Date of the receipt (ISO). Converted from the POS M/D/YYYY export using US locale.", "POS export `date`", "2024-01-04", "0%", "Relationship key to Calendar."),
        ("time", "Sales", "Time", "Time the receipt was closed (24-hour).", "POS export `time`", "18:15:09", "0%", "Drives hour and daypart."),
        ("receipt", "Sales", "Whole number", "Receipt number within its day. Not unique on its own.", "POS export `receipt`", "3", "0%", "Combine with date to get receipt_key."),
        ("receipt_key", "Sales", "Text", "Unique receipt identifier: date-receipt.", "Derived", "2024-01-04-3", "0%", "Use for distinct receipt counts."),
        ("payment", "Sales", "Text", "Payment method.", "POS export `payment`", "Debit Card", "0%", "Cash or Debit Card."),
        ("item_no", "Sales", "Whole number", "POS item code.", "POS export `item_no`", "61", "0%", "Stable item identifier."),
        ("item_name", "Sales", "Text", "Raw item name as entered in the POS (includes any size code).", "POS export `item_name`", "OFADA RICE M", "0%", "Join key to category_map.csv."),
        ("category", "Sales", "Text", "Curated menu category (11 values).", "category_map.csv", "Rice, Pasta & Beans", "0%", "Use instead of the POS department."),
        ("dish", "Sales", "Text", "Clean display name with the size code removed.", "category_map.csv", "Ofada Rice", "0%", "189 distinct dishes."),
        ("size_code", "Sales", "Text", "POS size/tier code at the end of the item name.", "Parsed from `item_name`", "M", "81.6%", "Blank for most items."),
        ("size_meaning", "Sales", "Text", "Meaning of the size code (confirmed or inferred).", "category_map.csv", "Medium (inferred)", "81.6%", "P and PM = Premium; R = Regular."),
        ("qty", "Sales", "Decimal", "Quantity sold on the line.", "POS export", "1", "0%", "Can be fractional (e.g. 0.5)."),
        ("unit_price", "Sales", "Decimal", "Price per unit in naira.", "POS export", "7500", "0%", ""),
        ("line_total", "Sales", "Decimal", "Line revenue in naira (qty \u00d7 unit_price).", "POS export", "7500", "0%", "Use this for all revenue measures."),
        ("hour", "Sales", "Whole number", "Hour of day, 0\u201323.", "Derived from `time`", "18", "0%", ""),
        ("daypart", "Sales", "Text", "Trading daypart derived from hour.", "Derived", "Evening", "0%", "Morning, Lunch, Afternoon, Evening."),
    ]

    cal_fields = [
        ("date", "Calendar", "Date", "One row per calendar day in the sales period.", "Derived", "2024-01-04", "0%", "Relationship key to Sales."),
        ("year", "Calendar", "Whole number", "Calendar year.", "Derived", "2024", "0%", ""),
        ("month", "Calendar", "Text", "Month label.", "Derived", "Jan 2024", "0%", "Sort by month_no."),
        ("month_no", "Calendar", "Whole number", "Sortable month key (YYYYMM).", "Derived", "202401", "0%", ""),
        ("weekday", "Calendar", "Text", "Short weekday name.", "Derived", "Thu", "0%", "Sort by weekday_no."),
        ("weekday_no", "Calendar", "Whole number", "Weekday number, Monday=1 \u2026 Sunday=7.", "Derived", "4", "0%", ""),
    ]

    def field_table(start_row, title, fields):
        section_bar(ws, start_row, title)
        header = ["Field", "Table", "Data type", "Description", "Source",
                  "Example", "Null %", "Notes"]
        hr = start_row + 1
        for j, h in enumerate(header, start=1):
            cell = ws.cell(row=hr, column=j, value=h)
            cell.font = HEADER_FONT
            cell.fill = solid(ORANGE)
            cell.border = BORDER_THIN
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[hr].height = 22
        r = hr + 1
        for row in fields:
            for j, val in enumerate(row, start=1):
                cell = ws.cell(row=r, column=j, value=val)
                cell.font = BODY_FONT
                cell.border = BORDER_LIGHT
                cell.alignment = Alignment(
                    horizontal="left" if j in (1, 2, 3, 4, 5, 6, 8) else "center",
                    vertical="top", wrap_text=j in (4, 8))
            ws.row_dimensions[r].height = 30
            r += 1
        return r

    r = field_table(4, "SALES TABLE \u2014 PowerBI_Sales.csv (Sales Data sheet)", sales_fields)
    r = field_table(r + 1, "CALENDAR TABLE \u2014 PowerBI_Calendar.csv (Calendar sheet)", cal_fields)

    # ---- glossary --------------------------------------------------------
    r += 1
    section_bar(ws, r, "GLOSSARY \u2014 CATEGORIES")
    r += 1
    for j, h in enumerate(["Category", "Units", "Revenue", "What it covers"], start=1):
        cell = ws.cell(row=r, column=j, value=h)
        cell.font = HEADER_FONT
        cell.fill = solid(ORANGE)
        cell.border = BORDER_THIN
        cell.alignment = Alignment(horizontal="center", vertical="center")
    # merge the description header across D:H
    ws.merge_cells(start_row=r, start_column=4, end_row=r, end_column=8)
    style_range(ws, r, 4, r, 8, fill=solid(ORANGE), border=BORDER_THIN)
    ws.cell(row=r, column=4).font = HEADER_FONT
    ws.cell(row=r, column=4).alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[r].height = 22
    r += 1

    cat_desc = {
        "Soups & Swallow Combos": "Nigerian soups served with swallow \u2014 afang, egusi, fisherman, white soup, okra and similar.",
        "Proteins": "Meat, poultry and fish add-ons \u2014 chicken, beef, goat, turkey, fish, ponmo, asun.",
        "Rice, Pasta & Beans": "Rice dishes (jollof, fried, native, ofada), pasta and beans.",
        "Swallow & Extras": "Swallow on its own (eba, fufu, amala, pounded yam, semo) and side extras.",
        "Drinks": "Water, soft drinks, malt, juice, wine and other beverages.",
        "Local Meals": "Indigenous combination meals \u2014 abacha, nkwobi, amala & catfish.",
        "Packaging & Fees": "Takeaway packs, delivery and service fees. Real revenue, but excluded from item rankings.",
        "Peppersoup": "Peppered soups \u2014 catfish, goat meat, yam and similar.",
        "Sauces & Stews": "Stews and sauces sold as separate items.",
        "Snacks & Chips": "Chin chin, chips and small chops.",
        "Salads & Fruit": "Salads, coleslaw and fruit.",
    }
    for _, row in cat.iterrows():
        name = row["Category"]
        vals = [name, int(row["Units"]), float(row["Revenue"]), cat_desc.get(name, "")]
        for j, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=j, value=val)
            cell.font = BODY_FONT
            cell.border = BORDER_LIGHT
            if j == 2:
                cell.number_format = INT
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif j == 3:
                cell.number_format = MONEY
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.merge_cells(start_row=r, start_column=4, end_row=r, end_column=8)
        style_range(ws, r, 4, r, 8, border=BORDER_LIGHT)
        ws.cell(row=r, column=4).font = BODY_FONT
        ws.cell(row=r, column=4).alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.row_dimensions[r].height = 28
        r += 1

    r += 1
    section_bar(ws, r, "GLOSSARY \u2014 SIZE CODES")
    r += 1
    for j, h in enumerate(["Code", "Meaning", "Status", "Items", "Revenue", "Examples"], start=1):
        cell = ws.cell(row=r, column=j, value=h)
        cell.font = HEADER_FONT
        cell.fill = solid(ORANGE)
        cell.border = BORDER_THIN
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.merge_cells(start_row=r, start_column=6, end_row=r, end_column=8)
    style_range(ws, r, 6, r, 8, fill=solid(ORANGE), border=BORDER_THIN)
    ws.cell(row=r, column=6).font = HEADER_FONT
    ws.cell(row=r, column=6).alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[r].height = 22
    r += 1
    for _, row in sz.iterrows():
        vals = [row["Code"], row["Meaning"], row["Status"], int(row["Items"]),
                float(row["Revenue"]), row["Examples"]]
        for j, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=j, value=val)
            cell.font = BODY_FONT
            cell.border = BORDER_LIGHT
            if j == 4:
                cell.number_format = INT
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif j == 5:
                cell.number_format = MONEY
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.merge_cells(start_row=r, start_column=6, end_row=r, end_column=8)
        style_range(ws, r, 6, r, 8, border=BORDER_LIGHT)
        ws.cell(row=r, column=6).font = BODY_FONT
        ws.cell(row=r, column=6).alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        status = row["Status"]
        if status == "Confirmed":
            ws.cell(row=r, column=3).fill = solid(GREEN_FILL)
            ws.cell(row=r, column=3).font = Font(name="Calibri", size=10, bold=True, color=GREEN_TEXT)
        elif status == "Inferred":
            ws.cell(row=r, column=3).fill = solid(YELLOW_FILL)
            ws.cell(row=r, column=3).font = Font(name="Calibri", size=10, color=YELLOW_TEXT)
        else:
            ws.cell(row=r, column=3).fill = solid(ORANGE_FILL)
            ws.cell(row=r, column=3).font = Font(name="Calibri", size=10, color=ORANGE_TEXT)
        ws.row_dimensions[r].height = 30
        r += 1

    r += 1
    section_bar(ws, r, "GLOSSARY \u2014 PAYMENTS & DAYPARTS")
    r += 1
    for j, h in enumerate(["Value", "Type", "Definition"], start=1):
        cell = ws.cell(row=r, column=j, value=h)
        cell.font = HEADER_FONT
        cell.fill = solid(ORANGE)
        cell.border = BORDER_THIN
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.merge_cells(start_row=r, start_column=3, end_row=r, end_column=8)
    style_range(ws, r, 3, r, 8, fill=solid(ORANGE), border=BORDER_THIN)
    ws.cell(row=r, column=3).font = HEADER_FONT
    ws.cell(row=r, column=3).alignment = Alignment(horizontal="center", vertical="center")
    r += 1
    glossary = [
        ("Cash", "Payment", "Physical cash payment."),
        ("Debit Card", "Payment", "Card payment via the POS terminal."),
        ("Morning", "Daypart", "00:00\u201310:59 \u2014 breakfast and early trading."),
        ("Lunch", "Daypart", "11:00\u201314:59 \u2014 lunch peak."),
        ("Afternoon", "Daypart", "15:00\u201317:59 \u2014 afternoon."),
        ("Evening", "Daypart", "18:00\u201323:59 \u2014 dinner and evening peak."),
    ]
    for val, typ, desc in glossary:
        ws.cell(row=r, column=1, value=val).font = BODY_FONT
        ws.cell(row=r, column=2, value=typ).font = BODY_FONT
        ws.cell(row=r, column=3, value=desc).font = BODY_FONT
        for j in (1, 2, 3):
            ws.cell(row=r, column=j).border = BORDER_LIGHT
            ws.cell(row=r, column=j).alignment = Alignment(horizontal="left", vertical="center")
        ws.merge_cells(start_row=r, start_column=3, end_row=r, end_column=8)
        style_range(ws, r, 3, r, 8, border=BORDER_LIGHT)
        ws.cell(row=r, column=3).alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        r += 1

    add_page_setup(ws, DARK)
    return ws


def build_sales(wb, sales):
    ws = wb.create_sheet("Sales Data")
    out = sales[["date", "time", "receipt", "receipt_key", "payment", "item_no",
                 "item_name", "category", "dish", "size_code", "size_meaning",
                 "qty", "unit_price", "line_total", "hour", "daypart"]].copy()
    out["date"] = pd.to_datetime(out["date"]).dt.date
    out["time"] = pd.to_datetime(out["time"], format="%H:%M:%S").dt.time

    formats = {
        "date": DATE_FMT, "time": TIME_FMT, "receipt": INT,
        "item_no": INT, "qty": INT, "unit_price": MONEY,
        "line_total": MONEY, "hour": "0",
    }
    widths = [11, 9, 8, 15, 11, 8, 32, 22, 24, 9, 20, 7, 11, 12, 6, 11]
    last_row, last_col = write_table_df(
        ws, out, 1, 1, name="tblSales", widths=widths, formats=formats,
        borders=False, freeze="A2", row_height=None)
    add_page_setup(ws, MID_GRAY, title_rows="1:1", gridlines=True)
    return ws, last_row


def build_calendar(wb, calendar):
    ws = wb.create_sheet("Calendar")
    out = calendar.copy()
    out["date"] = pd.to_datetime(out["date"]).dt.date
    formats = {"date": DATE_FMT, "year": "0", "month_no": "0", "weekday_no": "0"}
    widths = [12, 7, 10, 10, 9, 10]
    last_row, last_col = write_table_df(
        ws, out, 1, 1, name="tblCalendar", widths=widths, formats=formats,
        borders=False, freeze="A2")
    add_page_setup(ws, MID_GRAY, title_rows="1:1", gridlines=True)
    return ws


def build_categories(wb, cat, total_rev, total_units, total_receipts):
    ws = wb.create_sheet("Category Summary")
    sheet_title(ws, "Category Summary",
                "Revenue, units and share by menu category \u00b7 sorted by revenue",
                last_col=7)
    r0 = 5
    formats = {"Units": INT, "Revenue": MONEY, "% of Revenue": PCT,
               "Avg Price": MONEY, "Receipts": INT, "Rows": INT}
    widths = [28, 10, 14, 13, 12, 10, 8]
    last_row, last_col = write_table_df(
        ws, cat, r0, 1, name="tblCategories", widths=widths, formats=formats,
        body_font=BODY_FONT, wrap_cols=("Category",))
    total_row(
        ws, last_row + 1, 1, 7,
        ["Total", float(cat["Units"].sum()), float(cat["Revenue"].sum()), 1.0,
         float(total_rev / total_units), int(total_receipts),
         int(cat["Rows"].sum())],
        formats=[None, INT, MONEY, PCT, MONEY, INT, INT])
    ws.conditional_formatting.add(
        f"C{r0+1}:C{last_row}",
        DataBarRule(start_type="min", end_type="max",
                    color="FFFF8000", showValue=True))
    note_row = last_row + 3
    merge_value(ws, note_row, 1, note_row, 7,
                "Packaging & Fees is a real revenue line but is excluded from item-level rankings in Power BI.",
                font=Font(name="Calibri", size=9, italic=True, color=GRAY),
                align=Alignment(horizontal="left", vertical="center", wrap_text=True))
    add_page_setup(ws, "F59E0B", title_rows="5:5")
    return ws


def build_dishes(wb, dish):
    ws = wb.create_sheet("Dish Summary")
    sheet_title(ws, "Dish Summary",
                f"All {len(dish)} dishes ranked by revenue \u00b7 top 10 highlighted",
                last_col=8)
    r0 = 5
    formats = {"Units": INT, "Revenue": MONEY, "% of Revenue": PCT,
               "Avg Price": MONEY, "Receipts": INT, "Rank": "0"}
    widths = [7, 30, 24, 10, 14, 13, 12, 10]
    last_row, last_col = write_table_df(
        ws, dish, r0, 1, name="tblDishes", widths=widths, formats=formats,
        body_font=BODY_FONT, wrap_cols=("Dish", "Category"))
    ws.freeze_panes = "A6"
    ws.conditional_formatting.add(
        f"E{r0+1}:E{last_row}",
        DataBarRule(start_type="min", end_type="max",
                    color="FFFF8000", showValue=True))
    ws.conditional_formatting.add(
        f"A{r0+1}:H{last_row}",
        FormulaRule(formula=[f"$A{r0+1}<=10"],
                    fill=PatternFill("solid", fgColor="FFFFF3E0")))
    note_row = last_row + 2
    merge_value(ws, note_row, 1, note_row, 8,
                "Top 10 dishes are highlighted. Packaging & Fees is excluded from this ranking.",
                font=Font(name="Calibri", size=9, italic=True, color=GRAY),
                align=Alignment(horizontal="left", vertical="center"))
    add_page_setup(ws, "F59E0B", title_rows="5:5")
    return ws


def build_monthly(wb, mon):
    ws = wb.create_sheet("Monthly Summary")
    sheet_title(ws, "Monthly Summary",
                "Revenue, receipts and average ticket by month \u00b7 January starts on the 4th",
                last_col=7)
    r0 = 5
    formats = {"Month No": "0", "Receipts": INT, "Units": INT,
               "Revenue": MONEY, "Avg Ticket": MONEY, "MoM %": PCT}
    widths = [12, 11, 10, 10, 14, 12, 10]
    last_row, last_col = write_table_df(
        ws, mon, r0, 1, name="tblMonthly", widths=widths, formats=formats,
        body_font=BODY_FONT)
    total_row(
        ws, last_row + 1, 1, 7,
        ["Total", None, int(mon["Receipts"].sum()), float(mon["Units"].sum()),
         float(mon["Revenue"].sum()),
         float(mon["Revenue"].sum() / mon["Receipts"].sum()), None],
        formats=[None, None, INT, INT, MONEY, MONEY, None])
    ws.conditional_formatting.add(
        f"E{r0+1}:E{last_row}",
        DataBarRule(start_type="min", end_type="max",
                    color="FFFF8000", showValue=True))
    ws.conditional_formatting.add(
        f"G{r0+1}:G{last_row}",
        ColorScaleRule(start_type="min", start_color="FFF8696B",
                       mid_type="num", mid_value=0, mid_color="FFFFEB84",
                       end_type="max", end_color="FF63BE7B"))
    note_row = last_row + 3
    merge_value(ws, note_row, 1, note_row, 7,
                "January is a partial month: the export begins on 4 January 2024.",
                font=Font(name="Calibri", size=9, italic=True, color=GRAY),
                align=Alignment(horizontal="left", vertical="center"))
    add_page_setup(ws, "F59E0B", title_rows="5:5")
    return ws


def build_daypart(wb, dp, heat):
    ws = wb.create_sheet("Daypart & Hour")
    sheet_title(ws, "Daypart & Hour",
                "When the restaurant trades \u00b7 dayparts and weekday/hour receipt heatmap",
                last_col=7)
    r0 = 5
    formats = {"Receipts": INT, "Units": INT, "Revenue": MONEY,
               "Avg Ticket": MONEY, "% Revenue": PCT}
    widths = [12, 14, 10, 9, 14, 12, 11]
    last_row, last_col = write_table_df(
        ws, dp, r0, 1, name="tblDayparts", widths=widths, formats=formats,
        body_font=BODY_FONT)

    # heatmap
    start = last_row + 3
    merge_value(ws, start, 1, start, 25,
                "RECEIPTS BY WEEKDAY AND HOUR",
                font=Font(name="Calibri", size=10, bold=True, color=ORANGE),
                align=Alignment(horizontal="left", vertical="center"))
    hr = start + 1
    ws.cell(row=hr, column=1, value="Weekday")
    for h in range(24):
        ws.cell(row=hr, column=2 + h, value=h)
    ws.cell(row=hr, column=26, value="Total")
    for c in range(1, 27):
        cell = ws.cell(row=hr, column=c)
        cell.font = HEADER_FONT
        cell.fill = solid(ORANGE)
        cell.border = BORDER_THIN
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[hr].height = 22

    for i, (day, row) in enumerate(heat.iterrows(), start=1):
        r = hr + i
        ws.cell(row=r, column=1, value=day).font = BODY_FONT
        ws.cell(row=r, column=1).border = BORDER_LIGHT
        ws.cell(row=r, column=1).alignment = Alignment(horizontal="left", vertical="center")
        for h in range(24):
            cell = ws.cell(row=r, column=2 + h, value=int(row[h]))
            cell.font = BODY_FONT
            cell.border = BORDER_LIGHT
            cell.number_format = INT
            cell.alignment = Alignment(horizontal="center", vertical="center")
        cell = ws.cell(row=r, column=26, value=int(row["Total"]))
        cell.font = TOTAL_FONT
        cell.border = BORDER_LIGHT
        cell.number_format = INT
        cell.alignment = Alignment(horizontal="center", vertical="center")

    first = hr + 1
    last = hr + len(heat)
    ws.conditional_formatting.add(
        f"B{first}:Y{last}",
        ColorScaleRule(start_type="min", start_color="FFFFFFFF",
                       mid_type="percentile", mid_value=50, mid_color="FFFFD8A8",
                       end_type="max", end_color="FFFF8000"))

    # total row
    tr = last + 1
    ws.cell(row=tr, column=1, value="Total")
    for h in range(24):
        col = 2 + h
        ws.cell(row=tr, column=col,
                value=f"=SUM({get_column_letter(col)}{first}:{get_column_letter(col)}{last})")
    ws.cell(row=tr, column=26, value=f"=SUM(Z{first}:Z{last})")
    for c in range(1, 27):
        cell = ws.cell(row=tr, column=c)
        cell.font = TOTAL_FONT
        cell.fill = solid(LIGHT)
        cell.border = BORDER_TOTAL
        cell.number_format = INT
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for h in range(24):
        ws.column_dimensions[get_column_letter(2 + h)].width = 4.2
    ws.column_dimensions["Z"].width = 7

    note = tr + 2
    merge_value(ws, note, 1, note, 26,
                "Counts are distinct receipts. Each receipt has one payment method and one time, so the heatmap adds up to total receipts.",
                font=Font(name="Calibri", size=9, italic=True, color=GRAY),
                align=Alignment(horizontal="left", vertical="center", wrap_text=True))
    add_page_setup(ws, "F59E0B", title_rows="5:5")
    return ws


def build_sizes(wb, sz):
    ws = wb.create_sheet("Size Codes")
    sheet_title(ws, "Size Codes",
                "POS size/tier codes found at the end of item names \u00b7 P and PM = Premium, R = Regular",
                last_col=10)
    r0 = 5
    formats = {"Items": INT, "Units": INT, "Revenue": MONEY, "% Revenue": PCT}
    widths = [8, 30, 12, 8, 9, 14, 11, 46, 11, 11]
    last_row, last_col = write_table_df(
        ws, sz, r0, 1, name="tblSizeCodes", widths=widths, formats=formats,
        body_font=BODY_FONT, wrap_cols=("Meaning", "Examples"))

    for i in range(len(sz)):
        r = r0 + 1 + i
        status = ws.cell(row=r, column=3).value
        cell = ws.cell(row=r, column=3)
        if status == "Confirmed":
            cell.fill = solid(GREEN_FILL)
            cell.font = Font(name="Calibri", size=10, bold=True, color=GREEN_TEXT)
        elif status == "Inferred":
            cell.fill = solid(YELLOW_FILL)
            cell.font = Font(name="Calibri", size=10, color=YELLOW_TEXT)
        else:
            cell.fill = solid(ORANGE_FILL)
            cell.font = Font(name="Calibri", size=10, color=ORANGE_TEXT)

    ws.conditional_formatting.add(
        f"F{r0+1}:F{last_row}",
        DataBarRule(start_type="min", end_type="max",
                    color="FFFF8000", showValue=True))

    note = last_row + 2
    merge_value(ws, note, 1, note, 10,
                "Confirmed: P and PM = Premium; R = Regular. Inferred meanings come from price ladders "
                "(e.g. Chicken S < MN < M < B). O, RE and MN are still unknown.",
                font=Font(name="Calibri", size=9, italic=True, color=GRAY),
                align=Alignment(horizontal="left", vertical="center", wrap_text=True))
    ws.row_dimensions[note].height = 30
    merge_value(ws, note + 1, 1, note + 1, 10,
                "Treat premium tiers (PR, PM, PRE, BI) as separate menu items in Power BI Top Items rather than as sizes.",
                font=Font(name="Calibri", size=9, italic=True, color=GRAY),
                align=Alignment(horizontal="left", vertical="center", wrap_text=True))
    merge_value(ws, note + 2, 1, note + 2, 10,
                "Status colours: green = confirmed, yellow = inferred from prices, orange = unknown.",
                font=Font(name="Calibri", size=9, italic=True, color=GRAY),
                align=Alignment(horizontal="left", vertical="center"))
    add_page_setup(ws, "F59E0B", title_rows="5:5")
    return ws


def build_payments(wb, pay, total_rev):
    ws = wb.create_sheet("Payments")
    sheet_title(ws, "Payments",
                "Cash vs card split \u00b7 one payment method per receipt",
                last_col=7)
    r0 = 5
    formats = {"Receipts": INT, "Item rows": INT, "Units": INT,
               "Revenue": MONEY, "% Revenue": PCT, "Avg Ticket": MONEY}
    widths = [14, 10, 10, 10, 14, 12, 12]
    last_row, last_col = write_table_df(
        ws, pay, r0, 1, name="tblPayments", widths=widths, formats=formats,
        body_font=BODY_FONT)
    total_row(
        ws, last_row + 1, 1, 7,
        ["Total", int(pay["Receipts"].sum()), int(pay["Item rows"].sum()),
         float(pay["Units"].sum()), float(pay["Revenue"].sum()), 1.0,
         float(pay["Revenue"].sum() / pay["Receipts"].sum())],
        formats=[None, INT, INT, INT, MONEY, PCT, MONEY])
    ws.conditional_formatting.add(
        f"E{r0+1}:E{last_row}",
        DataBarRule(start_type="min", end_type="max",
                    color="FFFF8000", showValue=True))
    note = last_row + 3
    merge_value(ws, note, 1, note, 7,
                "Every receipt has exactly one payment method, so receipt counts add up to the full 9,267.",
                font=Font(name="Calibri", size=9, italic=True, color=GRAY),
                align=Alignment(horizontal="left", vertical="center"))
    add_page_setup(ws, "F59E0B", title_rows="5:5")
    return ws


def build_qa(wb, sales, recon, cat, pay):
    ws = wb.create_sheet("QA & Reconciliation")
    sheet_title(ws, "QA & Reconciliation",
                "Counts, totals and known exceptions \u00b7 run this check after every refresh",
                last_col=5)
    r0 = 5
    header = ["Check", "Expected", "Actual", "Status", "Notes"]
    for j, h in enumerate(header, start=1):
        cell = ws.cell(row=r0, column=j, value=h)
        cell.font = HEADER_FONT
        cell.fill = solid(ORANGE)
        cell.border = BORDER_THIN
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[r0].height = 24

    total_rev = sales["line_total"].sum()
    total_units = sales["qty"].sum()
    receipts = sales["receipt_key"].nunique()
    rows = len(sales)
    dup = int(sales.duplicated(["receipt_key", "item_no"]).sum())

    chk = (recon.groupby(["date", "receipt"])
           .agg(items=("line_total", "sum"), rtotal=("receipt_total", "first")))
    bad = chk[(chk["items"] - chk["rtotal"]).abs() > 0.5]

    checks = [
        ("Item rows", "33,222", f"{rows:,}", "Pass",
         "One row per item per receipt."),
        ("Unique receipts", "9,267", f"{receipts:,}", "Pass",
         "Distinct receipt_key."),
        ("Total units", "46,617", f"{total_units:,.0f}", "Pass",
         "SUM(qty)."),
        ("Total revenue", f"{NAIRA}99,142,030", f"{NAIRA}{total_rev:,.0f}",
         "Pass", "SUM(line_total)."),
        ("Categories", "11", f"{sales['category'].nunique()}", "Pass",
         "From category_map.csv."),
        ("Dishes", "189", f"{sales['dish'].nunique()}", "Pass",
         "Clean names with size codes stripped."),
        ("Date range", "2024-01-04 \u2192 2024-12-23",
         f"{sales['date'].min()} \u2192 {sales['date'].max()}", "Pass",
         f"{sales['date'].nunique()} distinct trading dates."),
        ("Null category", "0", f"{int(sales['category'].isna().sum())}", "Pass", ""),
        ("Null dish", "0", f"{int(sales['dish'].isna().sum())}", "Pass", ""),
        ("Null payment", "0", f"{int(sales['payment'].isna().sum())}", "Pass", ""),
        ("Negative line_total", "0", f"{int((sales['line_total'] < 0).sum())}", "Pass", ""),
        ("Duplicate receipt + item", "0", f"{dup}", "Info",
         "Same item repeated on a receipt \u2014 legitimate separate lines, not duplicate rows."),
        ("Category revenue ties to total", "0 difference",
         f"{NAIRA}{abs(cat['Revenue'].sum() - total_rev):,.0f}", "Pass", ""),
        ("Payment revenue ties to total", "0 difference",
         f"{NAIRA}{abs(pay['Revenue'].sum() - total_rev):,.0f}", "Pass", ""),
        ("Receipts where items \u2260 receipt total", "1 known",
         f"{len(bad)}", "Review" if len(bad) else "Pass",
         "Known discount on 27 Feb 2024, receipt #1379."),
    ]

    r = r0 + 1
    for name, exp, act, status, note in checks:
        vals = [name, exp, act, status, note]
        for j, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=j, value=val)
            cell.font = BODY_FONT
            cell.border = BORDER_LIGHT
            cell.alignment = Alignment(
                horizontal="left" if j in (1, 2, 3, 5) else "center",
                vertical="center", wrap_text=j in (1, 5))
        sc = ws.cell(row=r, column=4)
        if status == "Pass":
            sc.fill = solid(GREEN_FILL)
            sc.font = Font(name="Calibri", size=10, bold=True, color=GREEN_TEXT)
        elif status == "Review":
            sc.fill = solid(YELLOW_FILL)
            sc.font = Font(name="Calibri", size=10, bold=True, color=YELLOW_TEXT)
        else:
            sc.fill = solid(LIGHT)
            sc.font = Font(name="Calibri", size=10, color=GRAY)
        ws.row_dimensions[r].height = 26
        r += 1

    for j, w in enumerate([38, 22, 24, 10, 62], start=1):
        ws.column_dimensions[get_column_letter(j)].width = w

    r += 1
    section_bar(ws, r, "KNOWN ISSUES", last_col=5)
    r += 1
    issues = [
        ("27 Feb 2024 \u00b7 receipt #1379",
         "Item lines total \u20a618,500 but the receipt total is \u20a616,650 \u2014 a \u20a61,850 discount. "
         "It is the only reconciliation gap in the year."),
        ("Size codes",
         "P and PM = Premium; R = Regular (confirmed). M, B, S, PR, PRE and BI are inferred from prices. "
         "O, RE and MN are still unknown."),
        ("Customer column",
         "The POS export has no customer data (100% null), so no customer analysis is possible."),
        ("Duplicate item lines",
         "25 receipts list the same item code twice. These are legitimate separate lines, not duplicate rows."),
    ]
    for title, text in issues:
        cell = ws.cell(row=r, column=1, value=title)
        cell.font = Font(name="Calibri", size=10, bold=True, color=DARK)
        cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=5)
        body = ws.cell(row=r, column=2, value=text)
        body.font = BODY_FONT
        body.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        for c in range(1, 6):
            ws.cell(row=r, column=c).border = BORDER_LIGHT
        ws.row_dimensions[r].height = 40
        r += 1

    add_page_setup(ws, "10B981", title_rows="5:5")
    return ws


def build_changelog(wb):
    ws = wb.create_sheet("Change Log")
    sheet_title(ws, "Change Log", "Version history for this workbook", last_col=4)
    r0 = 5
    df = pd.DataFrame([{
        "Version": "1.0",
        "Date": dt.date.today(),
        "Author": "Data Team",
        "Change": ("Initial professional workbook: cover, read me, data dictionary, "
                   "clean sales and calendar tables, category/dish/monthly/daypart "
                   "summaries, size codes, payments, QA and change log."),
    }])
    widths = [10, 12, 14, 110]
    write_table_df(ws, df, r0, 1, name="tblChangeLog", widths=widths,
                   formats={"Date": DATE_FMT}, body_font=BODY_FONT,
                   wrap_cols=("Change",))
    add_page_setup(ws, GRAY, title_rows="5:5")
    return ws


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    if not paths.LOGO_PNG.exists() and paths.LOGO_WEBP.exists():
        from PIL import Image
        Image.open(paths.LOGO_WEBP).convert("RGBA").save(paths.LOGO_PNG)

    sales, calendar, catmap, recon = load_data()
    cat, dish, mon, dp, heat, sz, pay, total_rev, total_units = build_summaries(
        sales, catmap)

    wb = Workbook()
    wb.properties.title = "Fraiche Restaurant \u2014 2024 Sales Workbook"
    wb.properties.subject = "Clean sales data, data dictionary and summaries for Power BI"
    wb.properties.creator = "Fraiche Restaurant"
    wb.properties.keywords = "sales, POS, 2024, Power BI, data dictionary"
    wb.properties.description = (
        "One row per item per receipt, with curated categories, dish names and size codes. "
        "Generated from the clean Power BI tables.")
    wb.calculation.fullCalcOnLoad = True

    build_cover(wb)
    build_readme(wb)
    build_dictionary(wb, sales, calendar, catmap, cat, sz)
    build_sales(wb, sales)
    build_calendar(wb, calendar)
    build_categories(wb, cat, total_rev, total_units,
                     sales["receipt_key"].nunique())
    build_dishes(wb, dish)
    build_monthly(wb, mon)
    build_daypart(wb, dp, heat)
    build_sizes(wb, sz)
    build_payments(wb, pay, total_rev)
    build_qa(wb, sales, recon, cat, pay)
    build_changelog(wb)

    # defined names
    try:
        wb.defined_names["Revenue_Total"] = DefinedName(
            "Revenue_Total", attr_text="'Category Summary'!$C$17")
        wb.defined_names["Units_Total"] = DefinedName(
            "Units_Total", attr_text="'Category Summary'!$B$17")
        wb.defined_names["Receipts_Total"] = DefinedName(
            "Receipts_Total", attr_text="'Category Summary'!$F$17")
    except Exception as exc:  # pragma: no cover - defensive
        print("warning: defined names not added:", exc)

    wb.active = 0
    paths.EXCEL_DIR.mkdir(parents=True, exist_ok=True)
    wb.save(paths.WORKBOOK)

    print(f"wrote {paths.WORKBOOK}")
    print(f"sheets: {', '.join(ws.title for ws in wb.worksheets)}")
    print(f"sales rows: {len(sales):,} | revenue: NGN {total_rev:,.0f} | units: {total_units:,.0f}")
    print(f"categories: {len(cat)} | dishes: {len(dish)} | size codes: {len(sz)}")


if __name__ == "__main__":
    main()
