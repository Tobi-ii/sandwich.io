"""Raw QuickBooks POS Sales Detail imports."""
from __future__ import annotations

import os
import sys
from datetime import datetime, time
import io

from openpyxl import Workbook, load_workbook
import pandas as pd

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT = os.path.abspath(os.path.join(SCRIPTS, ".."))
sys.path.insert(0, SCRIPTS)

from ingest import validate, validate_frame  # noqa: E402
from raw_export import (  # noqa: E402
    is_raw_export,
    is_xlsx_bytes,
    parse_excel_export,
    parse_raw_export,
)
from schema import SALES_COLUMNS  # noqa: E402
from upload_checks import analyse_bytes  # noqa: E402

RAW_FIXTURE = os.path.join(SCRIPTS, "tests", "fixtures", "raw_pos_export.csv")
RAW_XLSX_FIXTURE = os.path.join(SCRIPTS, "tests", "fixtures", "raw_pos_export.xlsx")
BASELINE = os.path.join(ROOT, "0_Inputs", "PowerBI_Sales.csv")


def test_raw_export_detected_and_converted_to_canonical_schema():
    text = open(RAW_FIXTURE, encoding="utf-8").read()
    assert is_raw_export(text) is True
    assert is_raw_export(open(BASELINE, encoding="utf-8-sig").read(4000)) is False

    conv = parse_raw_export(text)
    assert conv is not None
    assert list(conv.df.columns) == SALES_COLUMNS
    assert len(conv.df) == 5
    assert conv.stats["item_rows"] == 5
    assert conv.stats["receipts_with_items"] == 3
    assert conv.stats["unparsed_rows"] == 0
    assert conv.stats["footer_rows"] == 1

    row = conv.df.iloc[0]
    assert row["date"] == "2024-01-04"
    assert row["time"] == "12:05:00"
    assert row["receipt_key"] == "2024-01-04-1"
    assert row["item_name"] == "JOLLOF RICE R"
    assert row["category"] == "Rice, Pasta & Beans"
    assert row["dish"] == "Jollof Rice"
    assert row["size_code"] == "R"
    assert row["size_meaning"] == "Regular"
    assert row["hour"] == 12 and row["daypart"] == "Lunch"

    water = conv.df[conv.df["item_name"] == "WATER"].iloc[0]
    assert water["category"] == "Drinks"
    assert water["qty"] == 2.0 and water["unit_price"] == 750.0
    assert water["line_total"] == 1500.0

    evening = conv.df[conv.df["item_name"] == "FISHERMAN SOUP M"].iloc[0]
    assert evening["dish"] == "Fisherman Soup"
    assert evening["hour"] == 19 and evening["daypart"] == "Evening"


def test_raw_export_upload_checks_and_ingest_parity():
    raw = open(RAW_FIXTURE, "rb").read()
    report = analyse_bytes(raw)
    assert report.ok_to_continue is True
    assert report.source == "raw"
    assert report.summary["lines"] == 5
    assert report.summary["receipts"] == 3
    assert report.summary["revenue"] == 10_500.0
    assert report.canonical is not None
    assert any(c.title == "Raw POS export" and c.status == "note" for c in report.checks)

    # Receipt #3 prints 1,800 but its item line is 2,000: review, not hidden.
    mismatch = [c for c in report.checks if c.title == "Receipt totals"]
    assert mismatch and mismatch[0].status == "review"
    assert len(mismatch[0].rows) == 1
    assert mismatch[0].rows.iloc[0]["receipt"] == 3

    res = validate(RAW_FIXTURE)
    assert res.ok is True
    assert res.summary == {
        "rows": 5,
        "date_min": "2024-01-04",
        "date_max": "2024-01-06",
        "revenue": 10_500.0,
        "receipts": 3,
        "trading_days": 3,
    }
    assert any("V8" in w for w in res.warnings)

    res2 = validate_frame(report.canonical)
    assert res2.ok is True
    assert res2.summary["revenue"] == 10_500.0


def test_raw_export_receipt_tolerance_is_one_percent():
    text = open(RAW_FIXTURE, encoding="utf-8").read()
    # Receipt 1 line totals are 5,500. A 50 naira diff is under 1%; 60 is over.
    within = parse_raw_export(text.replace('"5,500.00"', '"5,550.00"'))
    assert len(within.receipt_mismatches) == 1  # only receipt 3 (11.1%)
    over = parse_raw_export(text.replace('"5,500.00"', '"5,440.00"'))
    assert sorted(over.receipt_mismatches["receipt"]) == [1, 3]


def test_raw_export_unreadable_rows_are_counted_not_dropped(tmp_path):
    text = open(RAW_FIXTURE, encoding="utf-8").read()
    lines = text.splitlines()
    # Insert a malformed row inside receipt 1 before its second item.
    lines.insert(6, ",,,999,,System,,BROKEN LINE WITHOUT NUMBERS,,,,,,,,")
    broken = tmp_path / "raw_broken.csv"
    broken.write_text("\n".join(lines) + "\n", encoding="utf-8")

    conv = parse_raw_export(broken.read_text(encoding="utf-8"))
    assert conv is not None
    assert len(conv.df) == 5
    assert conv.stats["unparsed_rows"] == 1
    assert conv.unparsed is not None and len(conv.unparsed) == 1
    assert conv.unparsed.iloc[0]["line"] == 7

    report = analyse_bytes(broken.read_bytes())
    assert report.ok_to_continue is False
    fix = [c for c in report.checks if c.title == "Unparsed rows"]
    assert fix and fix[0].status == "fix"
    assert fix[0].rows is not None and len(fix[0].rows) == 1

    res = validate(str(broken))
    assert res.ok is False
    assert any("could not be read" in msg for msg in res.blocking)


def test_excel_export_matches_csv_conversion_and_upload_checks():
    text = open(RAW_FIXTURE, encoding="utf-8").read()
    xlsx_bytes = open(RAW_XLSX_FIXTURE, "rb").read()
    assert is_xlsx_bytes(xlsx_bytes) is True
    assert is_xlsx_bytes(text.encode("utf-8")) is False

    csv_conv = parse_raw_export(text)
    xlsx_conv = parse_excel_export(xlsx_bytes)
    assert xlsx_conv is not None
    pd.testing.assert_frame_equal(
        csv_conv.df.reset_index(drop=True),
        xlsx_conv.df.reset_index(drop=True),
    )
    for key in (
        "receipt_rows",
        "receipts_with_items",
        "empty_receipt_rows",
        "item_rows",
        "footer_rows",
        "unparsed_rows",
        "footer_qty",
        "footer_total",
    ):
        assert xlsx_conv.stats[key] == csv_conv.stats[key]

    report = analyse_bytes(xlsx_bytes)
    assert report.ok_to_continue is True
    assert report.source == "raw"
    assert report.summary["lines"] == 5
    assert report.summary["receipts"] == 3
    assert report.summary["revenue"] == 10_500.0
    assert any(c.title == "Raw POS export" and c.status == "note" for c in report.checks)
    mismatch = [c for c in report.checks if c.title == "Receipt totals"]
    assert mismatch and mismatch[0].status == "review"
    assert mismatch[0].rows.iloc[0]["receipt"] == 3

    res = validate(RAW_XLSX_FIXTURE)
    assert res.ok is True
    assert res.summary == {
        "rows": 5,
        "date_min": "2024-01-04",
        "date_max": "2024-01-06",
        "revenue": 10_500.0,
        "receipts": 3,
        "trading_days": 3,
    }
    assert any("V8" in w for w in res.warnings)
    assert validate_frame(report.canonical).ok is True


def test_excel_falls_back_to_first_sheet_when_sales_detail_sheet_absent():
    wb = Workbook()
    ws = wb.active
    ws.title = "Export"
    ws.append(["Date", "Receipt #", "Receipt Type", "Full Name", "Qty Sold", "Total", "Payment", "Time", "No. of Items"])
    ws.append([
        datetime(2024, 2, 1), 1, "Sales", "", 1, 1200, "Cash", time(8, 15), 1,
    ])
    ws.append([5, "System", "TEA", 1, 1200])
    other = wb.create_sheet("Notes")
    other.append(["junk", "ignored"])
    buf = io.BytesIO()
    wb.save(buf)

    conv = parse_excel_export(buf.getvalue())
    assert conv is not None
    assert len(conv.df) == 1
    row = conv.df.iloc[0]
    assert row["date"] == "2024-02-01"
    assert row["time"] == "08:15:00"
    assert row["receipt_key"] == "2024-02-01-1"
    assert row["item_name"] == "TEA"
    assert row["unit_price"] == 1200.0
    assert row["hour"] == 8 and row["daypart"] == "Morning"


def test_excel_bad_rows_and_unreadable_workbooks_are_fix_checks(tmp_path):
    xlsx_bytes = open(RAW_XLSX_FIXTURE, "rb").read()
    wb = load_workbook(io.BytesIO(xlsx_bytes))
    ws = wb["Sales Detail"]
    ws["R9"] = "not a number"  # break the WATER item's unit price
    broken_path = tmp_path / "raw_broken.xlsx"
    wb.save(broken_path)
    wb.close()

    conv = parse_excel_export(broken_path.read_bytes())
    assert conv is not None
    assert len(conv.df) == 4
    assert conv.stats["unparsed_rows"] == 1
    assert conv.unparsed is not None and len(conv.unparsed) == 1
    assert conv.unparsed.iloc[0]["line"] == 9

    report = analyse_bytes(broken_path.read_bytes())
    assert report.ok_to_continue is False
    fix = [c for c in report.checks if c.title == "Unparsed rows"]
    assert fix and fix[0].status == "fix"
    assert fix[0].rows is not None and len(fix[0].rows) == 1

    res = validate(str(broken_path))
    assert res.ok is False
    assert any("could not be read" in msg for msg in res.blocking)

    bad_zip = analyse_bytes(b"PK\x03\x04this-is-not-a-workbook")
    assert bad_zip.ok_to_continue is False
    assert bad_zip.checks[0].status == "fix"
    assert bad_zip.checks[0].title == "Excel file"

    wb2 = Workbook()
    wb2.active.title = "Sales Detail"
    wb2.active["A1"] = "not a sales detail report"
    buf = io.BytesIO()
    wb2.save(buf)
    no_layout = analyse_bytes(buf.getvalue())
    assert no_layout.ok_to_continue is False
    assert no_layout.checks[0].status == "fix"
    assert no_layout.checks[0].title == "Excel format"
