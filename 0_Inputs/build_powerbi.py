#!/usr/bin/env python3
"""
Scaffold the Power BI Project (.pbip) for the Fraiche 2024 dashboard.

    python 5_Scripts/build_powerbi.py

Then open  7_PowerBI/Fraiche 2024.pbip  in Power BI Desktop.

NOTE: Power BI Desktop rewrites these files when it saves. Re-running this
script overwrites any edits made in Desktop, so treat it as a one-time
scaffold (or a reset).
"""
from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "2_Processed_Data"
SALES_CSV = DATA / "PowerBI_Sales.csv"
CALENDAR_CSV = DATA / "PowerBI_Calendar.csv"
# Cost + expense workbook the restaurant fills in by hand.
TRACKER = ROOT / "3_Excel" / "Fraiche_Cost_Tracker_2024.xlsx"

OUT = ROOT / "7_PowerBI"
NAME = "Fraiche 2024"
MODEL_DIR = OUT / f"{NAME}.SemanticModel"
REPORT_DIR = OUT / f"{NAME}.Report"
THEME_FILE = "Fraiche.json"

NS = uuid.UUID("3f1c9a52-7d4e-4b0a-9c21-5e8d6f2a1b30")


def gid(key: str) -> str:
    return str(uuid.uuid5(NS, key))


# Lineage tags written by Desktop are reused when the model is regenerated.
# Reusing them keeps the model cache valid, so Desktop does not rebuild the
# table schema on open (a rebuild drops sortByColumn, which breaks month and
# weekday ordering).
TAGS: dict[tuple[str, str], str] = {}


def load_tags(path: Path) -> dict[tuple[str, str], str]:
    tags: dict[tuple[str, str], str] = {}
    if not path.exists():
        return tags
    kind = None
    name = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("table "):
            kind, name = "table", line[len("table "):].strip()
        elif line.startswith("\tcolumn "):
            kind, name = "col", line[len("\tcolumn "):].strip()
        elif line.startswith("\tmeasure "):
            rest = line[len("\tmeasure "):]
            kind = "measure"
            name = rest.split(" = ", 1)[0].strip().strip("'")
        elif line.strip().startswith("lineageTag:") and kind and name:
            tags[(kind, name)] = line.split(":", 1)[1].strip()
            kind = name = None
    return tags


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def write_platform(folder: Path, item_type: str, display_name: str) -> None:
    write_json(folder / ".platform", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": item_type, "displayName": display_name},
        "config": {"version": "2.0",
                   "logicalId": gid(f"platform:{item_type}:{display_name}")},
    })


# ---------------------------------------------------------------------------
# TMDL helpers
# ---------------------------------------------------------------------------

def column(table, name, dtype, *, fmt=None, hidden=False, key=False,
           summarize="none", sort_by=None, source=None, expr=None) -> str:
    lines = [f"\tcolumn {name} = {expr}" if expr else f"\tcolumn {name}"]
    lines.append(f"\t\tdataType: {dtype}")
    if fmt:
        lines.append(f"\t\tformatString: {fmt}")
    if key:
        lines.append("\t\tisKey")
    if hidden:
        lines.append("\t\tisHidden")
    lines.append(f"\t\tlineageTag: "
                 f"{TAGS.get(('col', name)) or gid(f'col:{table}.{name}')}")
    if sort_by:
        lines.append(f"\t\tsortByColumn: {sort_by}")
    lines.append(f"\t\tsummarizeBy: {summarize}")
    if source:
        lines.append(f"\t\tsourceColumn: {source}")
    return "\n".join(lines)


def partition_m(table: str, path: Path, types, final_step: str = "Typed",
                extra: str = "") -> str:
    type_list = ", ".join('{"%s", %s}' % (c, t) for c, t in types)
    steps = ""
    if extra:
        steps = ",\n" + extra
    return (
        f"\tpartition {table} = m\n"
        f"\t\tmode: import\n"
        f"\t\tsource =\n"
        f"\t\t\t\tlet\n"
        f'\t\t\t\t\tSource = Csv.Document(File.Contents("{path}"), '
        f'[Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),\n'
        f"\t\t\t\t\tPromoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),\n"
        f"\t\t\t\t\tTyped = Table.TransformColumnTypes(Promoted, {{{type_list}}})"
        f"{steps}\n"
        f"\t\t\t\tin\n"
        f"\t\t\t\t\t{final_step}"
    )


def expenses_partition(table: str = "Expenses") -> str:
    """M query for the expense ledger, expanded to one row per day.

    Every row is spread over its period (month / quarter / year) or kept on its
    own date, so a single salary row becomes a daily cost and a fuel purchase
    stays on the day it was paid.
    """
    # Base indentation must match the Sales partition exactly (4 tabs for the
    # `let`, 5 for the steps, 4 for `in`). A deeper first line makes TMDL treat
    # the later `in` as a dedent and cut the query mid-expression.
    # Kept deliberately plain: one step per line, no `each let`, no record
    # literals, no chained lookups. Each step builds one column so the query is
    # easy to read and edit in Power Query later.
    steps = "\n".join("\t\t\t\t" + line for line in [
        "let",
        f'\tSource = Excel.Workbook(File.Contents("{TRACKER}"), null, true),',
        '\tSheet = Source{[Item="Expenses", Kind="Sheet"]}[Data],',
        '\tPromoted = Table.PromoteHeaders(Sheet, [PromoteAllScalars=true]),',
        '\tTyped = Table.TransformColumnTypes(Promoted, {{"date", type date}, '
        '{"category", type text}, {"detail", type text}, '
        '{"amount", type number}, {"spread", type text}}),',
        '\tKept = Table.SelectColumns(Typed, {"date", "category", "detail", '
        '"amount", "spread"}),',
        '\tRows = Table.SelectRows(Kept, each [date] <> null and [amount] <> null '
        'and [amount] <> 0),',
        '\tMode = Table.AddColumn(Rows, "mode", '
        'each Text.Lower(Text.Trim(if [spread] = null then "day" '
        'else Text.From([spread]))), type text),',
        '\tStarted = Table.AddColumn(Mode, "start_date", each '
        'if [mode] = "month" then Date.StartOfMonth([date]) '
        'else if [mode] = "quarter" then Date.StartOfMonth('
        'Date.AddMonths([date], -Number.Mod(Date.Month([date]) - 1, 3))) '
        'else if [mode] = "year" then Date.StartOfYear([date]) '
        'else [date], type date),',
        '\tEnded = Table.AddColumn(Started, "end_date", each '
        'if [mode] = "month" then Date.EndOfMonth([date]) '
        'else if [mode] = "quarter" then '
        'Date.EndOfMonth(Date.AddMonths([start_date], 2)) '
        'else if [mode] = "year" then Date.EndOfYear([date]) '
        'else [date], type date),',
        '\tCount = Table.AddColumn(Ended, "days", '
        'each Duration.Days([end_date] - [start_date]) + 1, Int64.Type),',
        '\tDayList = Table.AddColumn(Count, "day", '
        'each List.Dates([start_date], [days], #duration(1, 0, 0, 0))),',
        '\tExpanded = Table.ExpandListColumn(DayList, "day"),',
        '\tDaily = Table.AddColumn(Expanded, "daily_amount", '
        'each [amount] / [days], type number),',
        '\tAddedMonthStart = Table.AddColumn(Daily, "month_start", '
        'each Date.StartOfMonth([day]), type date),',
        '\tFinal = Table.SelectColumns(AddedMonthStart, {"day", "month_start", '
        '"category", "detail", "amount", "daily_amount", "spread"})',
        "in",
        "\tFinal",
    ])
    return (
        f"\tpartition {table} = m\n"
        "\t\tmode: import\n"
        "\t\tsource =\n"
        + steps
    )


def measure(name: str, expr: str, fmt: str | None = None) -> str:
    lines = [f"\tmeasure '{name}' = {expr}"]
    if fmt:
        lines.append(f"\t\tformatString: {fmt}")
    lines.append(f"\t\tlineageTag: "
                 f"{TAGS.get(('measure', name)) or gid('measure:' + name)}")
    return "\n".join(lines)


SALES_TYPES = [
    ("date", "type date"),
    ("time", "type text"),
    ("receipt", "Int64.Type"),
    ("receipt_key", "type text"),
    ("payment", "type text"),
    ("item_no", "Int64.Type"),
    ("item_name", "type text"),
    ("category", "type text"),
    ("dish", "type text"),
    ("size_code", "type text"),
    ("size_meaning", "type text"),
    ("qty", "type number"),
    ("unit_price", "type number"),
    ("line_total", "type number"),
    ("hour", "Int64.Type"),
    ("daypart", "type text"),
]

CALENDAR_TYPES = []  # retained for the data pipeline; date attributes live in Sales now

# 2024 top sellers. Each list is exactly as long as its chart can draw without
# a scrollbar, so the title and the bars always agree.
TOP_REVENUE = [  # 8 dishes - Overview chart is 254 px tall
    "Fisherman Soup", "Afang Soup", "Jollof Rice", "Chicken", "Turkey",
    "White Soup", "Melon Soup", "Beef",
]
TOP_MENU = [  # 6 dishes - Menu charts are 214 px tall
    "Fisherman Soup", "Afang Soup", "Jollof Rice", "Chicken", "Turkey",
    "White Soup",
]
TOP_MEALS = [  # 6 whole meals by units (sides and drinks left out)
    "Jollof Rice", "Afang Soup", "White Rice & Sauce", "Vegetable Soup",
    "Fisherman Soup", "Okra Soup",
]
TOP_CATEGORIES = [  # 6 categories - Overview chart is 214 px tall
    "Soups & Swallow Combos", "Proteins", "Rice, Pasta & Beans",
    "Swallow & Extras", "Drinks", "Local Meals",
]
MEAL_CATEGORIES = [
    "Soups & Swallow Combos", "Rice, Pasta & Beans", "Local Meals",
    "Peppersoup",
]

SHADES = [
    "#FF8000", "#FF9A2E", "#FFB45C", "#FFCE8A", "#E67300", "#CC6600",
    "#B35900", "#F2A65A", "#D98E3A", "#A64D00", "#FFD9A8", "#8C4000",
    "#FFC46B", "#E68A00", "#BF6B00",
]

MEASURES = [
    ("Revenue", "SUM ( Sales[line_total] )", "₦#,0"),
    ("Receipts", "DISTINCTCOUNT ( Sales[receipt_key] )", "#,##0"),
    ("Trading Days", "DISTINCTCOUNT ( Sales[date] )", "#,##0"),
    ("Avg Ticket", "DIVIDE ( [Revenue], [Receipts] )", "₦#,0"),
    ("Revenue per Trading Day", "DIVIDE ( [Revenue], [Trading Days] )", "₦#,0"),
    ("Units Sold", "SUM ( Sales[qty] )", "#,##0"),
    ("Food Revenue",
     'CALCULATE ( [Revenue], KEEPFILTERS ( Sales[category] <> "Packaging & Fees" ) )',
     "₦#,0"),
    ("Food Receipts",
     'CALCULATE ( [Receipts], KEEPFILTERS ( Sales[category] <> "Packaging & Fees" ) )',
     "#,##0"),
    ("Avg Food Ticket", "DIVIDE ( [Food Revenue], [Food Receipts] )", "₦#,0"),
    ("Cash Share",
     'DIVIDE ( CALCULATE ( [Revenue], Sales[payment] = "Cash" ), [Revenue] )',
     "0.0%"),
    ("Revenue Share",
     "DIVIDE ( [Revenue], CALCULATE ( [Revenue], ALLSELECTED ( Sales ) ) )",
     "0.0%"),
    ("Revenue Rank",
     "RANKX ( ALLSELECTED ( Sales[dish] ), [Revenue], , DESC )", "#,##0"),
    # --- menu view (excludes packaging and takeaway charges) --------------
    ("Menu Income",
     'CALCULATE ( [Revenue], '
     'KEEPFILTERS ( Sales[category] <> "Packaging & Fees" ), '
     'KEEPFILTERS ( Sales[dish] <> "Takeaway" ) )',
     "₦#,0"),
    ("Menu Units",
     'CALCULATE ( [Units Sold], '
     'KEEPFILTERS ( Sales[category] <> "Packaging & Fees" ), '
     'KEEPFILTERS ( Sales[dish] <> "Takeaway" ) )',
     "#,##0"),
    ("Menu Receipts",
     'CALCULATE ( [Receipts], '
     'KEEPFILTERS ( Sales[category] <> "Packaging & Fees" ), '
     'KEEPFILTERS ( Sales[dish] <> "Takeaway" ) )',
     "#,##0"),
    ("Avg Menu Price", "DIVIDE ( [Menu Income], [Menu Units] )", "₦#,0"),
    ("Menu Items per Receipt", "DIVIDE ( [Menu Units], [Receipts] )", "0.00"),
    ("Menu Avg Ticket", "DIVIDE ( [Menu Income], [Receipts] )", "₦#,0"),
    ("Menu Share",
     "DIVIDE ( [Menu Income], CALCULATE ( [Menu Income], ALLSELECTED ( Sales ) ) )",
     "0.0%"),
    # Global rank: ranks every dish by income, not within its category, and
    # stays blank on the table's Total row.
    ("Menu Rank",
     "IF ( HASONEVALUE ( Sales[dish] ), "
     "RANKX ( ALLSELECTED ( Sales[dish], Sales[category] ), "
     "[Menu Income], , DESC ) )",
     "#,##0"),
    ("Menu Dishes",
     'CALCULATE ( DISTINCTCOUNT ( Sales[dish] ), '
     'KEEPFILTERS ( Sales[category] <> "Packaging & Fees" ), '
     'KEEPFILTERS ( Sales[dish] <> "Takeaway" ) )',
     "#,##0"),
    # --- dynamic callouts -------------------------------------------------
    ("Top Dish",
     "VAR t = TOPN ( 1, VALUES ( Sales[dish] ), [Revenue], DESC ) "
     "RETURN MAXX ( t, Sales[dish] )",
     None),
    ("Best Weekday",
     'VAR t = ADDCOLUMNS ( VALUES ( Sales[weekday] ), "@Rev", '
     "[Revenue per Trading Day] ) "
     'RETURN MAXX ( TOPN ( 1, t, [@Rev], DESC ), Sales[weekday] )',
     None),
    ("Peak Hour",
     "VAR t = TOPN ( 1, VALUES ( Sales[hour] ), [Revenue], DESC ) "
     "VAR h = MAXX ( t, Sales[hour] ) "
     'RETURN IF ( h < 12, h & "am", IF ( h = 12, "12pm", ( h - 12 ) & "pm" ) )',
     None),
    # --- cost, margin and overheads ---------------------------------------
    # Profit is gated on cost coverage: until 95% of revenue has a unit_cost,
    # the uncosted dishes would read as free and the "profit" would be fiction.
    ("Cost Coverage %",
     "COALESCE ( DIVIDE ( CALCULATE ( [Revenue], "
     "FILTER ( Sales, NOT ISBLANK ( Sales[unit_cost] ) ) ), [Revenue] ), 0 )",
     "0.0%"),
    ("COGS", "SUMX ( Sales, Sales[qty] * Sales[unit_cost] )", "₦#,0"),
    ("Gross Profit",
     "IF ( [Cost Coverage %] >= 0.95, [Revenue] - [COGS] )", "₦#,0"),
    ("Gross Margin %", "DIVIDE ( [Gross Profit], [Revenue] )", "0.0%"),
    # Expenses carry a month, so map the visual's months rather than its days:
    # a full month of rent is counted even on days with no sales.
    ("OPEX",
     "CALCULATE ( SUMX ( Expenses, Expenses[daily_amount] ), "
     "TREATAS ( VALUES ( Sales[month_start] ), Expenses[month_start] ) )",
     "₦#,0"),
    ("OPEX %", "DIVIDE ( [OPEX], [Revenue] )", "0.0%"),
    # Net profit is only meaningful for the whole business: slicing by
    # category, dish, payment or daypart would pair part of the sales with all
    # of the overheads, so those cells stay blank.
    ("Net Profit",
     "VAR gp = [Gross Profit] "
     "RETURN IF ( ISBLANK ( gp ) "
     "|| ISFILTERED ( Sales[category] ) "
     "|| ISFILTERED ( Sales[dish] ) "
     "|| ISFILTERED ( Sales[payment] ) "
     "|| ISFILTERED ( Sales[daypart] ), BLANK (), gp - [OPEX] )",
     "₦#,0"),
    ("Net Margin %", "DIVIDE ( [Net Profit], [Revenue] )", "0.0%"),
    # Named after what it is: the card would otherwise read as a profit.
    ("After OPEX, before food cost", "[Revenue] - [OPEX]", "₦#,0"),
    ("Cost Status",
     'IF ( [Cost Coverage %] >= 0.95, "Cost data loaded", '
     '"Cost data incomplete: " & FORMAT ( [Cost Coverage %], "0%" ) '
     '& " of revenue costed" )',
     None),
    # Text twins for the P&L table: an accounting dash instead of a row of
    # blanks while the cost book is empty.
    ("COGS Text",
     'IF ( ISBLANK ( [COGS] ), "-", FORMAT ( [COGS], "₦#,0" ) )', None),
    ("Gross Text",
     'IF ( ISBLANK ( [Gross Profit] ), "-", '
     'FORMAT ( [Gross Profit], "₦#,0" ) )', None),
    ("Net Text",
     'IF ( ISBLANK ( [Net Profit] ), "-", '
     'FORMAT ( [Net Profit], "₦#,0" ) )', None),
    ("Fuel Generator",
     'CALCULATE ( [OPEX], Expenses[category] = "Fuel", '
     'Expenses[detail] = "Generator" )',
     "₦#,0"),
    ("Fuel Delivery Bikes",
     'CALCULATE ( [OPEX], Expenses[category] = "Fuel", '
     'Expenses[detail] = "Delivery bikes" )',
     "₦#,0"),
]


def build_model() -> None:
    global TAGS
    model_file = MODEL_DIR / "definition" / "tables" / "Sales.tmdl"
    expenses_file = MODEL_DIR / "definition" / "tables" / "Expenses.tmdl"
    TAGS = load_tags(model_file)
    TAGS.update(load_tags(expenses_file))

    # Column order matches the M output exactly (source columns first, then the
    # appended helpers). A mismatch makes Desktop rebuild the table schema on
    # refresh, which drops sortByColumn and breaks month/weekday ordering.
    sales_cols = [
        column("Sales", "date", "dateTime", fmt="yyyy-mm-dd"),
        column("Sales", "time", "string", hidden=True),
        column("Sales", "receipt", "int64", fmt="0", hidden=True),
        column("Sales", "receipt_key", "string", hidden=True),
        column("Sales", "payment", "string"),
        column("Sales", "item_no", "int64", fmt="0", hidden=True),
        column("Sales", "item_name", "string"),
        column("Sales", "category", "string"),
        column("Sales", "dish", "string"),
        column("Sales", "size_code", "string"),
        column("Sales", "size_meaning", "string"),
        column("Sales", "qty", "double", fmt="#,##0.##"),
        column("Sales", "unit_price", "double", fmt="₦#,0"),
        column("Sales", "line_total", "double", fmt="₦#,0"),
        column("Sales", "hour", "int64", fmt="0"),
        column("Sales", "daypart", "string"),
        column("Sales", "year", "int64", fmt="0"),
        column("Sales", "month_start", "dateTime", fmt="MMM yyyy", hidden=True),
        column("Sales", "month_no", "int64", fmt="0", hidden=True),
        column("Sales", "month_label", "string", sort_by="month_no"),
        column("Sales", "weekday", "string", sort_by="weekday_no"),
        column("Sales", "weekday_no", "int64", fmt="0", hidden=True),
        column("Sales", "weekday_date", "dateTime", fmt="ddd"),
        column("Sales", "hour_time", "dateTime", fmt="htt"),
        column("Sales", "hour_label", "string", sort_by="hour"),
        column("Sales", "unit_cost", "double", fmt="₦#,0.00"),
    ]
    m_extra = (
        '\t\t\t\t\tAddedYear = Table.AddColumn(Typed, "year", '
        "each Date.Year([date]), Int64.Type),\n"
        '\t\t\t\t\tAddedMonthStart = Table.AddColumn(AddedYear, "month_start", '
        "each Date.StartOfMonth([date]), type date),\n"
        '\t\t\t\t\tAddedMonthNo = Table.AddColumn(AddedMonthStart, "month_no", '
        "each Date.Year([date]) * 100 + Date.Month([date]), Int64.Type),\n"
        '\t\t\t\t\tAddedMonthLabel = Table.AddColumn(AddedMonthNo, "month_label", '
        'each Date.ToText([date], "MMM yyyy", "en-US"), type text),\n'
        '\t\t\t\t\tAddedWeekday = Table.AddColumn(AddedMonthLabel, "weekday", '
        "each Text.Start(Date.DayOfWeekName([date], \"en-US\"), 3), type text),\n"
        '\t\t\t\t\tAddedWeekdayNo = Table.AddColumn(AddedWeekday, "weekday_no", '
        "each Date.DayOfWeek([date], Day.Monday) + 1, Int64.Type),\n"
        '\t\t\t\t\tAddedWeekdayDate = Table.AddColumn(AddedWeekdayNo, "weekday_date", '
        "each Date.AddDays(#date(2024, 1, 1), [weekday_no] - 1), type date),\n"
        '\t\t\t\t\tAddedHourTime = Table.AddColumn(AddedWeekdayDate, "hour_time", '
        "each #datetime(2024, 1, 1, [hour], 0, 0), type datetime),\n"
        '\t\t\t\t\tAddedHourLabel = Table.AddColumn(AddedHourTime, "hour_label", '
        'each (if [hour] = 0 then "12am" else if [hour] < 12 then '
        'Text.From([hour]) & "am" else if [hour] = 12 then "12pm" else '
        'Text.From([hour] - 12) & "pm"), type text),\n'
        '\t\t\t\t\tCostBook = Excel.Workbook(File.Contents("'
        + str(TRACKER) + '"), null, true),\n'
        '\t\t\t\t\tCostSheet = CostBook{[Item="Item Costs", Kind="Sheet"]}[Data],\n'
        '\t\t\t\t\tCostPromoted = Table.PromoteHeaders(CostSheet, '
        '[PromoteAllScalars=true]),\n'
        '\t\t\t\t\tCostTyped = Table.TransformColumnTypes(CostPromoted, '
        '{{"item_name", type text}, {"unit_cost", type number}}),\n'
        '\t\t\t\t\tCostCols = Table.SelectColumns(CostTyped, '
        '{"item_name", "unit_cost"}),\n'
        '\t\t\t\t\tCostRows = Table.SelectRows(CostCols, each [item_name] <> null '
        'and [item_name] <> ""),\n'
        '\t\t\t\t\tCostKeys = Table.Distinct(CostRows, {"item_name"}),\n'
        '\t\t\t\t\tAddedCosts = Table.NestedJoin(AddedHourLabel, {"item_name"}, '
        'CostKeys, {"item_name"}, "cost", JoinKind.LeftOuter),\n'
        '\t\t\t\t\tExpandedCosts = Table.ExpandTableColumn(AddedCosts, "cost", '
        '{"unit_cost"}, {"unit_cost"})'
    )
    write_text(
        model_file,
        "table Sales\n"
        f"\tlineageTag: {gid('table:Sales')}\n\n"
        + "\n\n".join(sales_cols)
        + "\n\n"
        + "\n\n".join(measure(n, e, f) for n, e, f in MEASURES)
        + "\n\n"
        + partition_m("Sales", SALES_CSV, SALES_TYPES,
                      final_step="ExpandedCosts", extra=m_extra),
    )

    write_text(
        MODEL_DIR / "definition" / "tables" / "Expenses.tmdl",
        "table Expenses\n"
        f"\tlineageTag: {TAGS.get(('table', 'Expenses')) or gid('table:Expenses')}\n\n"
        + "\n\n".join([
            column("Expenses", "day", "dateTime", fmt="yyyy-mm-dd"),
            column("Expenses", "month_start", "dateTime", fmt="MMM yyyy",
                   hidden=True),
            column("Expenses", "category", "string"),
            column("Expenses", "detail", "string"),
            column("Expenses", "amount", "double", fmt="₦#,0"),
            column("Expenses", "daily_amount", "double", fmt="₦#,0"),
            column("Expenses", "spread", "string", hidden=True),
        ])
        + "\n\n"
        + expenses_partition(),
    )

    for stale in (MODEL_DIR / "definition" / "tables").glob("*.tmdl"):
        if (stale.name.startswith("Calendar")
                or stale.name.startswith("LocalDateTable")
                or stale.name.startswith("DateTableTemplate")
                or stale.name == "_Measures.tmdl"):
            stale.unlink()
    stale_rel = MODEL_DIR / "definition" / "relationships.tmdl"
    if stale_rel.exists():
        stale_rel.unlink()

    # --- Model -------------------------------------------------------------
    write_text(
        MODEL_DIR / "definition" / "model.tmdl",
        "model Model\n"
        "\tculture: en-US\n"
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
        "\tsourceQueryCulture: en-US\n"
        "\tdataAccessOptions\n"
        "\t\tlegacyRedirects\n"
        "\t\treturnErrorValuesAsNull\n"
        "\tannotation __PBI_TimeIntelligenceEnabled = 0\n\n"
        "ref table Sales\n\n"
        "ref table Expenses",
    )
    write_json(MODEL_DIR / "definition.pbism", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.0",
        "settings": {},
    })


# ---------------------------------------------------------------------------
# Report helpers
# ---------------------------------------------------------------------------

SCHEMA_VISUAL = ("https://developer.microsoft.com/json-schemas/fabric/item/"
                 "report/definition/visualContainer/2.13.0/schema.json")
SCHEMA_PAGE = ("https://developer.microsoft.com/json-schemas/fabric/item/"
               "report/definition/page/2.1.0/schema.json")
SCHEMA_PAGES = ("https://developer.microsoft.com/json-schemas/fabric/item/"
                "report/definition/pagesMetadata/1.1.0/schema.json")

INK = "#231509"
MUTED = "#7B6A59"
BORDER = "#F0D6BA"
ACCENT = "#FF8000"
PAGE_BG = "#FBF2E7"
PANEL = "#FFFFFF"
RAIL_BG = "#F6E5D0"
HEADER_BG = "#2E1B0C"

# Bar palettes: every colour is a shade of the brand orange, ordered for
# contrast so neighbouring bars read apart without leaving the family.
SHADES = [
    "#FF8000", "#B0570A", "#FFA64D", "#7F3700",
    "#FFC07A", "#D96600", "#FF8C1A", "#8C4000",
    "#FFB25C", "#A64D00", "#FF9433", "#5E2A00",
]
# One colour per chart, with the leader picked out. The old per-bar ramp made
# neighbouring bars look like they meant something.
BAR_BASE = "#FFB067"
BAR_TOP = "#C94F00"

MONTHS = [f"{m} 2024" for m in (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")]
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
HOURS = list(range(8, 23))
HOUR_LABELS = [f"{h % 12 or 12}{'am' if h < 12 else 'pm'}" for h in HOURS]
# Date/time category keys: Power BI only honours chronological order on a real
# date column, so the axes use these instead of the text labels.
MONTH_DATES = [f"2024-{m:02d}-01T00:00:00" for m in range(1, 13)]
WEEKDAY_DATES = [f"2024-01-0{d}T00:00:00" for d in range(1, 8)]
HOUR_DATES = [f"2024-01-01T{h:02d}:00:00" for h in HOURS]
DAYPARTS = ["Evening", "Lunch", "Afternoon", "Morning"]
PAYMENTS = ["Debit Card", "Cash"]
OPEX_CATEGORIES = [
    "Salaries & Wages", "Rent & Property", "Utilities", "Fuel",
    "Miscellaneous", "Advertising & Marketing", "Repairs & Maintenance",
    "Licences & Levies", "Bank & Processing Charges", "Other",
]


def lit_str(value: str):
    return {"expr": {"Literal": {"Value": "'" + str(value).replace("'", "''") + "'"}}}


def lit_num(value, kind="D"):
    return {"expr": {"Literal": {"Value": f"{value}{kind}"}}}


def lit_bool(value: bool):
    return {"expr": {"Literal": {"Value": "true" if value else "false"}}}


def colour(hex_value: str):
    return {"solid": {"color": lit_str(hex_value)}}


def q_lit(value: str):
    return {"Literal": {"Value": "'" + str(value).replace("'", "''") + "'"}}


def field_col(entity: str, prop: str):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}},
                       "Property": prop}}


def field_meas(entity: str, prop: str):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}},
                        "Property": prop}}


def proj_col(entity: str, prop: str, native: str | None = None):
    return {"field": field_col(entity, prop),
            "queryRef": f"{entity}.{prop}",
            "nativeQueryRef": native or prop}


def proj_col_sort(entity: str, prop: str):
    """A hidden projection that carries the sort key into the query."""
    p = proj_col(entity, prop)
    p["hidden"] = True
    return p


def proj_col_fmt(entity: str, prop: str, fmt: str,
                 native: str | None = None):
    p = proj_col(entity, prop, native)
    p["format"] = fmt
    return p


def proj_meas(entity: str, prop: str, native: str | None = None):
    return {"field": field_meas(entity, prop),
            "queryRef": f"{entity}.{prop}",
            "nativeQueryRef": native or prop}


def cat_filter(name: str, entity: str, prop: str, values):
    return {
        "name": name,
        "field": field_col(entity, prop),
        "type": "Categorical",
        "howCreated": "User",
        "filter": {
            "Version": 2,
            "From": [{"Name": "s", "Entity": entity, "Type": 0}],
            "Where": [{
                "Condition": {
                    "In": {
                        "Expressions": [{
                            "Column": {
                                "Expression": {"SourceRef": {"Source": "s"}},
                                "Property": prop,
                            }
                        }],
                        "Values": [[q_lit(v)] for v in values],
                    }
                }
            }],
        },
    }


def container_vc(title=None, *, title_size=12):
    vc = {
        "background": [{"properties": {
            "color": {"solid": {"color": lit_str(PANEL)}},
            "transparency": lit_num(0)}}],
        "border": [{"properties": {
            "show": lit_bool(True),
            "color": {"solid": {"color": lit_str(BORDER)}},
            "radius": lit_num(10)}}],
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
    }
    if title:
        vc["title"] = [{"properties": {
            "show": lit_bool(True),
            "text": lit_str(title),
            "fontSize": lit_num(title_size),
            "bold": lit_bool(True),
            "fontColor": {"solid": {"color": lit_str(INK)}},
            "alignment": lit_str("left"),
        }}]
    else:
        vc["title"] = [{"properties": {"show": lit_bool(False)}}]
    return vc


def _rgb(hex_value: str):
    h = hex_value.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def ramp(count: int, start: str = "#FFCB9B", end: str = "#6B2E00"):
    """`count` evenly spaced shades between two brand-orange points."""
    if count <= 1:
        return [start]
    a, b = _rgb(start), _rgb(end)
    out = []
    for i in range(count):
        t = i / (count - 1)
        out.append("#%02X%02X%02X" % tuple(
            round(a[j] + (b[j] - a[j]) * t) for j in range(3)))
    return out


def shade_entries(entity, prop, values, palette, *, numeric=False,
                  date=False):
    """Per-category data-point colours, matched by the category value."""
    entries = []
    for value, fill in zip(values, palette):
        if date:
            right = {"Literal": {"Value": f"datetime'{value}'"}}
        elif numeric:
            right = {"Literal": {"Value": f"{value}L"}}
        else:
            right = q_lit(value)
        entries.append({
            "properties": {"fill": colour(fill)},
            "selector": {"data": [{"scopeId": {"Comparison": {
                "ComparisonKind": 0,
                "Left": field_col(entity, prop),
                "Right": right,
            }}}]},
        })
    return entries


def chart_objects(hex_fill=None, *, labels=False, label_size=8,
                  legend=False, entity=None, prop=None, values=None,
                  numeric=False, palette=None, date=False, axis_type=None,
                  top=None):
    o = {
        "labels": [{"properties": {
            "show": lit_bool(labels),
            "fontSize": lit_num(label_size),
            "color": colour("#4A382A"),
        }}],
        "categoryAxis": [{"properties": {
            "show": lit_bool(True),
            "fontSize": lit_num(8),
            "showAxisTitle": lit_bool(False),
        }}],
        "valueAxis": [{"properties": {
            "fontSize": lit_num(8),
            "showAxisTitle": lit_bool(False),
        }}],
        "legend": [{"properties": {"show": lit_bool(legend)}}],
    }
    if axis_type:
        o["categoryAxis"][0]["properties"]["axisType"] = lit_str(axis_type)
    if entity and prop and values:
        if top is not None:
            palette = [BAR_TOP if str(v) == str(top) else BAR_BASE
                       for v in values]
        elif not palette:
            palette = [BAR_BASE] * len(values)
        o["dataPoint"] = shade_entries(
            entity, prop, values, palette, numeric=numeric, date=date)
    elif hex_fill:
        o["dataPoint"] = [{"properties": {"fill": colour(hex_fill)}}]
    return o


def block(name, x, y, w, h, fill, *, z=0):
    """Flat colour rectangle used for the branded rail and edge rules."""
    return {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h,
                     "tabOrder": z},
        "visual": {
            "visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": [{
                "textRuns": [{
                    "value": " ",
                    "textStyle": {"fontSize": "1pt",
                                  "fontFamily": "Segoe UI",
                                  "color": fill},
                }],
            }]}}]},
            "visualContainerObjects": {
                "background": [{"properties": {
                    "color": {"solid": {"color": lit_str(fill)}},
                    "transparency": lit_num(0)}}],
                "border": [{"properties": {"show": lit_bool(False)}}],
                "visualHeader": [{"properties": {"show": lit_bool(False)}}],
            },
        },
    }


def add_backdrop(v):
    v.append(block("railBg", 0, 0, 228, 720, RAIL_BG, z=0))
    v.append(block("railEdge", 225, 0, 3, 720, ACCENT, z=1))
    v.append(block("topEdge", 0, 0, 1280, 4, ACCENT, z=2))


def card_objects(size=20):
    return {
        "labels": [{"properties": {
            "fontSize": lit_num(size),
            "bold": lit_bool(True),
            "color": colour(INK),
        }}],
        "categoryLabels": [{"properties": {
            "fontSize": lit_num(9),
            "color": colour(MUTED),
        }}],
    }


def sync_group(name: str):
    return {"groupName": name, "fieldChanges": True, "filterChanges": True}


def visual(name, vtype, x, y, w, h, *, z, query_state=None, objects=None,
           vc_objects=None, sort=None, sync=None, filters=None):
    v = {"visualType": vtype}
    query = {}
    if query_state:
        query["queryState"] = query_state
    if sort:
        query["sortDefinition"] = {"sort": sort}
    if query:
        v["query"] = query
    if objects:
        v["objects"] = objects
    if vc_objects:
        v["visualContainerObjects"] = vc_objects
    if sync:
        v["syncGroup"] = sync
    out = {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h,
                     "tabOrder": z},
        "visual": v,
    }
    if filters:
        out["filterConfig"] = {"filters": filters}
    return out


def textbox(name, x, y, w, h, text, *, size=10, bold=False, color=INK,
            align="left", z=0):
    return {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h,
                     "tabOrder": z},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [{"properties": {"paragraphs": [{
                    "textRuns": [{
                        "value": text,
                        "textStyle": {
                            "fontSize": f"{size}pt",
                            "fontFamily": "Segoe UI",
                            "fontWeight": "bold" if bold else "normal",
                            "color": color,
                        },
                    }],
                    "horizontalTextAlignment": align,
                }]}}]
            },
        },
    }


def slicer(name, entity, prop, header, group, x, y, w, h, *, z,
           single=False, fmt=None):
    objects = {
        "header": [{"properties": {
            "show": lit_bool(True),
            "text": lit_str(header),
            "fontSize": lit_num(9),
            "bold": lit_bool(True),
            "fontColor": colour(INK),
        }}],
        "items": [{"properties": {
            "fontSize": lit_num(9),
            "fontColor": colour("#4A382A"),
        }}],
        "data": [{"properties": {"mode": lit_str("Dropdown")}}],
    }
    if single:
        objects["selection"] = [{"properties": {"singleSelect": lit_bool(True)}}]
    projection = (proj_col_fmt(entity, prop, fmt) if fmt
                  else proj_col(entity, prop))
    return visual(
        name, "slicer", x, y, w, h, z=z,
        query_state={"Values": {"projections": [projection]}},
        objects=objects,
        vc_objects=container_vc(),
        sync=sync_group(group),
    )


def page_json(name, display, width=1280, height=720):
    return {
        "$schema": SCHEMA_PAGE,
        "name": name,
        "displayName": display,
        "displayOption": "FitToPage",
        "height": height,
        "width": width,
        "visualInteractions": [],
        "objects": {
            "background": [{"properties": {
                "color": {"solid": {"color": lit_str(PAGE_BG)}},
                "transparency": lit_num(0),
            }}],
        },
    }


def write_page(page_name, page_obj, visuals):
    write_json(REPORT_DIR / "definition" / "pages" / page_name / "page.json",
               page_obj)
    for v in visuals:
        write_json(
            REPORT_DIR / "definition" / "pages" / page_name / "visuals"
            / v["name"] / "visual.json", v)


def textbox_runs(name, x, y, w, h, runs, *, align="left", z=0):
    """Textbox with mixed font sizes: runs = [(text, size, bold, colour)]."""
    return {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h,
                     "tabOrder": z},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [{"properties": {"paragraphs": [{
                    "textRuns": [
                        {
                            "value": text,
                            "textStyle": {
                                "fontSize": f"{size}pt",
                                "fontFamily": "Segoe UI",
                                "fontWeight": "bold" if bold else "normal",
                                "color": color,
                            },
                        }
                        for text, size, bold, color in runs
                    ],
                    "horizontalTextAlignment": align,
                }]}}]
            },
        },
    }


def header_visuals(v, title, subtitle, note=""):
    v.append(textbox("tTitle", 246.667, 15, 778.333, 61.667, title, size=24,
                     bold=True, color=INK, align="center", z=100))
    runs = [(subtitle, 14, False, "#5E4B3A")]
    if note:
        runs.append(("  ·  " + note, 11, False, "#5E4B3A"))
    v.append(textbox_runs("tSubtitle", 245, 81.25, 779.091, 44.545, runs,
                          z=101))
    v.append(textbox("tBrand", 1035, 18.333, 228.333, 105, "FRAICHE   2024",
                     size=24, bold=True, color=ACCENT, align="center", z=102))


def filter_rail(v, *, weekday=False, dish=False, z=110):
    v.append(textbox("tFilters", 16.667, 15, 191.667, 56.667, "FILTERS",
                     size=20, bold=True, color=MUTED, align="center", z=z))
    z += 1
    x, w = 16.667, 191.667
    v.append(slicer("sMonth", "Sales", "month_start", "Month", "DateFilter",
                    x, 76.667, w, 71.667, z=z, fmt="MMM yyyy")); z += 1
    v.append(slicer("sCategory", "Sales", "category", "Category",
                    "CategoryFilter", x, 165, w, 81.667, z=z)); z += 1
    v.append(slicer("sPayment", "Sales", "payment", "Payment",
                    "PaymentFilter", x, 260, w, 75, z=z)); z += 1
    v.append(slicer("sDaypart", "Sales", "daypart", "Daypart",
                    "DaypartFilter", x, 348.333, w, 75, z=z)); z += 1
    fifth = None
    if weekday:
        fifth = ("sWeekday", "Sales", "weekday_date", "Weekday",
                 "WeekdayFilter", False, "ddd")
    if dish:
        fifth = ("sDish", "Sales", "dish", "Dish", "DishFilter", True, None)
    if fifth:
        name, ent, prop, head, group, single, fmt = fifth
        v.append(slicer(name, ent, prop, head, group, x, 436.333, w, 75,
                        z=z, single=single, fmt=fmt)); z += 1
        note_y, note_h = 525, 150
    else:
        note_y, note_h = 446.667, 153.333
    v.append(textbox("tFilterNote", x, note_y, w, note_h,
                     "Filters stay in sync across pages. "
                     "Open a dropdown to search or clear a selection.",
                     size=14, color=MUTED, z=z))


def kpi_cards(v, specs, y, *, z=120, height=86, font=20):
    """specs = [(visual_name, measure_name, label, width, x)]"""
    for name, meas, label, width, x in specs:
        v.append(visual(
            name, "card", x, y, width, height, z=z,
            query_state={"Values": {"projections": [
                proj_meas("Sales", meas, label)]}},
            objects=card_objects(font),
            vc_objects=container_vc(),
        ))
        z += 1


def build_pages() -> None:
    pages_dir = REPORT_DIR / "definition" / "pages"
    if pages_dir.exists():
        shutil.rmtree(pages_dir)

    pages = []

    # ============================================================== overview
    p = "pOverview"
    v = []
    add_backdrop(v)
    header_visuals(
        v, "2024 Sales Overview",
        "Fraiche Restaurant  ·  4 Jan – 23 Dec 2024",
        "sales before discounts  ·  menu excl. packaging")
    filter_rail(v)

    kpis = [
        ("cRevenue", "Revenue", "Revenue", 196, 243.75),
        ("cReceipts", "Receipts", "Receipts", 196, 446.25),
        ("cAvgTicket", "Avg Ticket", "Avg Ticket", 196, 658.75),
        ("cUnits", "Menu Units", "Menu Units", 196, 863.75),
        ("cItems", "Menu Items per Receipt", "Menu Items / Rcpt", 196,
         1068.75),
    ]
    kpi_cards(v, kpis, 130, z=120, height=88, font=18)

    v.append(visual(
        "colMonth", "columnChart", 875.714, 228.571, 388, 214, z=130,
        query_state={
            "Category": {"projections": [
                proj_col_fmt("Sales", "month_start", "MMM", "Month")]},
            "Y": {"projections": [proj_meas("Sales", "Revenue per Trading Day")]},
        },
        objects=chart_objects(labels=False, entity="Sales", prop="month_start",
                              values=MONTH_DATES, date=True,
                              axis_type="Categorical",
                              top=MONTH_DATES[8]),
        vc_objects=container_vc("Average revenue per trading day, by month"),
    ))

    v.append(visual(
        "barCategory", "barChart", 244.286, 228.571, 620, 214, z=131,
        query_state={
            "Category": {"projections": [proj_col("Sales", "category")]},
            "Y": {"projections": [proj_meas("Sales", "Revenue")]},
        },
        sort=[{"field": field_meas("Sales", "Revenue"),
               "direction": "Descending"}],
        objects=chart_objects(labels=False, entity="Sales", prop="category",
                              values=TOP_CATEGORIES, top=TOP_CATEGORIES[0]),
        vc_objects=container_vc("Menu income by category (top 6)"),
        filters=[cat_filter("fTopCategories", "Sales", "category",
                            TOP_CATEGORIES)],
    ))

    v.append(visual(
        "barPayment", "barChart", 244.286, 454.286, 300, 254.286, z=132,
        query_state={
            "Category": {"projections": [proj_col("Sales", "payment")]},
            "Y": {"projections": [proj_meas("Sales", "Revenue")]},
        },
        sort=[{"field": field_meas("Sales", "Revenue"),
               "direction": "Descending"}],
        objects=chart_objects(labels=True, label_size=7, entity="Sales",
                              prop="payment", values=PAYMENTS,
                              top="Debit Card"),
        vc_objects=container_vc("Revenue by payment"),
    ))

    v.append(visual(
        "barTopDishes", "barChart", 555.714, 454.286, 440, 254.286, z=133,
        query_state={
            "Category": {"projections": [proj_col("Sales", "dish")]},
            "Y": {"projections": [proj_meas("Sales", "Revenue")]},
        },
        sort=[{"field": field_meas("Sales", "Revenue"),
               "direction": "Descending"}],
        objects=chart_objects(labels=True, label_size=7, entity="Sales",
                              prop="dish", values=TOP_REVENUE,
                              top=TOP_REVENUE[0]),
        vc_objects=container_vc("Top 8 dishes by revenue"),
        filters=[cat_filter("fTopRevenue", "Sales", "dish", TOP_REVENUE)],
    ))

    callouts = [
        ("cTopDish", "Top Dish", 454.286, 68.571),
        ("cBestDay", "Best Weekday", 541.429, 80),
        ("cPeakHour", "Peak Hour", 635.714, 72.857),
    ]
    z = 134
    for name, meas, y, h in callouts:
        v.append(visual(
            name, "card", 1008.571, y, 255.714, h, z=z,
            query_state={"Values": {"projections": [
                proj_meas("Sales", meas, meas)]}},
            objects=card_objects(15),
            vc_objects=container_vc(),
        ))
        z += 1

    pages.append((p, page_json(p, "Overview"), v))

    # ================================================================== menu
    p = "pMenu"
    v = []
    add_backdrop(v)
    header_visuals(
        v, "Menu Performance",
        "What sells, how much it earns, and where the menu is concentrated",
        "excludes Packaging & Fees and Takeaway")
    filter_rail(v)

    kpis = [
        ("cMenuRevenue", "Menu Income", "Menu Income", 196, 244),
        ("cMenuUnits", "Menu Units", "Menu Units", 196, 450),
        ("cMenuPrice", "Avg Menu Price", "Avg Menu Price", 196, 656),
        ("cMenuTicket", "Menu Avg Ticket", "Menu Avg Ticket", 196, 862),
        ("cMenuDishes", "Menu Dishes", "Dishes Sold", 196, 1068),
    ]
    kpi_cards(v, kpis, 130, z=120, height=88, font=18)

    v.append(visual(
        "barTopRevenue", "barChart", 244, 228.571, 500, 214, z=130,
        query_state={
            "Category": {"projections": [proj_col("Sales", "dish")]},
            "Y": {"projections": [proj_meas("Sales", "Menu Income")]},
        },
        sort=[{"field": field_meas("Sales", "Menu Income"),
               "direction": "Descending"}],
        objects=chart_objects(labels=True, label_size=7, entity="Sales",
                              prop="dish", values=TOP_MENU,
                              top=TOP_MENU[0]),
        vc_objects=container_vc("Top 6 dishes by income"),
        filters=[cat_filter("fTopRevenue", "Sales", "dish", TOP_MENU)],
    ))

    v.append(visual(
        "barTopUnits", "barChart", 756, 228.571, 508, 214, z=131,
        query_state={
            "Category": {"projections": [proj_col("Sales", "dish")]},
            "Y": {"projections": [proj_meas("Sales", "Menu Units")]},
        },
        sort=[{"field": field_meas("Sales", "Menu Units"),
               "direction": "Descending"}],
        objects=chart_objects(labels=True, label_size=7, entity="Sales",
                              prop="dish", values=TOP_MEALS,
                              top=TOP_MEALS[0]),
        vc_objects=container_vc("Top 6 meals by units"),
        filters=[cat_filter("fTopMeals", "Sales", "dish", TOP_MEALS),
                 cat_filter("fMealOnly", "Sales", "category",
                            MEAL_CATEGORIES)],
    ))

    v.append(visual(
        "tblAllDishes", "tableEx", 244, 454.286, 1020, 254.286, z=132,
        query_state={"Values": {"projections": [
            proj_col("Sales", "dish", "Dish"),
            proj_col("Sales", "category", "Category"),
            proj_meas("Sales", "Menu Units", "Units"),
            proj_meas("Sales", "Menu Income", "Revenue"),
            proj_meas("Sales", "Avg Menu Price", "Avg Price"),
            proj_meas("Sales", "Menu Share", "Share"),
            proj_meas("Sales", "Menu Rank", "Rank"),
        ]}},
        sort=[{"field": field_meas("Sales", "Menu Income"),
               "direction": "Descending"}],
        objects={
            "columnHeaders": [{"properties": {
                "fontColor": colour("#FFFFFF"),
                "backColor": colour(HEADER_BG),
                "fontSize": lit_num(9),
                "bold": lit_bool(True),
            }}],
            "values": [{"properties": {
                "fontSize": lit_num(9),
                "fontColor": colour("#4A382A"),
            }}],
        },
        vc_objects=container_vc("All dishes — ranked by revenue"),
    ))

    pages.append((p, page_json(p, "Menu"), v))

    # ============================================================ dish focus
    p = "pDish"
    v = []
    add_backdrop(v)
    header_visuals(
        v, "Dish Focus",
        "Profile a single dish: when it sells, and how much it contributes",
        "pick one dish in the left slicer")
    filter_rail(v, dish=True)

    kpis = [
        ("cDishRevenue", "Revenue", "Revenue", 246, 244),
        ("cDishUnits", "Units Sold", "Units Sold", 246, 502),
        ("cDishPrice", "Avg Menu Price", "Avg Price", 246, 760),
        ("cDishReceipts", "Receipts", "Receipts", 246, 1018),
    ]
    kpi_cards(v, kpis, 130, z=120, height=88, font=18)

    # Weekday as columns, not rows: seven bars in a 214 px card would push the
    # last one (Sunday) behind a scrollbar.
    v.append(visual(
        "colDishWeekday", "columnChart", 244, 228.571, 500, 214, z=130,
        query_state={
            "Category": {"projections": [
                proj_col_fmt("Sales", "weekday_date", "ddd", "Weekday")]},
            "Y": {"projections": [proj_meas("Sales", "Revenue per Trading Day")]},
        },
        objects=chart_objects(labels=True, label_size=7, entity="Sales",
                              prop="weekday_date", values=WEEKDAY_DATES,
                              date=True, axis_type="Categorical"),
        vc_objects=container_vc("Average revenue per trading day, by weekday"),
    ))

    v.append(visual(
        "colDishHour", "columnChart", 756, 228.571, 508, 214, z=131,
        query_state={
            "Category": {"projections": [
                proj_col_fmt("Sales", "hour_time", "htt", "Hour")]},
            "Y": {"projections": [proj_meas("Sales", "Revenue")]},
        },
        objects=chart_objects(labels=False, entity="Sales", prop="hour_time",
                              values=HOUR_DATES, date=True,
                              axis_type="Categorical"),
        vc_objects=container_vc("Revenue by hour"),
    ))

    v.append(visual(
        "colDishMonth", "columnChart", 244, 454.286, 1020, 254.286, z=132,
        query_state={
            "Category": {"projections": [
                proj_col_fmt("Sales", "month_start", "MMM", "Month")]},
            "Y": {"projections": [proj_meas("Sales", "Revenue per Trading Day")]},
        },
        objects=chart_objects(labels=False, entity="Sales", prop="month_start",
                              values=MONTH_DATES, date=True,
                              axis_type="Categorical"),
        vc_objects=container_vc("Average revenue per trading day, by month"),
    ))

    pages.append((p, page_json(p, "Dish Focus"), v))

    # =============================================================== trading
    p = "pTrading"
    v = []
    add_backdrop(v)
    header_visuals(
        v, "Trading Patterns",
        "Which days and hours carry the business",
        "each receipt counted once")
    filter_rail(v, weekday=True)

    v.append(visual(
        "mtxHeat", "matrix", 244, 130, 700, 283.4, z=130,
        query_state={
            "Rows": {"projections": [
                proj_col_fmt("Sales", "weekday_date", "ddd", "Weekday")]},
            "Columns": {"projections": [
                proj_col_fmt("Sales", "hour_time", "htt", "Hour")]},
            "Values": {"projections": [proj_meas("Sales", "Receipts")]},
        },
        objects={
            "columnHeaders": [{"properties": {
                "fontColor": colour("#FFFFFF"),
                "backColor": colour(HEADER_BG),
                "fontSize": lit_num(7),
                "bold": lit_bool(True),
            }}],
            "rowHeaders": [{"properties": {
                "fontColor": colour(INK),
                "fontSize": lit_num(9),
                "bold": lit_bool(True),
            }}],
            "values": [{"properties": {
                "fontSize": lit_num(8),
                "fontColor": colour("#4A382A"),
            }}],
        },
        vc_objects=container_vc("Receipts by weekday and hour"),
    ))

    v.append(visual(
        "barTradingWeekday", "barChart", 956, 130, 308, 283.4, z=131,
        query_state={
            "Category": {"projections": [
                proj_col_fmt("Sales", "weekday_date", "ddd", "Weekday")]},
            "Y": {"projections": [proj_meas("Sales", "Revenue per Trading Day")]},
        },
        objects=chart_objects(labels=False, entity="Sales", prop="weekday_date",
                              values=WEEKDAY_DATES, date=True,
                              axis_type="Categorical", top=WEEKDAY_DATES[5]),
        vc_objects=container_vc("Average revenue per trading day, by weekday"),
    ))

    v.append(visual(
        "colTradingHour", "columnChart", 244, 425.1, 700, 283.4, z=132,
        query_state={
            "Category": {"projections": [
                proj_col_fmt("Sales", "hour_time", "htt", "Hour")]},
            "Y": {"projections": [proj_meas("Sales", "Receipts")]},
        },
        objects=chart_objects(labels=False, entity="Sales", prop="hour_time",
                              values=HOUR_DATES, date=True,
                              axis_type="Categorical", top=HOUR_DATES[12]),
        vc_objects=container_vc("Receipts by hour"),
    ))

    v.append(visual(
        "barTradingDaypart", "barChart", 956, 425.1, 308, 283.4, z=133,
        query_state={
            "Category": {"projections": [proj_col("Sales", "daypart")]},
            "Y": {"projections": [proj_meas("Sales", "Revenue")]},
        },
        sort=[{"field": field_meas("Sales", "Revenue"),
               "direction": "Descending"}],
        objects=chart_objects(labels=False, entity="Sales", prop="daypart",
                              values=DAYPARTS, top="Evening"),
        vc_objects=container_vc("Revenue by daypart"),
    ))

    pages.append((p, page_json(p, "Trading"), v))

    # ============================================================== payments
    p = "pPayments"
    v = []
    add_backdrop(v)
    header_visuals(
        v, "Payments & Basket",
        "How guests pay, and what they spend per visit",
        "99% recorded as Debit Card — check tender")
    filter_rail(v)

    kpis = [
        ("cPayReceipts", "Receipts", "Receipts", 246, 244),
        ("cPayTicket", "Avg Ticket", "Avg Ticket", 246, 502),
        ("cPayCash", "Cash Share", "Cash Share of Revenue", 246, 760),
        ("cPayItems", "Menu Items per Receipt", "Menu Items / Receipt", 246,
         1018),
    ]
    kpi_cards(v, kpis, 130, z=120, height=88, font=18)

    v.append(visual(
        "barPayRevenue", "barChart", 244, 228.571, 500, 214, z=130,
        query_state={
            "Category": {"projections": [proj_col("Sales", "payment")]},
            "Y": {"projections": [proj_meas("Sales", "Revenue")]},
        },
        sort=[{"field": field_meas("Sales", "Revenue"),
               "direction": "Descending"}],
        objects=chart_objects(labels=True, label_size=7, entity="Sales",
                              prop="payment", values=PAYMENTS,
                              top="Debit Card"),
        vc_objects=container_vc("Revenue by payment method"),
    ))

    v.append(visual(
        "barPayTicket", "barChart", 756, 228.571, 508, 214, z=131,
        query_state={
            "Category": {"projections": [proj_col("Sales", "payment")]},
            "Y": {"projections": [proj_meas("Sales", "Avg Ticket")]},
        },
        sort=[{"field": field_meas("Sales", "Avg Ticket"),
               "direction": "Descending"}],
        objects=chart_objects(labels=True, label_size=7, entity="Sales",
                              prop="payment", values=PAYMENTS,
                              top="Debit Card"),
        vc_objects=container_vc("Average ticket by payment method"),
    ))

    v.append(visual(
        "tblPayments", "tableEx", 244, 454.286, 1020, 254.286, z=132,
        query_state={"Values": {"projections": [
            proj_col("Sales", "payment", "Payment"),
            proj_meas("Sales", "Receipts", "Receipts"),
            proj_meas("Sales", "Revenue", "Revenue"),
            proj_meas("Sales", "Avg Ticket", "Avg Ticket"),
            proj_meas("Sales", "Revenue Share", "Share"),
        ]}},
        sort=[{"field": field_meas("Sales", "Revenue"),
               "direction": "Descending"}],
        objects={
            "columnHeaders": [{"properties": {
                "fontColor": colour("#FFFFFF"),
                "backColor": colour(HEADER_BG),
                "fontSize": lit_num(9),
                "bold": lit_bool(True),
            }}],
            "values": [{"properties": {
                "fontSize": lit_num(9),
                "fontColor": colour("#4A382A"),
            }}],
        },
        vc_objects=container_vc("Payment performance"),
    ))

    pages.append((p, page_json(p, "Payments"), v))

    # ================================================================ profit
    p = "pProfit"
    v = []
    add_backdrop(v)
    header_visuals(
        v, "Profit & Loss",
        "What the business keeps after food cost and running costs",
        "costs from the tracker workbook")
    filter_rail(v)

    kpis = [
        ("cPlRevenue", "Revenue", "Revenue", 196, 244),
        ("cPlOpex", "OPEX", "OPEX", 196, 452),
        ("cPlAfterOpex", "After OPEX, before food cost",
         "After OPEX, before food cost", 236, 660),
    ]
    kpi_cards(v, kpis, 130, z=120, height=88, font=18)
    # The gate, stated on the page: profit stays blank until the cost book
    # covers 95% of revenue.
    v.append(visual(
        "cPlStatus", "card", 868, 130, 396, 88, z=123,
        query_state={"Values": {"projections": [
            proj_meas("Sales", "Cost Status", "Cost Status")]}},
        objects=card_objects(12),
        vc_objects=container_vc(),
    ))

    v.append(visual(
        "tblPL", "tableEx", 244, 228.571, 620, 214, z=130,
        query_state={"Values": {"projections": [
            proj_col_fmt("Sales", "month_start", "MMM yyyy", "Month"),
            proj_meas("Sales", "Revenue", "Revenue"),
            proj_meas("Sales", "COGS Text", "COGS"),
            proj_meas("Sales", "Gross Text", "Gross"),
            proj_meas("Sales", "OPEX", "OPEX"),
            proj_meas("Sales", "Net Text", "Net"),
        ]}},
        objects={
            "columnHeaders": [{"properties": {
                "fontColor": colour("#FFFFFF"),
                "backColor": colour(HEADER_BG),
                "fontSize": lit_num(9),
                "bold": lit_bool(True),
            }}],
            "values": [{"properties": {
                "fontSize": lit_num(8),
                "fontColor": colour("#4A382A"),
            }}],
            "grid": [{"properties": {"rowPadding": lit_num(1)}}],
        },
        vc_objects=container_vc("Profit and loss by month"),
    ))

    v.append(visual(
        "colNetProfit", "columnChart", 875.714, 228.571, 388, 214, z=131,
        query_state={
            "Category": {"projections": [
                proj_col_fmt("Sales", "month_start", "MMM", "Month")]},
            "Y": {"projections": [proj_meas("Sales", "Net Profit")]},
        },
        objects=chart_objects(hex_fill=BAR_BASE, axis_type="Categorical"),
        vc_objects=container_vc("Net profit by month"),
    ))

    v.append(visual(
        "barOpexCategory", "barChart", 244, 454.286, 620, 254.286, z=132,
        query_state={
            "Category": {"projections": [proj_col("Expenses", "category")]},
            "Y": {"projections": [proj_meas("Sales", "OPEX")]},
        },
        sort=[{"field": field_meas("Sales", "OPEX"),
               "direction": "Descending"}],
        objects=chart_objects(labels=False, entity="Expenses", prop="category",
                              values=OPEX_CATEGORIES,
                              top="Salaries & Wages"),
        vc_objects=container_vc("Operating expenses by category"),
    ))

    v.append(visual(
        "colFuel", "columnChart", 875.714, 454.286, 388, 254.286, z=133,
        query_state={
            "Category": {"projections": [
                proj_col_fmt("Sales", "month_start", "MMM", "Month")]},
            "Y": {"projections": [
                proj_meas("Sales", "Fuel Generator", "Generator"),
                proj_meas("Sales", "Fuel Delivery Bikes", "Delivery bikes"),
            ]},
        },
        objects=chart_objects(legend=True, axis_type="Categorical"),
        vc_objects=container_vc("Fuel by month"),
    ))

    pages.append((p, page_json(p, "Profit"), v))

    # ---------------------------------------------------------------- write
    write_json(REPORT_DIR / "definition" / "pages" / "pages.json", {
        "$schema": SCHEMA_PAGES,
        "pageOrder": [p[0] for p in pages],
        "activePageName": pages[0][0],
    })
    for pname, pobj, visuals in pages:
        write_page(pname, pobj, visuals)


def build_report_shell() -> None:
    write_json(REPORT_DIR / "definition" / "version.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
        "version": "2.0.0",
    })
    write_json(REPORT_DIR / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}},
    })
    theme_versions = {"visual": "2.15.0", "report": "3.4.0", "page": "2.3.1"}
    write_json(REPORT_DIR / "definition" / "report.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.3.0/schema.json",
        "themeCollection": {
            "customTheme": {
                "name": "Fraiche",
                "type": "RegisteredResources",
                "reportVersionAtImport": theme_versions,
            }
        },
        "resourcePackages": [{
            "name": "RegisteredResources",
            "type": "RegisteredResources",
            "items": [{"name": "Fraiche", "path": THEME_FILE,
                       "type": "CustomTheme"}],
        }],
        "settings": {
            "useStylableVisualContainerHeader": True,
            "exportDataMode": "AllowSummarized",
            "defaultDrillFilterOtherVisuals": True,
            "allowChangeFilterTypes": True,
            "useEnhancedTooltips": True,
            "useDefaultAggregateDisplayName": True,
        },
    })


# ---------------------------------------------------------------------------
# Theme
# ---------------------------------------------------------------------------

THEME = {
    "name": "Fraiche",
    "dataColors": SHADES,
    "background": "#FFFFFF",
    "foreground": "#231509",
    "tableAccent": "#FF8000",
    "good": "#10B981",
    "neutral": "#F59E0B",
    "bad": "#EF4444",
    "maximum": "#231509",
    "center": "#A08B77",
    "minimum": "#F3F4F6",
    "textClasses": {
        "callout": {"fontSize": 30, "fontFace": "Segoe UI Semibold",
                    "color": "#231509"},
        "title": {"fontSize": 12, "fontFace": "Segoe UI Semibold",
                  "color": "#231509"},
        "header": {"fontSize": 11, "fontFace": "Segoe UI Semibold",
                   "color": "#231509"},
        "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": "#7B6A59"},
    },
    "visualStyles": {
        "*": {
            "*": {
                "background": [{"show": True,
                                "color": {"solid": {"color": "#FFFFFF"}},
                                "transparency": 0}],
                "border": [{"show": True,
                            "color": {"solid": {"color": "#F0D6BA"}},
                            "radius": 10}],
                "title": [{"show": True,
                           "fontColor": {"solid": {"color": "#231509"}},
                           "fontSize": 12,
                           "fontFamily": "Segoe UI Semibold",
                           "alignment": "left"}],
                "visualHeader": [{"show": False}],
            }
        },
        "page": {
            "*": {
                "background": [{"color": {"solid": {"color": "#FBF2E7"}},
                                "transparency": 0}],
            }
        },
        "card": {
            "*": {
                "labels": [{"fontSize": 24,
                            "fontFamily": "Segoe UI Semibold",
                            "color": {"solid": {"color": "#231509"}},
                            "bold": True}],
                "categoryLabels": [{"fontSize": 9,
                                    "fontFamily": "Segoe UI",
                                    "color": {"solid": {"color": "#7B6A59"}}}],
            }
        },
        "slicer": {
            "*": {
                "header": [{"show": True,
                            "fontColor": {"solid": {"color": "#231509"}},
                            "fontSize": 10,
                            "fontFamily": "Segoe UI Semibold"}],
                "items": [{"fontColor": {"solid": {"color": "#4A382A"}},
                           "fontSize": 9}],
            }
        },
        "tableEx": {
            "*": {
                "columnHeaders": [{"fontColor": {"solid": {"color": "#FFFFFF"}},
                                   "backColor": {"solid": {"color": "#2E1B0C"}},
                                   "fontSize": 9,
                                   "bold": True}],
                "values": [{"fontSize": 9,
                            "fontColor": {"solid": {"color": "#4A382A"}}}],
                "grid": [{"gridVertical": False,
                          "gridHorizontal": True,
                          "gridHorizontalColor": {"solid": {"color": "#F5E3D0"}},
                          "rowPadding": 3}],
            }
        },
        "matrix": {
            "*": {
                "columnHeaders": [{"fontColor": {"solid": {"color": "#FFFFFF"}},
                                   "backColor": {"solid": {"color": "#2E1B0C"}},
                                   "fontSize": 8,
                                   "bold": True}],
                "rowHeaders": [{"fontColor": {"solid": {"color": "#231509"}},
                                "fontSize": 9,
                                "bold": True}],
                "values": [{"fontSize": 8,
                            "fontColor": {"solid": {"color": "#4A382A"}}}],
            }
        },
        "lineChart": {
            "*": {
                "lineStyles": [{"strokeWidth": 3,
                                "showMarker": False}],
            }
        },
    },
}


# ---------------------------------------------------------------------------

def main() -> None:
    from build_cost_tracker import ensure_tracker

    tracker = ensure_tracker()
    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / f"{NAME}.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": False},
    })
    write_platform(MODEL_DIR, "SemanticModel", f"{NAME}")
    write_platform(REPORT_DIR, "Report", f"{NAME}")
    write_json(REPORT_DIR / "StaticResources" / "RegisteredResources" / THEME_FILE,
               THEME)
    build_model()
    build_report_shell()
    build_pages()

    visual_count = sum(
        1 for _ in (REPORT_DIR / "definition" / "pages").rglob("visual.json"))
    page_count = sum(
        1 for _ in (REPORT_DIR / "definition" / "pages").glob("*/page.json"))
    print(f"wrote {OUT / (NAME + '.pbip')}")
    print(f"model: {MODEL_DIR.name}")
    print(f"report: {REPORT_DIR.name}  pages={page_count}  visuals={visual_count}")
    print(f"data: {SALES_CSV}")
    print(f"      {CALENDAR_CSV}")
    print(f"costs: {tracker}")


if __name__ == "__main__":
    main()
