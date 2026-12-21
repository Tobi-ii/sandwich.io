"""M2 — metric parity tests for all 39 measures (PRD §15 M2)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import json
import os
import re
import sys
from typing import Any

import pandas as pd
import pytest

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT = os.path.abspath(os.path.join(SCRIPTS, ".."))
sys.path.insert(0, SCRIPTS)

import expenses as E  # noqa: E402
import metrics as M  # noqa: E402
from schema import add_derived, load_sales  # noqa: E402

BASELINE_PATH = os.path.join(ROOT, "0_Inputs", "PowerBI_Sales.csv")
EXPENSES_PATH = os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx")
GOLDEN_PATH = os.path.join(ROOT, "0_Inputs", "golden_2024.json")
DAX_PATH = os.path.join(ROOT, "0_Inputs", "All_39_Measures_Reference.dax")


@pytest.fixture(scope="module")
def baseline():
    return add_derived(load_sales(BASELINE_PATH))


@pytest.fixture(scope="module")
def expenses_df():
    return pd.read_excel(EXPENSES_PATH, sheet_name="Expenses")


@pytest.fixture(scope="module")
def golden():
    with open(GOLDEN_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def _row(**overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "date": date(2024, 1, 1),
        "receipt_key": "r1",
        "payment": "Cash",
        "item_name": "Item A",
        "category": "Food",
        "dish": "Dish A",
        "qty": 1.0,
        "unit_price": 10.0,
        "line_total": 10.0,
        "hour": 12,
        "daypart": "Lunch",
        "month_start": date(2024, 1, 1),
        "month_label": "Jan 2024",
        "weekday": "Monday",
        "unit_cost": None,
    }
    row.update(overrides)
    return row


def _frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def _close_money(got: float, expected: float) -> bool:
    return abs(float(got) - float(expected)) <= 0.01


def _close_ratio(got: float, expected: float) -> bool:
    return abs(float(got) - float(expected)) <= 1e-6


# ---- KPI 2.1 — coverage of measures ----------------------------------------

def test_2_1_exactly_39_measures_match_dax_reference():
    with open(DAX_PATH, encoding="utf-8") as fh:
        text = fh.read()
    names = [
        name.strip().strip("'")
        for name in re.findall(r"^\s*measure\s+(.+?)\s*=", text, re.M)
    ]
    assert len(names) == 39
    df = _frame([_row()])
    assert set(M.all_measures(df).keys()) == set(names)
    assert len(M.all_measures(df)) == 39


def test_2_1_core_turnover_measures():
    df = _frame([
        _row(receipt_key="r1", qty=2.0, line_total=100.0),
        _row(receipt_key="r1", qty=1.0, line_total=50.0),
        _row(receipt_key="r2", qty=1.0, line_total=30.0),
    ])
    assert M.revenue(df) == 180.0
    assert M.receipts(df) == 2
    assert M.avg_ticket(df) == 90.0
    assert M.units_sold(df) == 4.0
    assert M.items_per_receipt(df) == 2.0
    assert M.avg_selling_price(df) == 45.0
    assert M.avg_ticket(_frame([_row(receipt_key=None)])) is None


def test_2_1_food_measures_exclude_packaging():
    df = _frame([
        _row(receipt_key="r1", category="Food", line_total=100.0),
        _row(receipt_key="r1", category="Packaging & Fees", line_total=20.0),
        _row(receipt_key="r2", category="Food", line_total=50.0),
        _row(receipt_key="r2", category="Packaging & Fees", line_total=10.0),
        _row(receipt_key="r3", category="Packaging & Fees", line_total=30.0),
    ])
    assert M.revenue(df) == 210.0
    assert M.food_revenue(df) == 150.0
    assert M.food_receipts(df) == 2
    assert M.avg_food_ticket(df) == 75.0


def test_2_1_cash_and_revenue_share():
    df = _frame([
        _row(payment="Cash", line_total=50.0),
        _row(payment="Debit Card", line_total=150.0),
    ])
    subset = df[df["payment"] == "Cash"]
    assert M.cash_share(df) == 0.25
    assert M.revenue_share(df) == 1.0
    assert M.revenue_share(subset, df) == 0.25


def test_2_1_revenue_rank_handles_ties_and_missing():
    df = _frame([
        _row(dish="A", line_total=100.0),
        _row(dish="B", line_total=80.0),
        _row(dish="C", line_total=80.0),
        _row(dish="D", line_total=20.0),
    ])
    assert M.revenue_rank("A", df) == 1
    assert M.revenue_rank("B", df) == 2
    assert M.revenue_rank("C", df) == 2
    assert M.revenue_rank("D", df) == 4
    assert M.revenue_rank("Missing", df) is None
    assert M.revenue_rank(None, df) is None
    assert M.revenue_rank("A", df[df["dish"] == "A"]) == 1


def test_2_1_menu_measures_and_ranks():
    df = _frame([
        _row(receipt_key="r1", dish="Dish A", category="Food", qty=2.0, line_total=100.0),
        _row(receipt_key="r1", dish="Takeaway", category="Packaging & Fees", qty=1.0, line_total=20.0),
        _row(receipt_key="r2", dish="Dish B", category="Food", qty=1.0, line_total=50.0),
        _row(receipt_key="r2", dish="Takeaway", category="Packaging & Fees", qty=2.0, line_total=40.0),
        _row(receipt_key="r3", dish="Dish C", category="Drinks", qty=3.0, line_total=90.0),
    ])
    assert M.menu_units(df) == 6.0
    assert M.menu_income(df) == 240.0
    assert M.menu_receipts(df) == 3
    assert M.menu_dishes(df) == 3
    assert M.avg_menu_price(df) == 40.0
    assert M.menu_share(df) == 0.8
    assert M.menu_items_per_receipt(df) == 2.0
    assert M.menu_avg_ticket(df) == 80.0
    assert M.menu_rank("Dish A", df) == 1
    assert M.menu_rank("Dish C", df) == 2
    assert M.menu_rank("Dish B", df) == 3
    assert M.menu_rank("Takeaway", df) is None
    assert M.menu_rank(None, df) is None
    assert M.menu_rank("Dish A", df[df["dish"] == "Dish A"]) == 1


def test_2_1_top_dish_and_trading_pattern_measures():
    df = _frame([
        _row(date=date(2024, 1, 6), weekday="Saturday", dish="Dish B", line_total=100.0),
        _row(date=date(2024, 1, 13), weekday="Saturday", dish="Dish B", line_total=100.0),
        _row(date=date(2024, 1, 8), weekday="Monday", dish="Dish A", line_total=150.0),
    ])
    assert M.top_dish(df) == "Dish B"
    assert M.top_dish(_frame([])) is None
    assert M.trading_days(df) == 3
    assert M.revenue_per_trading_day(df) == pytest.approx(350.0 / 3)
    weekday_rptd = M.revenue_per_trading_day_by_weekday(df)
    assert weekday_rptd["Saturday"] == 100.0
    assert weekday_rptd["Monday"] == 150.0
    # Monday wins on revenue per trading day even though Saturday has more total revenue.
    assert M.best_weekday(df) == "Monday"


def test_2_1_peak_hour_formats_am_noon_and_pm():
    am = _frame([_row(hour=9, line_total=100.0), _row(hour=8, line_total=50.0)])
    noon = _frame([_row(hour=12, line_total=100.0)])
    pm = _frame([_row(hour=20, line_total=100.0), _row(hour=21, line_total=50.0)])
    assert M.peak_hour(am) == "9am"
    assert M.peak_hour(noon) == "12pm"
    assert M.peak_hour(pm) == "8pm"


def test_2_1_cost_coverage_cogs_profit_and_texts():
    partial = _frame([
        _row(qty=2.0, line_total=60.0, unit_cost=10.0),
        _row(qty=1.0, line_total=40.0, unit_cost=None),
    ])
    assert M.cost_coverage_pct(partial) == 0.6
    assert M.cogs(partial) == 20.0
    assert M.gross_profit(partial) is None
    assert M.gross_margin_pct(partial) is None
    assert M.cost_status(partial) == "Cost data incomplete: 60.00% of revenue costed"
    assert M.cogs_text(partial) == "\u20a620"
    assert M.gross_text(partial) == "-"

    full = _frame([
        _row(qty=2.0, line_total=60.0, unit_cost=10.0),
        _row(qty=1.0, line_total=40.0, unit_cost=5.0),
    ])
    assert M.cost_coverage_pct(full) == 1.0
    assert M.cogs(full) == 25.0
    assert M.gross_profit(full) == 75.0
    assert M.gross_margin_pct(full) == 0.75
    assert M.cost_status(full) == "Cost data loaded"
    assert M.cogs_text(full) == "\u20a625"
    assert M.gross_text(full) == "\u20a675"

    boundary = _frame([
        _row(qty=1.0, line_total=95.0, unit_cost=10.0),
        _row(qty=1.0, line_total=5.0, unit_cost=None),
    ])
    assert M.cost_coverage_pct(boundary) == pytest.approx(0.95)
    assert M.gross_profit(boundary) == 90.0

    uncosted = _frame([_row(line_total=100.0, unit_cost=None)])
    assert M.cost_coverage_pct(uncosted) == 0.0
    assert M.cost_status(uncosted) == "Cost data incomplete: 0% of revenue costed"
    assert M.cogs_text(uncosted) == "-"
    assert M.gross_text(uncosted) == "-"
    assert M.net_text(uncosted, _frame([])) == "-"


def test_2_1_opex_net_profit_and_fuel_components():
    sales = _frame([
        _row(qty=1.0, line_total=100.0, unit_cost=20.0, month_start=date(2024, 1, 1)),
    ])
    expenses = _frame([
        {"date": date(2024, 1, 1), "category": "Fuel", "detail": "Generator",
         "amount": 310.0, "spread": "month"},
        {"date": date(2024, 1, 1), "category": "Fuel", "detail": "Delivery bikes",
         "amount": 62.0, "spread": "month"},
        {"date": date(2024, 1, 1), "category": "Utilities", "detail": "Water",
         "amount": float("nan"), "spread": "month"},
        {"date": date(2024, 2, 1), "category": "Rent & Property", "detail": "Rent",
         "amount": 999.0, "spread": "month"},
    ])
    assert M.opex(sales, expenses) == 372.0
    assert M.opex_pct(sales, expenses) == 3.72
    assert M.fuel_generator(sales, expenses) == 310.0
    assert M.fuel_delivery_bikes(sales, expenses) == 62.0
    assert M.after_opex_before_food_cost(sales, expenses) == -272.0
    assert M.net_profit(sales, expenses) == 80.0 - 372.0
    assert M.net_margin_pct(sales, expenses) == (80.0 - 372.0) / 100.0
    assert M.net_text(sales, expenses) == f"\u20a6{80.0 - 372.0:,.0f}"

    @dataclass
    class FC:
        categories: list

        def blocks_net_profit(self):
            return bool(self.categories)

    assert M.net_profit(sales, expenses, FC([])) == -292.0
    assert M.net_profit(sales, expenses, FC(["Food"])) is None
    assert M.net_margin_pct(sales, expenses, FC(["Food"])) is None


def test_2_1_cost_coverage_detail_counts_uncosted_items():
    df = _frame([
        _row(item_name="A", unit_cost=10.0, line_total=60.0),
        _row(item_name="B", unit_cost=None, line_total=40.0),
        _row(item_name="B", unit_cost=None, line_total=20.0),
    ])
    detail = M.cost_coverage_detail(df)
    assert detail["coverage"] == 0.5
    assert detail["uncosted_items"] == 1
    assert detail["unlocked"] is False


# ---- KPI 2.2–2.6 — frozen 2024 golden parity --------------------------------

BASELINE_39: dict[str, Any] = {
    "Revenue": 99_142_030.0,
    "Receipts": 9_267,
    "Avg Ticket": 10_698.395381461098,
    "Units Sold": 46_617.0,
    "Food Revenue": 95_398_050.0,
    "Food Receipts": 9_236,
    "Avg Food Ticket": 10_328.935686444349,
    "Cash Share": 0.009706781271273142,
    "Revenue Share": 1.0,
    "Revenue Rank": None,
    "Menu Units": 36_631.0,
    "Menu Receipts": 9_236,
    "Avg Menu Price": 2_604.2982719554475,
    "Menu Share": 0.9622361979071843,
    "Menu Rank": None,
    "Menu Dishes": 181,
    "Top Dish": "Fisherman Soup",
    "Best Weekday": "Saturday",
    "Peak Hour": "8pm",
    "Trading Days": 353,
    "Revenue per Trading Day": 280_855.6090651558,
    "Menu Income": 95_398_050.0,
    "Menu Items per Receipt": 3.952843422898457,
    "Menu Avg Ticket": 10_294.383295564909,
    "Cost Coverage %": 0.0,
    "COGS": 0.0,
    "Gross Profit": None,
    "Gross Margin %": None,
    "OPEX": 12_440_000.0,
    "OPEX %": 0.12547655116603926,
    "Net Profit": None,
    "Net Margin %": None,
    "After OPEX, before food cost": 86_702_030.0,
    "Cost Status": "Cost data incomplete: 0% of revenue costed",
    "COGS Text": "-",
    "Gross Text": "-",
    "Net Text": "-",
    "Fuel Generator": 2_040_000.0,
    "Fuel Delivery Bikes": 0.0,
}


def test_2_1_all_39_measures_match_baseline_values(baseline, expenses_df):
    actual = M.all_measures(baseline, expenses_df)
    assert set(actual) == set(BASELINE_39)
    for name, expected in BASELINE_39.items():
        got = actual[name]
        if expected is None:
            assert got is None, (name, got)
        elif isinstance(expected, str) or isinstance(expected, int) and not isinstance(expected, bool):
            assert got == expected, (name, got, expected)
        else:
            assert _close_ratio(got, expected), (name, got, expected)


def test_2_2_headline_parity_with_golden(baseline, expenses_df, golden):
    m = M.all_measures(baseline, expenses_df)
    assert len(baseline) == golden["rows"] == 33_222
    assert str(baseline["date"].min()) == golden["date_min"]
    assert str(baseline["date"].max()) == golden["date_max"]
    assert m["Revenue"] == pytest.approx(golden["revenue"], abs=0.01)
    assert m["Receipts"] == golden["receipts"]
    assert m["Avg Ticket"] == pytest.approx(golden["avg_ticket"], abs=0.01)
    assert m["Units Sold"] == golden["units"]
    assert m["Trading Days"] == golden["trading_days"]
    assert m["Menu Income"] == pytest.approx(golden["menu_income"], abs=0.01)
    assert m["Menu Units"] == golden["menu_units"]
    assert m["Menu Dishes"] == golden["menu_dishes"]
    assert _close_ratio(m["Menu Share"], golden["menu_share"])
    assert M.items_per_receipt(baseline) == pytest.approx(golden["items_per_receipt"], abs=1e-6)
    assert M.avg_selling_price(baseline) == pytest.approx(golden["avg_selling_price"], abs=0.01)
    assert m["Revenue per Trading Day"] == pytest.approx(golden["revenue_per_trading_day"], abs=0.01)
    assert m["Avg Menu Price"] == pytest.approx(golden["avg_menu_price"], abs=0.01)
    assert m["Menu Items per Receipt"] == pytest.approx(golden["menu_items_per_receipt"], abs=1e-6)
    assert m["Menu Avg Ticket"] == pytest.approx(golden["menu_avg_ticket"], abs=0.01)
    assert m["Food Revenue"] == pytest.approx(golden["food_revenue"], abs=0.01)
    assert _close_ratio(m["Cash Share"], golden["cash_share"])
    assert m["Top Dish"] == "Fisherman Soup"
    assert m["Best Weekday"] == "Saturday"


def test_2_3_breakdown_parity_with_golden(baseline, golden):
    months = {
        str(period): float(value)
        for period, value in baseline.groupby(
            pd.to_datetime(baseline["month_start"]).dt.strftime("%Y-%m")
        )["line_total"].sum().items()
    }
    assert months.keys() == golden["revenue_by_month"].keys()
    for key, expected in golden["revenue_by_month"].items():
        assert _close_money(months[key], expected), (key, months[key], expected)

    category = M.revenue_by_category(baseline).to_dict()
    assert category.keys() == golden["revenue_by_category"].keys()
    for key, expected in golden["revenue_by_category"].items():
        assert _close_money(category[key], expected), (key, category[key], expected)

    payment = M.revenue_by_payment(baseline).to_dict()
    assert payment.keys() == golden["revenue_by_payment"].keys()
    for key, expected in golden["revenue_by_payment"].items():
        assert _close_money(payment[key], expected), (key, payment[key], expected)

    daypart = M.revenue_by_daypart(baseline).to_dict()
    assert daypart.keys() == golden["revenue_by_daypart"].keys()
    for key, expected in golden["revenue_by_daypart"].items():
        assert _close_money(daypart[key], expected), (key, daypart[key], expected)

    hourly = {str(h): float(v) for h, v in M.revenue_by_hour(baseline).items()}
    assert hourly.keys() == golden["revenue_by_hour"].keys()
    for key, expected in golden["revenue_by_hour"].items():
        assert _close_money(hourly[key], expected), (key, hourly[key], expected)

    weekday_rptd = M.revenue_per_trading_day_by_weekday(baseline).to_dict()
    assert weekday_rptd.keys() == golden["revenue_per_trading_day_by_weekday"].keys()
    for key, expected in golden["revenue_per_trading_day_by_weekday"].items():
        assert _close_money(weekday_rptd[key], expected), (key, weekday_rptd[key], expected)

    top_dishes = M.top_dishes_by_revenue(baseline, top=10).to_dict()
    assert top_dishes.keys() == golden["top_dishes_by_revenue"].keys()
    for key, expected in golden["top_dishes_by_revenue"].items():
        assert _close_money(top_dishes[key], expected), (key, top_dishes[key], expected)


def test_2_4_zero_cost_gate_parity(baseline, golden):
    assert M.cost_coverage_pct(baseline) == golden["cost_coverage"] == 0.0
    assert M.cogs(baseline) == golden["cogs"] == 0.0
    assert M.gross_profit(baseline) is None
    assert golden["gross_profit"] is None
    assert M.net_profit(baseline, None) is None
    assert golden["net_profit"] is None
    assert M.gross_text(baseline) == "-"
    assert M.cost_status(baseline).startswith("Cost data incomplete: 0%")


def test_2_5_opex_total_and_monthly_allocation(baseline, expenses_df, golden):
    assert M.opex(baseline, expenses_df) == golden["opex"] == 12_440_000.0
    expected_by_month = {
        "2024-01": 1_039_398.9071038251,
        "2024-02": 1_028_469.9453551914,
        "2024-03": 1_039_398.9071038251,
        "2024-04": 1_033_934.4262295081,
        "2024-05": 1_039_398.9071038251,
        "2024-06": 1_033_934.4262295081,
        "2024-07": 1_039_398.9071038251,
        "2024-08": 1_039_398.9071038251,
        "2024-09": 1_033_934.4262295081,
        "2024-10": 1_039_398.9071038251,
        "2024-11": 1_033_934.4262295081,
        "2024-12": 1_039_398.9071038251,
    }
    monthly = {}
    for month_key in expected_by_month:
        subset = baseline[
            pd.to_datetime(baseline["month_start"]).dt.strftime("%Y-%m") == month_key
        ]
        monthly[month_key] = M.opex(subset, expenses_df)
        assert monthly[month_key] == pytest.approx(expected_by_month[month_key], abs=1e-6)
    assert sum(monthly.values()) == pytest.approx(12_440_000.0, abs=1e-6)
    # January = 600k salary + 170k generator + 100k miscellaneous
    #            + annual 2m rent spread over 366 leap-year days x 31 days.
    jan_manual = 600_000 + 170_000 + 100_000 + 2_000_000 / 366 * 31
    assert monthly["2024-01"] == pytest.approx(jan_manual, abs=1e-6)


def test_expense_allocation_modes_and_filters():
    ex = _frame([
        {"date": date(2024, 2, 15), "category": "Utilities", "detail": "Power",
         "amount": 290.0, "spread": "month"},
        {"date": date(2024, 5, 20), "category": "Rent & Property", "detail": "Q2",
         "amount": 91.0, "spread": "quarter"},
        {"date": date(2024, 3, 1), "category": "Rent & Property", "detail": "Year",
         "amount": 366.0, "spread": "year"},
        {"date": date(2024, 3, 15), "category": "Miscellaneous", "detail": "One day",
         "amount": 50.0, "spread": "day"},
        {"date": date(2024, 3, 16), "category": "Miscellaneous", "detail": "Blank",
         "amount": 70.0, "spread": None},
        {"date": date(2024, 3, 17), "category": "Utilities", "detail": "No amount",
         "amount": float("nan"), "spread": "month"},
        {"date": date(2024, 3, 18), "category": "Utilities", "detail": "Zero",
         "amount": 0.0, "spread": "month"},
    ])
    daily = E.allocate_expenses(ex)
    assert round(daily["daily_amount"].sum(), 10) == 867.0

    feb = daily[daily["detail"] == "Power"]
    assert len(feb) == 29
    assert feb["daily_amount"].iloc[0] == 10.0
    assert feb["day"].min() == date(2024, 2, 1)
    assert feb["day"].max() == date(2024, 2, 29)

    q2 = daily[daily["detail"] == "Q2"]
    assert len(q2) == 91
    assert q2["month_start"].value_counts().to_dict() == {
        date(2024, 4, 1): 30,
        date(2024, 5, 1): 31,
        date(2024, 6, 1): 30,
    }

    year = daily[daily["detail"] == "Year"]
    assert len(year) == 366  # 2024 is a leap year
    one_day = daily[daily["detail"] == "One day"]
    assert len(one_day) == 1 and one_day["daily_amount"].iloc[0] == 50.0
    blank = daily[daily["detail"] == "Blank"]
    assert len(blank) == 1 and blank["daily_amount"].iloc[0] == 70.0
    assert set(daily["spread"]) == {"month", "quarter", "year", "day"}


def test_2_6_rank_behaviour(baseline):
    m = M.all_measures(baseline, None)
    assert m["Menu Rank"] is None  # total row blank
    assert m["Revenue Rank"] is None
    assert M.menu_rank("Fisherman Soup", baseline) == 1
    assert M.menu_rank("Afang Soup", baseline) == 2
    assert M.menu_rank("No Such Dish", baseline) is None
    assert M.revenue_rank("Fisherman Soup", baseline) == 1
    assert M.revenue_rank("Afang Soup", baseline) == 2
    only_one = baseline[baseline["dish"] == "Fisherman Soup"]
    assert M.menu_rank("Fisherman Soup", only_one) == 1
    assert M.revenue_rank("Fisherman Soup", only_one) == 1
