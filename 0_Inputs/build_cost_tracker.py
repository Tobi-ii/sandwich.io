#!/usr/bin/env python3
"""
Create / top up the hand-maintained cost and expense workbook.

    python 5_Scripts/build_cost_tracker.py

Output:  3_Excel/Fraiche_Cost_Tracker_2024.xlsx

The workbook is the single place the restaurant's own numbers are typed:

    Item Costs  one row per POS item_name  -> unit_cost (what one costs you)
    Expenses    one row per expense event  -> amount, spread by month/day

Power BI reads this file directly, so the workflow is: type -> save -> Refresh.
Re-running this script is safe: costs and expenses already typed are kept, and
only new item names are appended.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

import paths

HEADER_FILL = PatternFill("solid", fgColor="2E1B0C")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=10)
MISSING_FILL = PatternFill("solid", fgColor="FFF3E0")
TITLE_FONT = Font(bold=True, size=12, color="231509")

ITEM_HEADERS = ["item_name", "dish", "size_code", "category",
                "units_2024", "revenue_2024", "unit_cost", "note"]
ITEM_WIDTHS = [30, 26, 10, 26, 11, 15, 14, 30]

EXPENSE_HEADERS = ["date", "category", "detail", "amount", "spread", "note"]
EXPENSE_WIDTHS = [12, 26, 22, 14, 11, 34]

CATEGORIES = [
    "Salaries & Wages",
    "Rent & Property",
    "Utilities",
    "Fuel",
    "Miscellaneous",
    "Advertising & Marketing",
    "Repairs & Maintenance",
    "Licences & Levies",
    "Bank & Processing Charges",
    "Other",
]
SPREADS = ["month", "day", "quarter", "year"]

NOTES = [
    ("FRAICHE 2024 - COST & EXPENSE TRACKER", TITLE_FONT),
    ("", None),
    ("Power BI reads this workbook directly. Edit, save, then press Refresh in "
     "Power BI Desktop - nothing else has to be run.", None),
    ("", None),
    ("SHEET: Item Costs", TITLE_FONT),
    ("One row per product exactly as it prints on the receipt (item_name).",
     None),
    ("  unit_cost   what one unit costs you to make or buy, in naira.", None),
    ("  leave blank = not costed yet. Profit stays hidden until 95% of revenue "
     "is costed ('Cost Coverage %' on the report), so a blank is never read "
     "as 100% margin.", None),
    ("  note        free text (supplier, pack size, anything you want).", None),
    ("", None),
    ("SHEET: Expenses", TITLE_FONT),
    ("One row per expense event. Add a row the day you spend, it shows up "
     "immediately.", None),
    ("  date      the day you paid it (yyyy-mm-dd).", None),
    ("  category  pick from the dropdown.", None),
    ("  detail    free text: 'Generator', 'Delivery bikes', a role name, a "
     "vendor.", None),
    ("  amount    what you paid, in naira.", None),
    ("  spread    month   = divide across the days of that month "
     "(salaries, rent)", None),
    ("            day     = count on that date only (fuel, ads, repairs)",
     None),
    ("            quarter = divide across the quarter that date falls in",
     None),
    ("            year    = divide across the whole year", None),
    ("  rows with no amount are ignored.", None),
    ("", None),
    ("FUEL", TITLE_FONT),
    ("Use category 'Fuel' and detail exactly 'Generator' or 'Delivery bikes'. "
     "The report plots the two as separate series.", None),
    ("", None),
    ("HOW PROFIT IS CALCULATED", TITLE_FONT),
    ("Revenue        = the price guests paid (discounts already netted off)",
     None),
    ("COGS           = Cost of Goods Sold: units sold x unit_cost", None),
    ("Gross Profit   = Revenue - COGS", None),
    ("Gross Margin   = Gross Profit / Revenue", None),
    ("OPEX           = Operating Expenses: salaries + rent + utilities + fuel "
     "+ misc ...", None),
    ("OPEX %         = OPEX / Revenue", None),
    ("Net Profit     = Gross Profit - OPEX", None),
    ("Net Margin     = Net Profit / Revenue", None),
    ("Cost Coverage  = share of revenue whose items already have a unit_cost",
     None),
    ("Profit is hidden until Cost Coverage reaches 95%, so a half-filled cost "
     "book cannot show a fake profit.", None),
    ("Menu Income    = food and drink only, excluding Packaging & Fees and "
     "Takeaway", None),
    ("", None),
    ("COGS moves with every plate sold. OPEX is the same whether the kitchen "
     "is busy or quiet - it is the cost of keeping the doors open.", None),
    ("", None),
    ("Keep item names and dates as they are - Power BI matches on item_name, "
     "and spread rows are expanded from 'date'.", None),
]


def _sales_items() -> pd.DataFrame:
    """Every item_name sold, with the reference columns and 2024 totals."""
    df = pd.read_csv(paths.SALES_CSV, encoding="utf-8-sig")
    out = (df.groupby("item_name")
             .agg(dish=("dish", "first"),
                  size_code=("size_code", "first"),
                  category=("category", "first"),
                  units_2024=("qty", "sum"),
                  revenue_2024=("line_total", "sum"))
             .reset_index()
             .sort_values("revenue_2024", ascending=False))
    for col in ("dish", "size_code", "category"):
        out[col] = out[col].fillna("").astype(str)
    return out


def _existing_items(path: Path) -> dict[str, tuple[object, object]]:
    """item_name -> (unit_cost, note) from a workbook the user already edited."""
    kept: dict[str, tuple[object, object]] = {}
    if not path.exists():
        return kept
    try:
        wb = load_workbook(path, read_only=True, data_only=True)
    except Exception:
        return kept
    if "Item Costs" not in wb.sheetnames:
        return kept
    rows = wb["Item Costs"].iter_rows(values_only=True)
    header = next(rows, None)
    if not header:
        return kept
    idx = {str(h): i for i, h in enumerate(header) if h is not None}
    if "item_name" not in idx:
        return kept
    for row in rows:
        name = row[idx["item_name"]]
        if not name:
            continue
        cost = row[idx["unit_cost"]] if "unit_cost" in idx else None
        note = row[idx["note"]] if "note" in idx else None
        if cost not in (None, "") or note not in (None, ""):
            kept[str(name)] = (cost, note)
    wb.close()
    return kept


def _style_header(ws, widths) -> None:
    for col, width in enumerate(widths, start=1):
        cell = ws.cell(row=1, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(vertical="center")
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.row_dimensions[1].height = 22
    ws.freeze_panes = "A2"


def _write_items(wb: Workbook, items: pd.DataFrame,
                 kept: dict[str, tuple[object, object]]) -> None:
    if "Item Costs" in wb.sheetnames:
        del wb["Item Costs"]
    ws = wb.create_sheet("Item Costs", 0)
    ws.append(ITEM_HEADERS)
    for rec in items.itertuples(index=False):
        cost, note = kept.get(rec.item_name, (None, None))
        ws.append([rec.item_name, rec.dish, rec.size_code or None,
                   rec.category, float(rec.units_2024),
                   float(rec.revenue_2024), cost, note])
    _style_header(ws, ITEM_WIDTHS)
    last = ws.max_row
    for row in range(2, last + 1):
        ws.cell(row=row, column=5).number_format = "#,##0"
        ws.cell(row=row, column=6).number_format = "₦#,##0"
        cost_cell = ws.cell(row=row, column=7)
        cost_cell.number_format = "₦#,##0.00"
        cost_cell.fill = MISSING_FILL if cost_cell.value in (None, "") \
            else PatternFill(fill_type=None)
    ws.auto_filter.ref = f"A1:H{last}"

    cost_dv = DataValidation(type="decimal", operator="greaterThanOrEqual",
                             formula1="0", allow_blank=True,
                             errorTitle="Unit cost",
                             error="Enter a cost of 0 or more, or leave blank.",
                             promptTitle="What one unit costs you",
                             prompt="Naira per unit. Blank = not costed yet.")
    ws.add_data_validation(cost_dv)
    cost_dv.add(f"G2:G{max(last, 2) + 200}")

    ws.conditional_formatting.add(
        f"G2:G{last}",
        FormulaRule(formula=["ISBLANK($G2)"], fill=MISSING_FILL))


def _expense_template() -> list[list]:
    rows: list[list] = []
    for month in range(1, 13):
        day = dt.date(2024, month, 1)
        rows.append([day, "Salaries & Wages", "7 staff", 600000, "month",
                     "monthly payroll - split into role rows to see payroll "
                     "by role"])
    # Rent was paid once for the year, so it is spread across 2024.
    rows.append([dt.date(2024, 1, 1), "Rent & Property", "Annual rent 2024",
                 2000000, "year",
                 "one payment for the whole year - spread across 2024's days"])
    for month in range(1, 13):
        rows.append([dt.date(2024, month, 1), "Utilities", None, None,
                     "month", None])
    # Fuel is kept split: generator and delivery bikes are separate series.
    for month in range(1, 13):
        rows.append([dt.date(2024, month, 1), "Fuel", "Generator", 170000,
                     "month",
                     "diesel for the generator - if part of the 170k is bikes, "
                     "move that amount to the Delivery bikes rows"])
    for month in range(1, 13):
        rows.append([dt.date(2024, month, 1), "Fuel", "Delivery bikes", None,
                     "month",
                     "bike fuel share - type it here and reduce Generator by "
                     "the same amount"])
    for month in range(1, 13):
        rows.append([dt.date(2024, month, 1), "Miscellaneous", "General",
                     100000, "month",
                     "monthly miscellaneous running costs"])
    return rows


def _write_expenses(wb: Workbook) -> None:
    if "Expenses" in wb.sheetnames:
        ws = wb["Expenses"]
        if ws.max_row > 1:
            return  # already in use - never touch the user's ledger
        del wb["Expenses"]
    ws = wb.create_sheet("Expenses", 1)
    ws.append(EXPENSE_HEADERS)
    for row in _expense_template():
        ws.append(row)
    _style_header(ws, EXPENSE_WIDTHS)
    last = ws.max_row
    for row in range(2, last + 1):
        ws.cell(row=row, column=1).number_format = "yyyy-mm-dd"
        ws.cell(row=row, column=4).number_format = "₦#,##0"

    cat_dv = DataValidation(type="list", formula1='"' + ",".join(CATEGORIES)
                            + '"', allow_blank=True,
                            errorTitle="Unknown category",
                            error="Pick a category from the list.")
    ws.add_data_validation(cat_dv)
    cat_dv.add(f"B2:B{last + 500}")

    spread_dv = DataValidation(type="list", formula1='"' + ",".join(SPREADS)
                               + '"', allow_blank=True,
                               errorTitle="Unknown spread",
                               error="Use month, day, quarter or year.")
    ws.add_data_validation(spread_dv)
    spread_dv.add(f"E2:E{last + 500}")
    spread_dv.promptTitle = "How this amount is spread"
    spread_dv.prompt = ("month = across the days of that month, "
                        "day = only that date, quarter/year = across the "
                        "period.")
    spread_dv.showInputMessage = True

    amount_dv = DataValidation(type="decimal", operator="greaterThanOrEqual",
                               formula1="0", allow_blank=True)
    ws.add_data_validation(amount_dv)
    amount_dv.add(f"D2:D{last + 500}")
    ws.auto_filter.ref = f"A1:F{last}"


def _write_notes(wb: Workbook) -> None:
    if "Notes" in wb.sheetnames:
        del wb["Notes"]
    ws = wb.create_sheet("Notes", 2)
    ws.column_dimensions["A"].width = 118
    for line, font in NOTES:
        ws.append([line])
        cell = ws.cell(row=ws.max_row, column=1)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        if font:
            cell.font = font


def build() -> Path:
    paths.EXCEL_DIR.mkdir(parents=True, exist_ok=True)
    path = paths.COST_TRACKER
    items = _sales_items()
    kept = _existing_items(path)

    if path.exists():
        wb = load_workbook(path)
        kept = {**_existing_items(path), **kept}
    else:
        wb = Workbook()
        wb.remove(wb.active)

    _write_items(wb, items, kept)
    _write_expenses(wb)
    _write_notes(wb)
    wb.save(path)

    costed = sum(1 for name in items["item_name"]
                 if kept.get(name, (None, None))[0] not in (None, ""))
    print(f"wrote {path}")
    print(f"  items: {len(items)}  ({costed} already costed)")
    print(f"  expenses: {wb['Expenses'].max_row - 1} rows in the ledger")
    return path


def ensure_tracker() -> Path:
    """Build the workbook if it is missing; top it up if it exists."""
    try:
        return build()
    except PermissionError:
        print(f"WARNING: {paths.COST_TRACKER.name} is open in Excel - "
              "using the copy on disk as it is.")
        return paths.COST_TRACKER


if __name__ == "__main__":
    build()
