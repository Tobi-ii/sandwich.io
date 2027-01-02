"""M5 - reporting and export (PRD 15 M5)."""

from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
import json
import os
import re
import sys
import time

import numpy as np
import pandas as pd
from pypdf import PdfReader
import pytest

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT = os.path.abspath(os.path.join(SCRIPTS, ".."))
APP_DIR = os.path.join(ROOT, "3_App")
sys.path.insert(0, SCRIPTS)
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import metrics as M  # noqa: E402
import reporting as R  # noqa: E402
from dashboard import (  # noqa: E402
    PAGE_NAMES,
    build_page_data,
    menu_data,
)
from demo_data import build_demo_data  # noqa: E402
from filters import FilterContext, apply_filters  # noqa: E402
from schema import add_derived, load_sales  # noqa: E402

BASELINE_PATH = os.path.join(ROOT, "0_Inputs", "PowerBI_Sales.csv")
EXPENSES_PATH = os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx")
GOLDEN_PATH = os.path.join(ROOT, "0_Inputs", "golden_2024.json")
FIXED_TS = datetime(2026, 12, 22, 15, 30, 0)
EXPECTED_PAGES = ("Overview", "Sales", "Menu", "Customers", "Operations", "Profitability")


@pytest.fixture(scope="module")
def sales2024():
    df = add_derived(load_sales(BASELINE_PATH))
    df["unit_cost"] = np.nan  # baseline: 0% coverage, gated profit
    return df


@pytest.fixture(scope="module")
def expenses2024():
    return pd.read_excel(EXPENSES_PATH, sheet_name="Expenses")


@pytest.fixture(scope="module")
def golden():
    with open(GOLDEN_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def _pdf_pages(pdf_bytes: bytes) -> list[str]:
    reader = PdfReader(BytesIO(pdf_bytes))
    return [page.extract_text() or "" for page in reader.pages]


def _norm(text: str) -> str:
    return " ".join(str(text).split())


def _build_snapshots(df, expenses, ctx=None, measures=None):
    m = measures if measures is not None else M.all_measures(df, expenses, ctx)
    snapshots = {
        page: build_page_data(page, df, expenses, ctx, measures=m)
        for page in PAGE_NAMES
    }
    return m, snapshots


def test_5_1_pdf_has_six_pages_in_order_with_filters_and_timestamp(
    sales2024, expenses2024
):
    ctx = FilterContext(
        date_start=date(2024, 6, 1),
        date_end=date(2024, 6, 30),
        categories=["Proteins"],
        payments=["Cash"],
    )
    filtered = apply_filters(sales2024, ctx)
    pdf = R.build_report_pdf(
        filtered, expenses2024, ctx,
        restaurant_name="Demo Restaurant", generated_at=FIXED_TS,
    )
    assert pdf.startswith(b"%PDF-")
    pages = _pdf_pages(pdf)
    assert len(pages) == 6
    filter_text = R.describe_filters(ctx)
    assert "Date range: 2024-06-01 to 2024-06-30" in filter_text
    assert "Category: Proteins" in filter_text
    assert "Payment: Cash" in filter_text
    for index, (page_name, text) in enumerate(zip(EXPECTED_PAGES, pages), start=1):
        flat = _norm(text)
        assert page_name in _norm(text[:180])
        assert R.PAGE_QUESTIONS[page_name] in flat
        assert f"Filters: {filter_text}" in flat
        assert "Generated: 2026-12-22 15:30:00" in flat
        assert "Restaurant: Demo Restaurant" in flat
        assert f"Page {index} of 6" in flat
        # No later page's question leaks onto this page.
        for other in EXPECTED_PAGES:
            if other != page_name:
                assert R.PAGE_QUESTIONS[other] not in flat


def test_5_1_no_filter_description_and_unlocked_profitability_report():
    df, ex = build_demo_data()
    pdf = R.build_report_pdf(
        df, ex, None,
        restaurant_name="Demo Restaurant", generated_at=FIXED_TS,
    )
    pages = _pdf_pages(pdf)
    assert len(pages) == 6
    assert "Filters: None (all data)" in pages[0]
    # Demo data is fully costed: profit values are present, not gated dashes.
    profit_page = pages[5]
    assert "Gross Profit" in profit_page and "Net Profit" in profit_page
    assert "Locked until 95.00% cost coverage" not in profit_page
    assert "100.00%" in profit_page


def test_5_2_pdf_headline_numbers_equal_screen(
    sales2024, expenses2024, golden
):
    ctx = FilterContext(categories=["Proteins"], payments=["Debit Card"])
    filtered = apply_filters(sales2024, ctx)
    m, snapshots = _build_snapshots(filtered, expenses2024, ctx)
    pdf = R.build_report_pdf(
        filtered, expenses2024, ctx,
        restaurant_name="Demo Restaurant",
        generated_at=FIXED_TS,
        measures=m,
        page_data=snapshots,
    )
    pages = _pdf_pages(pdf)
    assert len(pages) == 6

    # Every on-screen KPI card value for each page is present on that PDF page.
    for page_name, text in zip(EXPECTED_PAGES, pages):
        flat = _norm(text)
        cards = R.page_kpi_cards(page_name, snapshots[page_name], m, ctx)
        assert cards
        for card in cards:
            value = _norm(str(card["value"]))
            assert value in flat, (page_name, card["label"], value)

    # Six explicit screen headline numbers match the PDF on the full baseline.
    full_m, full_snapshots = _build_snapshots(sales2024, expenses2024, None)
    full_pdf = R.build_report_pdf(
        sales2024, expenses2024, None,
        restaurant_name="Demo Restaurant",
        generated_at=FIXED_TS,
        measures=full_m,
        page_data=full_snapshots,
    )
    full_pages = _pdf_pages(full_pdf)
    headlines = {
        "Overview": R.format_money(golden["revenue"]),
        "Sales": f"{golden['units']:,.0f}",
        "Menu": R.format_money(golden["menu_income"]),
        "Customers": f"{golden['receipts']:,}",
        "Operations": f"{golden['trading_days']:,}",
        "Profitability": R.format_money(golden["opex"]),
    }
    assert headlines["Overview"] == "\u20a699,142,030"
    assert headlines["Sales"] == "46,617"
    assert headlines["Menu"] == "\u20a695,398,050"
    assert headlines["Customers"] == "9,267"
    assert headlines["Operations"] == "353"
    assert headlines["Profitability"] == "\u20a612,440,000"
    for page_name, expected in headlines.items():
        page_index = EXPECTED_PAGES.index(page_name)
        assert expected in _norm(full_pages[page_index]), (page_name, expected)
        cards = R.page_kpi_cards(
            page_name, full_snapshots[page_name], full_m, None
        )
        assert expected in {str(card["value"]) for card in cards}


def test_5_2_ui_screen_and_pdf_values_match(tmp_path, monkeypatch, sales2024, expenses2024):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("SANDWICH_DB", str(tmp_path / "m5_ui.db"))
    app = os.path.join(APP_DIR, "app.py")
    at = AppTest.from_file(app, default_timeout=120)
    at.run()
    at.session_state["page"] = "Workspace"
    at.session_state["authed"] = True
    at.session_state["user"] = "M5 Tester"
    at.session_state["plan"] = "Growth"
    at.session_state["raw"] = b"baseline"
    at.session_state["name"] = "PowerBI_Sales.csv"
    at.session_state["size"] = 8
    at.session_state["fhash"] = "m5fixture"
    at.session_state["uploaded_df"] = sales2024
    at.session_state["uploaded_ex"] = expenses2024
    at.session_state["step"] = 3
    at.session_state["begun"] = True
    at.run()
    assert not at.exception, [e.value for e in at.exception]

    # Dashboard renders one selected page at a time (button nav + custom chart pages).
    page_markdown = {}
    page_labels = {}
    for page_name in EXPECTED_PAGES:
        at.session_state["dash_page"] = page_name
        at.run()
        assert not at.exception, [e.value for e in at.exception]
        page_markdown[page_name] = "\n".join(m.value for m in at.markdown)
        page_labels[page_name] = [b.label for b in at.get("download_button")]

    overview_labels = page_labels["Overview"]
    assert "Download six-page PDF" in overview_labels
    assert "Download sales CSV" in overview_labels
    assert "Download ranked menu CSV" in overview_labels
    assert "Download ranked menu CSV" in page_labels["Menu"]

    m, snapshots = _build_snapshots(sales2024, expenses2024, None)
    pdf = R.build_report_pdf(
        sales2024, expenses2024, None,
        restaurant_name="M5 Tester",
        generated_at=FIXED_TS,
        measures=m,
        page_data=snapshots,
    )
    pages = _pdf_pages(pdf)
    for page_name, text in zip(EXPECTED_PAGES, pages):
        flat = _norm(text)
        markdown = page_markdown[page_name]
        for card in R.page_kpi_cards(page_name, snapshots[page_name], m, None):
            value = _norm(str(card["value"]))
            assert value in _norm(markdown), (page_name, card["label"], value)
            assert value in flat, (page_name, card["label"], value)


def test_5_3_pdf_speed_and_size(sales2024, expenses2024):
    started = time.perf_counter()
    pdf = R.build_report_pdf(
        sales2024, expenses2024, None,
        restaurant_name="Demo Restaurant", generated_at=FIXED_TS,
    )
    elapsed = time.perf_counter() - started
    assert elapsed <= 15.0, elapsed
    assert len(pdf) <= 10 * 1024 * 1024
    assert len(_pdf_pages(pdf)) == 6


def test_5_4_csv_fidelity_and_export_names(sales2024, expenses2024):
    ctx = FilterContext(
        date_start=date(2024, 3, 1),
        date_end=date(2024, 3, 31),
        categories=["Proteins"],
    )
    filtered = apply_filters(sales2024, ctx)
    base = R.export_basename("Demo Restaurant", filtered, ctx, FIXED_TS)
    assert re.fullmatch(
        r"sandwich_demo_restaurant_\d{8}_\d{8}_20261222_153000", base
    )
    sales_name = R.export_filename("sales", "Demo Restaurant", filtered, ctx, FIXED_TS)
    ranked_name = R.export_filename("ranked_menu", "Demo Restaurant", filtered, ctx, FIXED_TS)
    pdf_name = R.export_filename("pdf", "Demo Restaurant", filtered, ctx, FIXED_TS)
    assert sales_name == base + "_sales.csv"
    assert ranked_name == base + "_ranked_menu.csv"
    assert pdf_name == base + ".pdf"
    assert base.startswith("sandwich_demo_restaurant_20240301_20240331_")

    # Sales CSV row count and revenue equal the filtered table.
    sales_csv = R.build_sales_csv(filtered)
    parsed_sales = pd.read_csv(BytesIO(sales_csv))
    assert len(parsed_sales) == len(filtered)
    assert parsed_sales["line_total"].sum() == pytest.approx(
        float(filtered["line_total"].sum()), abs=0.01
    )
    assert parsed_sales["line_total"].sum() == pytest.approx(
        M.revenue(filtered), abs=0.01
    )
    assert set(["date", "receipt_key", "category", "payment", "line_total"]).issubset(
        parsed_sales.columns
    )

    # Ranked-menu CSV matches the currently filtered ranked menu table.
    m, snapshots = _build_snapshots(filtered, expenses2024, ctx)
    ranked = snapshots["Menu"]["ranked_menu"]
    ranked_csv = R.build_ranked_menu_csv(ranked)
    parsed_ranked = pd.read_csv(BytesIO(ranked_csv))
    assert len(parsed_ranked) == len(ranked)
    assert list(parsed_ranked.columns) == [
        "Menu Rank", "Dish", "Category", "Menu Income",
        "Menu Units", "Avg Menu Price", "Menu Share",
    ]
    assert parsed_ranked["Menu Income"].sum() == pytest.approx(
        float(ranked["Menu Income"].sum()), abs=0.01
    )
    assert parsed_ranked["Menu Income"].sum() == pytest.approx(
        m["Menu Income"], abs=0.01
    )
    assert parsed_ranked["Menu Units"].sum() == pytest.approx(m["Menu Units"], abs=0.01)
    assert parsed_ranked["Menu Share"].sum() == pytest.approx(1.0, abs=1e-9)


def test_5_5_failed_export_keeps_data_and_shows_error(
    tmp_path, monkeypatch, sales2024, expenses2024
):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("SANDWICH_DB", str(tmp_path / "m5_fail.db"))
    app = os.path.join(APP_DIR, "app.py")
    at = AppTest.from_file(app, default_timeout=120)
    at.run()
    at.session_state["page"] = "Workspace"
    at.session_state["authed"] = True
    at.session_state["user"] = "M5 Tester"
    at.session_state["plan"] = "Growth"
    at.session_state["raw"] = b"baseline"
    at.session_state["name"] = "PowerBI_Sales.csv"
    at.session_state["size"] = 8
    at.session_state["fhash"] = "m5fail"
    at.session_state["uploaded_df"] = sales2024
    at.session_state["uploaded_ex"] = expenses2024
    at.session_state["step"] = 3
    at.session_state["begun"] = True
    at.run()
    assert not at.exception
    before_len = len(at.session_state["uploaded_df"])
    before_rev = float(at.session_state["uploaded_df"]["line_total"].sum())

    original = R.build_report_pdf

    def boom(*args, **kwargs):
        raise RuntimeError("simulated PDF failure")

    monkeypatch.setattr(R, "build_report_pdf", boom)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    errors = [e.value for e in at.error]
    assert any("Could not build the PDF export" in e for e in errors), errors
    assert any("data is unchanged" in e for e in errors), errors
    assert len(at.session_state["uploaded_df"]) == before_len
    assert float(at.session_state["uploaded_df"]["line_total"].sum()) == pytest.approx(before_rev)
    assert len(at.session_state["uploaded_ex"]) == len(expenses2024)
    labels = [b.label for b in at.get("download_button")]
    assert "Download six-page PDF" not in labels
    assert "Download sales CSV" in labels  # independent exports still work
    assert "Download ranked menu CSV" in labels

    # Recovering from the failure restores the PDF export.
    monkeypatch.setattr(R, "build_report_pdf", original)
    at.run()
    assert not at.exception
    assert not any("Could not build the PDF export" in e.value for e in at.error)
    labels = [b.label for b in at.get("download_button")]
    assert "Download six-page PDF" in labels

    # Direct builder failure does not mutate the input data.
    snapshot = sales2024.copy(deep=True)
    with pytest.raises(KeyError):
        R.build_report_pdf(
            sales2024, expenses2024, None,
            page_data={"Overview": {}},
        )
    pd.testing.assert_frame_equal(sales2024, snapshot)


def test_5_5_export_controls_absent_for_logged_out_and_empty_state(
    tmp_path, monkeypatch, sales2024, expenses2024
):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("SANDWICH_DB", str(tmp_path / "m5_empty.db"))
    app = os.path.join(APP_DIR, "app.py")
    at = AppTest.from_file(app, default_timeout=120)
    at.run()
    for button in at.button:
        if button.label == "Explore live analytics \u2192":
            button.click()
            break
    at.run()
    assert not at.exception
    # Zero-row filter combination: empty state replaces the dashboard/export bar.
    at.multiselect(key="sel_Categories").select("Drinks")
    at.multiselect(key="sel_Dayparts").select("Morning")
    at.multiselect(key="sel_Payments").select("Cash")
    at.multiselect(key="sel_Weekdays").select("Monday")
    at.run()
    assert not at.exception
    assert [i.value for i in at.info] == ["No data available"]
    assert not any(
        b.label in {
            "Download six-page PDF", "Download sales CSV", "Download ranked menu CSV",
        }
        for b in at.get("download_button")
    )
