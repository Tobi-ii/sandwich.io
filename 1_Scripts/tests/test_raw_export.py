"""Raw QuickBooks POS Sales Detail imports."""
from __future__ import annotations

import os
import sys

import pandas as pd

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT = os.path.abspath(os.path.join(SCRIPTS, ".."))
sys.path.insert(0, SCRIPTS)

from ingest import validate, validate_frame  # noqa: E402
from raw_export import is_raw_export, parse_raw_export  # noqa: E402
from schema import SALES_COLUMNS  # noqa: E402
from upload_checks import analyse_bytes  # noqa: E402

RAW_FIXTURE = os.path.join(SCRIPTS, "tests", "fixtures", "raw_pos_export.csv")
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
