"""M1 — ingestion, validation, encoding and re-upload checks."""

import os
import sys
import time

import pandas as pd
import pytest

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT = os.path.abspath(os.path.join(SCRIPTS, ".."))
sys.path.insert(0, SCRIPTS)

from ingest import validate, validate_frame, same_period  # noqa: E402
from upload_checks import analyse_bytes, add_blocking_checks  # noqa: E402

BASELINE = os.path.join(ROOT, "0_Inputs", "PowerBI_Sales.csv")
FIXTURES = os.path.join(SCRIPTS, "tests", "fixtures")

BAD_FIXTURES = {
    "bad_date.csv": ("dates", "date"),
    "bad_empty.csv": ("empty", "file"),
    "bad_header_only.csv": ("no sales lines", "file"),
    "bad_hour.csv": ("V7", "hour"),
    "bad_latin1.csv": ("UTF-8", "latin-1"),
    "bad_missing_col.csv": ("required columns", "line_total"),
    "bad_qty.csv": ("V4", "qty"),
    "bad_receipt_key.csv": ("V5", "receipt_key"),
}


def _ui_report(path):
    """Mirror the upload screen: pre-checks, then ingest validation if it passes."""
    with open(path, "rb") as fh:
        raw = fh.read()
    report = analyse_bytes(raw)
    if report.ok_to_continue:
        res = validate(path)
        if not res.ok:
            add_blocking_checks(report, res.blocking)
    return report


@pytest.mark.parametrize("name", sorted(BAD_FIXTURES))
def test_1_2_bad_fixtures_rejected_with_rule_and_column(name):
    path = os.path.join(FIXTURES, name)
    res = validate(path)
    assert res.ok is False
    assert res.blocking, f"{name} produced no blocking reason"

    report = _ui_report(path)
    assert report.ok_to_continue is False
    fixes = [c for c in report.checks if c.status == "fix"]
    assert fixes, f"{name} was not rejected on the upload screen"
    text = " ".join((c.title + " " + c.detail) for c in fixes).lower()
    rule, column = BAD_FIXTURES[name]
    assert rule.lower() in text, (name, rule, text)
    assert column.lower() in text, (name, column, text)


def test_1_1_happy_path_uploads_and_summarises_under_15s():
    with open(BASELINE, "rb") as fh:
        raw = fh.read()
    start = time.perf_counter()
    report = analyse_bytes(raw)
    res = validate(BASELINE)
    elapsed = time.perf_counter() - start

    assert elapsed < 15.0, f"baseline took {elapsed:.2f}s"
    assert report.ok_to_continue is True
    assert res.ok is True
    assert report.summary["lines"] == 33_222
    assert res.summary["rows"] == 33_222


def test_1_3_nothing_silently_dropped(tmp_path):
    base = pd.read_csv(BASELINE).head(5)
    dup = pd.concat([base, base.iloc[[0]]], ignore_index=True)
    path = tmp_path / "dups.csv"
    dup.to_csv(path, index=False)

    report = analyse_bytes(path.read_bytes())
    res = validate(str(path))
    assert res.ok is True
    assert res.summary["rows"] == 6
    assert report.summary["lines"] == 6
    repeated = [c for c in report.checks if c.title == "Repeated lines"]
    assert repeated and repeated[0].status == "review"
    assert repeated[0].rows is not None
    assert len(repeated[0].rows) == 2


def test_1_4_summary_matches_m0_baseline():
    report = analyse_bytes(open(BASELINE, "rb").read())
    res = validate(BASELINE)
    assert report.summary["revenue"] == 99_142_030.0
    assert report.summary["lines"] == 33_222
    assert report.summary["receipts"] == 9_267
    assert report.summary["days_with_sales"] == 353
    assert str(report.summary["first"].date()) == "2024-01-04"
    assert str(report.summary["last"].date()) == "2024-12-23"
    assert res.summary == {
        "rows": 33_222, "date_min": "2024-01-04", "date_max": "2024-12-23",
        "revenue": 99_142_030.0, "receipts": 9_267, "trading_days": 353,
    }


def _sample_frame():
    df = pd.read_csv(BASELINE).head(5).copy()
    df.loc[0, "item_name"] = "Caf\u00e9 Special"
    return df


def test_1_5_encoding_utf8_and_bom_accepted_latin1_rejected(tmp_path):
    df = _sample_frame()
    utf8 = tmp_path / "utf8.csv"
    bom = tmp_path / "utf8_bom.csv"
    latin1 = tmp_path / "latin1.csv"
    df.to_csv(utf8, index=False, encoding="utf-8")
    df.to_csv(bom, index=False, encoding="utf-8-sig")
    df.to_csv(latin1, index=False, encoding="latin-1")

    assert validate(str(utf8)).ok is True
    assert validate(str(bom)).ok is True
    assert analyse_bytes(utf8.read_bytes()).ok_to_continue is True
    assert analyse_bytes(bom.read_bytes()).ok_to_continue is True

    bad = validate(str(latin1))
    assert bad.ok is False
    msg = " ".join(bad.blocking).lower()
    assert "utf-8" in msg and "re-export" in msg and "latin-1" in msg
    rep = analyse_bytes(latin1.read_bytes())
    assert rep.ok_to_continue is False
    assert any(c.status == "fix" and "utf-8" in c.detail.lower() for c in rep.checks)


def test_1_6_same_period_reupload_is_detected():
    jan = (pd.Timestamp("2024-01-04"), pd.Timestamp("2024-12-23"))
    assert same_period(jan, jan) is True
    assert same_period(jan, (pd.Timestamp("2024-01-04"), pd.Timestamp("2024-06-30"))) is False
    assert same_period(None, jan) is False
    assert same_period(jan, None) is False


def test_ui_frame_validation_reports_missing_optional_canonical_columns():
    # The upload checks only need six columns, so a tidy file missing e.g.
    # `hour` passes analyse() and is then stopped by V1 frame validation.
    frame = pd.read_csv(BASELINE).head(5).drop(columns=["hour"])
    report = analyse_bytes(frame.to_csv(index=False).encode("utf-8"))
    assert report.ok_to_continue is True
    assert report.canonical is not None

    res = validate_frame(report.canonical)
    assert res.ok is False
    assert any("V1" in msg and "hour" in msg for msg in res.blocking)
