"""M4 - six dashboard pages and shared filters (PRD 15 M4)."""

from __future__ import annotations

from datetime import date
import json
import os
import sys
import time

import numpy as np
import pandas as pd
import pytest

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT = os.path.abspath(os.path.join(SCRIPTS, ".."))
APP_DIR = os.path.join(ROOT, "3_App")
sys.path.insert(0, SCRIPTS)
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import metrics as M  # noqa: E402
from dashboard import (  # noqa: E402
    PAGE_BUILDERS,
    PAGE_NAMES,
    build_page_data,
    customers_data,
    menu_data,
    operations_data,
    overview_data,
    profitability_data,
    sales_data,
)
from filters import FilterContext, apply_filters, filter_options  # noqa: E402
from schema import add_derived, load_sales  # noqa: E402
from theme import COLORS  # noqa: E402
from ui_components import heatmap_figure, peak_figure  # noqa: E402

BASELINE_PATH = os.path.join(ROOT, "0_Inputs", "PowerBI_Sales.csv")
EXPENSES_PATH = os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx")
GOLDEN_PATH = os.path.join(ROOT, "0_Inputs", "golden_2024.json")

EXPECTED_PAGES = ("Overview", "Sales", "Menu", "Customers", "Operations", "Profitability")
QUESTION_TEXTS = {
    "Overview": "How is the restaurant performing?",
    "Sales": "Where is revenue coming from?",
    "Menu": "Which products are performing?",
    "Customers": "Who is buying?",
    "Operations": "When and how is the restaurant operating?",
    "Profitability": "How much is the business actually making?",
}
VISUALS = {
    "Overview": ["revenue_by_month", "revenue_by_category", "revenue_by_payment", "top_dishes"],
    "Sales": [
        "revenue_by_category", "revenue_by_dish", "revenue_by_payment",
        "revenue_by_daypart", "category_payment_matrix",
    ],
    "Menu": ["top_income_series", "top_by_units", "ranked_menu"],
    "Customers": ["receipts_by_payment", "avg_ticket_by_daypart", "ticket_distribution"],
    "Operations": [
        "weekday_per_trading_day", "revenue_by_hour",
        "weekday_hour_heatmap", "daypart_summary",
    ],
    "Profitability": ["pnl_by_month", "opex_by_category"],
}
FILTER_CASES = {
    "date_range": FilterContext(date_start=date(2024, 6, 1), date_end=date(2024, 6, 30)),
    "category": FilterContext(categories=["Proteins"]),
    "payment": FilterContext(payments=["Cash"]),
    "daypart": FilterContext(dayparts=["Lunch"]),
    "weekday": FilterContext(weekdays=["Monday"]),
}


@pytest.fixture(scope="module")
def sales2024():
    df = add_derived(load_sales(BASELINE_PATH))
    df["unit_cost"] = np.nan  # baseline has no costs -> 0% coverage / gated profit
    return df


@pytest.fixture(scope="module")
def expenses2024():
    return pd.read_excel(EXPENSES_PATH, sheet_name="Expenses")


@pytest.fixture(scope="module")
def golden():
    with open(GOLDEN_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def _same(a, b) -> bool:
    if isinstance(a, pd.DataFrame) and isinstance(b, pd.DataFrame):
        return a.equals(b)
    if isinstance(a, pd.Series) and isinstance(b, pd.Series):
        return a.equals(b)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    try:
        if pd.isna(a) and pd.isna(b):
            return True
    except (TypeError, ValueError):
        pass
    return a == b


def test_4_1_six_pages_render_expected_visuals_on_2024_data(
    sales2024, expenses2024, golden
):
    assert PAGE_NAMES == EXPECTED_PAGES
    assert set(PAGE_BUILDERS) == set(EXPECTED_PAGES)

    overview = overview_data(sales2024, expenses2024)
    sales = sales_data(sales2024, expenses2024)
    menu = menu_data(sales2024, expenses2024)
    customers = customers_data(sales2024, expenses2024)
    operations = operations_data(sales2024, expenses2024)
    profit = profitability_data(sales2024, expenses2024)

    # Overview
    assert overview["measures"]["Revenue"] == pytest.approx(golden["revenue"], abs=0.01)
    assert overview["measures"]["Receipts"] == golden["receipts"]
    assert overview["measures"]["Avg Ticket"] == pytest.approx(golden["avg_ticket"], abs=0.01)
    assert overview["measures"]["Revenue per Trading Day"] == pytest.approx(
        golden["revenue_per_trading_day"], abs=0.01
    )
    assert "0%" in overview["measures"]["Cost Status"]
    assert len(overview["revenue_by_month"]) == 12
    assert len(overview["revenue_by_category"]) == 7
    assert "Other" in overview["revenue_by_category"].index
    for key, value in golden["revenue_by_payment"].items():
        assert overview["revenue_by_payment"][key] == pytest.approx(value, abs=0.01)
    assert len(overview["top_dishes"]) == 8
    assert overview["top_dishes"]["Menu Rank"].is_monotonic_increasing

    # Sales
    assert sales["measures"]["Revenue"] == pytest.approx(golden["revenue"], abs=0.01)
    assert sales["measures"]["Units Sold"] == pytest.approx(golden["units"], abs=0.01)
    assert sales["avg_selling_price"] == pytest.approx(golden["avg_selling_price"], abs=0.01)
    assert len(sales["revenue_by_category"]) == len(golden["revenue_by_category"])
    for key, value in golden["revenue_by_category"].items():
        assert sales["revenue_by_category"][key] == pytest.approx(value, abs=0.01)
    for key, value in golden["revenue_by_daypart"].items():
        assert sales["revenue_by_daypart"][key] == pytest.approx(value, abs=0.01)
    assert len(sales["revenue_by_dish"]) == 8
    assert sales["revenue_by_dish"].iloc[0] == pytest.approx(
        golden["top_dishes_by_revenue"]["Fisherman Soup"], abs=0.01
    )
    assert set(sales["category_payment_matrix"].columns) == {"Cash", "Debit Card", "Total"}

    # Menu
    assert menu["measures"]["Menu Income"] == pytest.approx(golden["menu_income"], abs=0.01)
    assert menu["measures"]["Menu Units"] == pytest.approx(golden["menu_units"], abs=0.01)
    assert len(menu["top_income_series"]) == 8
    assert len(menu["top_by_units"]) == 8
    ranked = menu["ranked_menu"]
    assert len(ranked) == golden["menu_dishes"]
    assert list(ranked.columns) == [
        "Menu Rank", "Dish", "Category", "Menu Income",
        "Menu Units", "Avg Menu Price", "Menu Share",
    ]
    assert ranked["Menu Income"].sum() == pytest.approx(golden["menu_income"], abs=0.01)
    assert ranked["Menu Units"].sum() == pytest.approx(golden["menu_units"], abs=0.01)
    assert ranked["Menu Share"].sum() == pytest.approx(1.0, abs=1e-9)

    # Customers
    assert customers["measures"]["Receipts"] == golden["receipts"]
    assert customers["items_per_receipt"] == pytest.approx(golden["items_per_receipt"], abs=1e-6)
    assert customers["measures"]["Menu Items per Receipt"] == pytest.approx(
        golden["menu_items_per_receipt"], abs=1e-6
    )
    assert customers["receipts_by_payment"].sum() == golden["receipts"]
    assert not customers["avg_ticket_by_daypart"].empty
    dist = customers["ticket_distribution"]
    assert len(dist) == 10
    assert dist["receipts"].sum() == golden["receipts"]

    # Operations
    assert operations["measures"]["Trading Days"] == golden["trading_days"]
    assert operations["measures"]["Best Weekday"] == "Saturday"
    assert operations["measures"]["Peak Hour"] == "8pm"
    assert list(operations["weekday_per_trading_day"].index) == [
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    ]
    for key, value in golden["revenue_per_trading_day_by_weekday"].items():
        assert operations["weekday_per_trading_day"][key] == pytest.approx(value, abs=0.01)
    assert list(operations["revenue_by_hour"].index) == list(range(8, 23))
    for hour, value in golden["revenue_by_hour"].items():
        assert operations["revenue_by_hour"][int(hour)] == pytest.approx(value, abs=0.01)
    assert operations["weekday_hour_heatmap"].shape == (7, 15)
    assert len(operations["daypart_summary"]) == 4
    assert operations["outside_hours"] == {"lines": 0, "revenue": 0.0}

    # Profitability (baseline 0% coverage: Revenue/OPEX visible, profit gated)
    assert profit["measures"]["Revenue"] == pytest.approx(golden["revenue"], abs=0.01)
    assert profit["measures"]["OPEX"] == pytest.approx(golden["opex"], abs=0.01)
    assert profit["measures"]["After OPEX, before food cost"] == pytest.approx(
        golden["after_opex_before_food"], abs=0.01
    )
    assert profit["measures"]["Cost Coverage %"] == 0.0
    assert profit["measures"]["Gross Profit"] is None
    assert profit["measures"]["Net Profit"] is None
    pnl = profit["pnl_by_month"]
    assert len(pnl) == 12
    assert pnl["Revenue"].sum() == pytest.approx(golden["revenue"], abs=0.01)
    assert pnl["OPEX"].sum() == pytest.approx(golden["opex"], abs=0.01)
    assert pnl["COGS"].isna().all()
    assert pnl["Gross Profit"].isna().all()
    assert pnl["Net Profit"].isna().all()
    assert profit["net_profit_by_month"] is None
    assert profit["opex_by_category"].sum() == pytest.approx(golden["opex"], abs=0.01)


def test_4_1_ui_renders_all_six_pages_on_2024_data(tmp_path, monkeypatch, sales2024, expenses2024):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("SANDWICH_DB", str(tmp_path / "m4_ui.db"))
    app = os.path.join(APP_DIR, "app.py")
    at = AppTest.from_file(app, default_timeout=120)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    at.session_state["page"] = "Workspace"
    at.session_state["authed"] = True
    at.session_state["user"] = "M4 Tester"
    at.session_state["plan"] = "Growth"
    at.session_state["raw"] = b"baseline"
    at.session_state["name"] = "PowerBI_Sales.csv"
    at.session_state["size"] = 8
    at.session_state["fhash"] = "m4fixture"
    at.session_state["uploaded_df"] = sales2024
    at.session_state["uploaded_ex"] = expenses2024
    at.session_state["step"] = 3
    at.session_state["begun"] = True
    at.run()

    assert not at.exception, [e.value for e in at.exception]
    # Button-based dashboard nav (built-in pages + '+' custom chart page).
    nav_labels = [b.label for b in at.button if b.label in list(EXPECTED_PAGES) or b.label == "+"]
    # top nav may also include 'Customers'; assert dashboard page sequence exists.
    assert "+" in nav_labels
    # find the contiguous expected-pages sequence
    seq = [l for l in nav_labels if l in EXPECTED_PAGES or l == "+"]
    # remove a leading top-nav Customers if it appears before Overview
    if seq and seq[0] == "Customers" and "Overview" in seq:
        seq = seq[1:]
    assert seq[:6] == list(EXPECTED_PAGES)

    all_markdown = []
    all_captions = []
    plot_count = 0
    download_labels = []
    for page_name in EXPECTED_PAGES:
        at.session_state["dash_page"] = page_name
        at.run()
        assert not at.exception, [e.value for e in at.exception]
        page_md = "\n".join(m.value for m in at.markdown)
        all_markdown.append(page_md)
        all_captions.extend(c.value for c in at.caption)
        plot_count += len(at.get("plotly_chart"))
        download_labels.extend(b.label for b in at.get("download_button"))
        assert f'<div class="page-question">{QUESTION_TEXTS[page_name]}</div>' in page_md

    markdown = "\n".join(all_markdown)
    # All six pages produced charts or tables (gated Net profit is an empty-state card).
    assert plot_count >= 15
    assert "Download ranked menu CSV" in download_labels
    joined_captions = " ".join(all_captions)
    assert "Locked until cost coverage reaches 95.00%." in joined_captions
    assert "Gated cells below 95.00% cost coverage render as \u2014." in joined_captions
    # Same Revenue measure appears on Overview, Sales and Profitability with the same value.
    assert markdown.count("\u20a699,142,030") == 3


def test_4_2_filter_application_and_net_profit_blocking(sales2024):
    options = filter_options(sales2024)
    assert options["date_min"] == date(2024, 1, 4)
    assert options["date_max"] == date(2024, 12, 23)
    assert len(options["categories"]) == 11
    assert options["payments"] == ["Cash", "Debit Card"]
    assert options["dayparts"] == ["Afternoon", "Evening", "Lunch", "Morning"]
    assert options["weekdays"] == [
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    ]

    for name, ctx in FILTER_CASES.items():
        filtered = apply_filters(sales2024, ctx)
        assert not filtered.empty, name
        assert len(filtered) < len(sales2024), name
        if ctx.date_start:
            dates = pd.to_datetime(filtered["date"]).dt.date
            assert dates.min() >= ctx.date_start
            assert dates.max() <= ctx.date_end
        if ctx.categories:
            assert set(filtered["category"]) == set(ctx.categories)
        if ctx.payments:
            assert set(filtered["payment"]) == set(ctx.payments)
        if ctx.dayparts:
            assert set(filtered["daypart"]) == set(ctx.dayparts)
        if ctx.weekdays:
            assert set(filtered["weekday"]) == set(ctx.weekdays)

    combined = FilterContext(
        date_start=date(2024, 1, 1), date_end=date(2024, 12, 31),
        categories=["Proteins"], payments=["Debit Card"], dayparts=["Lunch"],
        weekdays=["Monday"],
    )
    filtered = apply_filters(sales2024, combined)
    assert not filtered.empty
    assert set(filtered["category"]) == {"Proteins"}
    assert set(filtered["payment"]) == {"Debit Card"}
    assert set(filtered["daypart"]) == {"Lunch"}
    assert set(filtered["weekday"]) == {"Monday"}

    assert FilterContext().blocks_net_profit() is False
    assert FilterContext(date_start=date(2024, 1, 1)).blocks_net_profit() is False
    assert FilterContext(weekdays=["Monday"]).blocks_net_profit() is False
    for ctx in (
        FilterContext(categories=["Proteins"]),
        FilterContext(payments=["Cash"]),
        FilterContext(dayparts=["Lunch"]),
    ):
        assert ctx.blocks_net_profit() is True
    assert FilterContext(categories=["Proteins"]).blocking_labels() == ["Category"]


def test_4_2_filter_propagation_six_pages_times_five_filters(sales2024, expenses2024):
    passed = 0
    failures: list[str] = []
    for page in EXPECTED_PAGES:
        base = build_page_data(page, sales2024, expenses2024)
        for filter_name, ctx in FILTER_CASES.items():
            filtered_df = apply_filters(sales2024, ctx)
            current = build_page_data(page, filtered_df, expenses2024, ctx)
            expected_keys = list(VISUALS[page])
            if page == "Profitability" and filter_name != "date_range":
                # Overheads are not allocated to category/payment/daypart/weekday,
                # so OPEX by category is intentionally context-month based only.
                expected_keys.remove("opex_by_category")
            changed = [key for key in expected_keys if not _same(base[key], current[key])]
            revenue_changed = not _same(
                base["measures"]["Revenue"], current["measures"]["Revenue"]
            )
            if len(changed) == len(expected_keys) and revenue_changed:
                passed += 1
            else:
                failures.append(f"{page}/{filter_name}: unchanged={set(expected_keys) - set(changed)}")
    assert passed == 30, failures


def test_4_4_no_internal_chart_or_table_scrollbars():
    with open(os.path.join(APP_DIR, "ui_components.py"), encoding="utf-8") as fh:
        ui_source = fh.read()
    with open(os.path.join(APP_DIR, "app.py"), encoding="utf-8") as fh:
        app_source = fh.read()
    with open(os.path.join(APP_DIR, "theme.py"), encoding="utf-8") as fh:
        theme_source = fh.read()

    # Charts and tables flow with the page; no height-capped Streamlit containers.
    assert "st.container(height=" not in ui_source
    assert "scroll_table" not in app_source
    assert "overflow-y" not in theme_source
    assert "max-height" not in theme_source
    # The only overflow rule is the horizontal tab nav, not chart/table bodies.
    assert "overflow-x:auto" in theme_source
    assert 'config={"displayModeBar": False}' in ui_source
    # Full ranked menu is rendered as one table (top 25 + total), not a scroll pane.
    assert "def table_card(" in ui_source and "_markdown_table(df)" in ui_source
    assert "scroll_table" not in ui_source


def test_4_5_empty_states_on_zero_rows_and_partial_visuals(
    sales2024, expenses2024
):
    empty = sales2024.iloc[0:0].copy()
    for page in EXPECTED_PAGES:
        data = build_page_data(page, empty, expenses2024)
        assert isinstance(data, dict)
        assert data["measures"]["Revenue"] == 0.0
        assert data["measures"]["Receipts"] == 0

    overview = overview_data(empty, expenses2024)
    assert overview["revenue_by_month"].empty
    assert overview["revenue_by_category"].empty
    assert overview["top_dishes"].empty
    sales = sales_data(empty, expenses2024)
    assert sales["revenue_by_dish"].empty
    assert sales["category_payment_matrix"].empty
    menu = menu_data(empty, expenses2024)
    assert menu["ranked_menu"].empty
    customers = customers_data(empty, expenses2024)
    assert customers["ticket_distribution"].empty
    operations = operations_data(empty, expenses2024)
    assert operations["daypart_summary"].empty
    assert operations["weekday_hour_heatmap"].to_numpy().sum() == 0
    profit = profitability_data(empty, expenses2024)
    assert profit["pnl_by_month"].empty
    assert profit["net_profit_by_month"] is None


def test_4_5_ui_zero_row_filter_shows_explanation(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("SANDWICH_DB", str(tmp_path / "m4_empty.db"))
    app = os.path.join(APP_DIR, "app.py")
    at = AppTest.from_file(app, default_timeout=120)
    at.run()
    for button in at.button:
        if button.label == "Explore live analytics \u2192":
            button.click()
            break
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    # Dashboard renders one selected page at a time.
    total_plots = 0
    for page_name in EXPECTED_PAGES:
        at.session_state["dash_page"] = page_name
        at.run()
        assert not at.exception, [e.value for e in at.exception]
        total_plots += len(at.get("plotly_chart"))
    assert total_plots >= 15
    at.session_state["dash_page"] = "Overview"
    at.run()

    # Demo data has no Cash+Morning+Drinks Monday rows: zero-row combination.
    at.multiselect(key="sel_Categories").select("Drinks")
    at.multiselect(key="sel_Dayparts").select("Morning")
    at.multiselect(key="sel_Payments").select("Cash")
    at.multiselect(key="sel_Weekdays").select("Monday")
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert [i.value for i in at.info] == ["No data available"]
    captions = " ".join(c.value for c in at.caption)
    assert "no data to display" in captions.lower()
    assert len(at.get("plotly_chart")) == 0

    for button in at.button:
        if button.label == "Clear filters":
            button.click()
            break
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    # Dashboard renders one selected page at a time.
    total_plots = 0
    for page_name in EXPECTED_PAGES:
        at.session_state["dash_page"] = page_name
        at.run()
        assert not at.exception, [e.value for e in at.exception]
        total_plots += len(at.get("plotly_chart"))
    assert total_plots >= 15
    at.session_state["dash_page"] = "Overview"
    at.run()


def test_4_6_warm_page_build_and_filter_change_under_one_second(
    sales2024, expenses2024
):
    # Warm caches once; the app computes measures once and passes them to each page.
    measures = M.all_measures(sales2024, expenses2024)
    for page in EXPECTED_PAGES:
        build_page_data(page, sales2024, expenses2024, measures=measures)

    page_times: dict[str, float] = {}
    for page in EXPECTED_PAGES:
        started = time.perf_counter()
        build_page_data(page, sales2024, expenses2024, measures=measures)
        page_times[page] = time.perf_counter() - started
    assert max(page_times.values()) < 1.0, page_times

    ctx = FilterContext(categories=["Proteins"], dayparts=["Lunch"])
    for _ in range(2):  # warm
        filtered = apply_filters(sales2024, ctx)
        measures = M.all_measures(filtered, expenses2024, ctx)
        for page in EXPECTED_PAGES:
            build_page_data(page, filtered, expenses2024, ctx, measures=measures)

    started = time.perf_counter()
    filtered = apply_filters(sales2024, ctx)
    measures = M.all_measures(filtered, expenses2024, ctx)
    for page in EXPECTED_PAGES:
        build_page_data(page, filtered, expenses2024, ctx, measures=measures)
    filter_elapsed = time.perf_counter() - started
    assert filter_elapsed < 1.0, filter_elapsed


def test_4_7_same_measure_same_value_across_pages(sales2024, expenses2024):
    contexts = [
        None,
        FilterContext(categories=["Proteins"]),
        FilterContext(date_start=date(2024, 6, 1), date_end=date(2024, 6, 30)),
    ]
    for ctx in contexts:
        filtered = apply_filters(sales2024, ctx)
        data = {page: build_page_data(page, filtered, expenses2024, ctx) for page in EXPECTED_PAGES}
        revenue = data["Overview"]["measures"]["Revenue"]
        receipts = data["Overview"]["measures"]["Receipts"]
        assert revenue == pytest.approx(filtered["line_total"].sum(), abs=0.01)
        assert receipts == int(filtered["receipt_key"].nunique())
        for page in EXPECTED_PAGES:
            assert data[page]["measures"]["Revenue"] == pytest.approx(revenue, abs=0.01)
            if "Receipts" in data[page]["measures"]:
                assert data[page]["measures"]["Receipts"] == receipts

        assert data["Sales"]["revenue_by_category"].sum() == pytest.approx(revenue, abs=0.01)
        assert data["Sales"]["revenue_by_daypart"].sum() == pytest.approx(revenue, abs=0.01)
        assert data["Sales"]["category_payment_matrix"]["Total"].sum() == pytest.approx(
            revenue, abs=0.01
        )
        assert data["Overview"]["revenue_by_category"].sum() == pytest.approx(revenue, abs=0.01)
        assert data["Overview"]["revenue_by_payment"].sum() == pytest.approx(revenue, abs=0.01)

        menu = data["Menu"]
        assert menu["ranked_menu"]["Menu Income"].sum() == pytest.approx(
            menu["measures"]["Menu Income"], abs=0.01
        )
        assert menu["ranked_menu"]["Menu Units"].sum() == pytest.approx(
            menu["measures"]["Menu Units"], abs=0.01
        )
        assert data["Customers"]["receipts_by_payment"].sum() == receipts
        assert data["Customers"]["ticket_distribution"]["receipts"].sum() == receipts
        assert data["Operations"]["revenue_by_hour"].sum() + data["Operations"]["outside_hours"]["revenue"] == pytest.approx(
            revenue, abs=0.01
        )
        assert data["Operations"]["daypart_summary"]["Revenue"].sum() == pytest.approx(
            revenue, abs=0.01
        )
        assert data["Profitability"]["pnl_by_month"]["Revenue"].sum() == pytest.approx(
            revenue, abs=0.01
        )
        assert data["Profitability"]["pnl_by_month"]["OPEX"].sum() == pytest.approx(
            data["Profitability"]["measures"]["OPEX"], abs=0.01
        )


def test_4_7_net_profit_gate_and_opex_month_context(sales2024, expenses2024):
    from demo_data import build_demo_data

    df, ex = build_demo_data()
    full = build_page_data("Profitability", df, ex, FilterContext())
    assert full["measures"]["Net Profit"] is not None
    assert full["net_profit_by_month"] is not None
    assert full["pnl_by_month"]["Net Profit"].notna().all()

    for ctx in (
        FilterContext(categories=["Drinks"]),
        FilterContext(payments=["Cash"]),
        FilterContext(dayparts=["Lunch"]),
    ):
        filtered = apply_filters(df, ctx)
        data = build_page_data("Profitability", filtered, ex, ctx)
        assert data["measures"]["Gross Profit"] is not None
        assert data["measures"]["Net Profit"] is None
        assert data["net_profit_by_month"] is None
        assert data["pnl_by_month"]["Net Profit"].isna().all()

    # OPEX only includes months present in the sales context.
    ctx = FilterContext(date_start=date(2024, 3, 1), date_end=date(2024, 3, 31))
    march = apply_filters(sales2024, ctx)
    profit = profitability_data(march, expenses2024, ctx)
    assert profit["measures"]["OPEX"] == pytest.approx(1_039_398.9071038251, abs=0.01)
    assert len(profit["pnl_by_month"]) == 1
    assert profit["pnl_by_month"].iloc[0]["Month"] == "Mar 2024"
    assert profit["pnl_by_month"].iloc[0]["OPEX"] == pytest.approx(1_039_398.9071038251, abs=0.01)


def test_4_8_one_colour_per_chart_with_peak_highlighted():
    series = pd.Series([10.0, 30.0, 20.0], index=["A", "B", "C"])
    fig = peak_figure(series)
    colors = list(fig.data[0].marker.color)
    assert set(colors) == {"#F5C08C", COLORS["accent"]}
    assert colors == ["#F5C08C", COLORS["accent"], "#F5C08C"]
    assert fig.data[0].type == "bar"

    horizontal = peak_figure(series, horizontal=True)
    assert list(horizontal.data[0].marker.color) == colors
    assert horizontal.data[0].orientation == "h"

    matrix = pd.DataFrame(
        [[0.0, 10.0, 20.0], [5.0, 0.0, 15.0]],
        index=["Monday", "Tuesday"], columns=[8, 9, 10],
    )
    heat = heatmap_figure(matrix)
    scale = [color for _, color in heat.data[0].colorscale]
    assert scale == ["#FFF7EF", "#F5C08C", "#E87500"]
    for hex_color in scale:
        r, g, b = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
        assert r >= g >= b  # sequential orange single-hue ramp, no rainbow
    assert peak_figure(None) is None


def test_4_8_dashboard_uses_only_peak_and_single_hue_figure_helpers():
    with open(os.path.join(APP_DIR, "app.py"), encoding="utf-8") as fh:
        app_source = fh.read()
    assert "go.Figure" not in app_source
    assert "peak_figure(" in app_source
    assert "heatmap_figure(" in app_source
    with open(os.path.join(APP_DIR, "ui_components.py"), encoding="utf-8") as fh:
        ui_source = fh.read()
    assert ui_source.count("def peak_figure(") == 1
    assert ui_source.count("def heatmap_figure(") == 1
