"""M3 — cost book, expenses, persistence and the 95% gate (PRD §15 M3)."""

from __future__ import annotations

from datetime import date
import json
import os
import sqlite3
import sys
from typing import Any

import numpy as np
import pandas as pd
import pytest

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT = os.path.abspath(os.path.join(SCRIPTS, ".."))
sys.path.insert(0, SCRIPTS)

import costs as C  # noqa: E402
import expenses as E  # noqa: E402
import metrics as M  # noqa: E402
from schema import add_derived, load_sales  # noqa: E402
from sqlite_store import SqliteStore  # noqa: E402

BASELINE_PATH = os.path.join(ROOT, "0_Inputs", "PowerBI_Sales.csv")
EXPENSES_PATH = os.path.join(ROOT, "0_Inputs", "Fraiche_Cost_Tracker_2024.xlsx")
GOLDEN_PATH = os.path.join(ROOT, "0_Inputs", "golden_2024.json")


@pytest.fixture(scope="module")
def baseline():
    return add_derived(load_sales(BASELINE_PATH))


def _sales(rows: list[dict[str, Any]] | None = None) -> pd.DataFrame:
    base = {
        "date": date(2024, 1, 5),
        "time": "12:00",
        "receipt": 1,
        "receipt_key": "r1",
        "payment": "Cash",
        "item_no": 1,
        "item_name": "Item A",
        "category": "Food",
        "dish": "Dish A",
        "size_code": "",
        "size_meaning": "",
        "qty": 1.0,
        "unit_price": 100.0,
        "line_total": 100.0,
        "hour": 12,
        "daypart": "Lunch",
        "unit_cost": np.nan,
    }
    records = []
    for row in rows or [{}]:
        full = dict(base)
        full.update(row)
        full.setdefault("date", date(2024, 1, 5))
        full.setdefault("month_start", date(2024, 1, 1))
        full.setdefault("month_label", "Jan 2024")
        full.setdefault("weekday", "Friday")
        records.append(full)
    return pd.DataFrame(records)


def _coverage_frame(target: float) -> pd.DataFrame:
    n = 1000
    costed = int(round(target * n))
    rows = []
    for i in range(n):
        rows.append({
            "date": date(2024, 1, 5),
            "receipt_key": "r1",
            "item_name": "A" if i < costed else "B",
            "qty": 1.0,
            "unit_price": 10.0,
            "line_total": 10.0,
            "unit_cost": 5.0 if i < costed else np.nan,
            "category": "Food",
            "dish": "Dish",
            "payment": "Cash",
            "daypart": "Lunch",
            "month_start": date(2024, 1, 1),
            "month_label": "Jan 2024",
            "date_derived": None,
        })
    return pd.DataFrame(rows)


# ---- KPI 3.1 — Persistence ------------------------------------------------

def test_3_1_cost_survives_restart_and_records_history(tmp_path):
    db = str(tmp_path / "sandwich.db")
    store = SqliteStore(db)
    store.ensure_menu_items([
        {"item_name": "Item A", "dish": "Dish A", "category": "Food"},
        {"item_name": "Item B", "dish": "Dish B", "category": "Food"},
    ])
    store.set_cost("Item A", 45.0, source="edit")
    store.set_cost("Item B", 12.5, source="edit")

    # Simulate a process restart: new instance, same file.
    reopened = SqliteStore(db)
    costs_map = reopened.get_cost_map()
    assert costs_map == {"Item A": 45.0, "Item B": 12.5}
    book = reopened.list_costs().set_index("item_name")
    assert book.loc["Item A", "unit_cost"] == 45.0
    assert book.loc["Item A", "dish"] == "Dish A"
    assert book.loc["Item B", "unit_cost"] == 12.5

    history = reopened.cost_history("Item A")
    assert len(history) == 1
    assert history[0]["old_value"] is None
    assert history[0]["new_value"] == 45.0
    assert history[0]["source"] == "edit"
    assert history[0]["changed_at"]

    reopened.set_cost("Item A", 47.25, source="edit")
    third = SqliteStore(db)
    assert third.get_cost_map()["Item A"] == 47.25
    history = third.cost_history("Item A")
    assert [(h["old_value"], h["new_value"]) for h in history] == [
        (None, 45.0),
        (45.0, 47.25),
    ]

    # Clearing a cost stores NULL (uncosted), not zero.
    third.set_cost("Item B", None, source="edit")
    fourth = SqliteStore(db)
    assert "Item B" not in fourth.get_cost_map()
    assert fourth.cost_history("Item B")[-1]["new_value"] is None


def test_3_1_expenses_persist_edit_delete_and_preview(tmp_path):
    db = str(tmp_path / "expenses.db")
    store = SqliteStore(db)
    expense_id = store.add_expense(date(2024, 1, 1), "Rent & Property", "Annual rent", 3660.0, "year", "y")
    assert expense_id == 1
    store.add_expense(date(2024, 2, 1), "Salaries & Wages", "Monthly payroll", 600.0, "month")

    reopened = SqliteStore(db)
    ledger = reopened.list_expenses()
    assert len(ledger) == 2
    assert list(ledger.columns) == ["id", "date", "category", "detail", "amount", "spread", "note"]
    daily = E.allocate_expenses(ledger)
    assert daily["daily_amount"].sum() == pytest.approx(4260.0, abs=0.01)
    assert set(daily["spread"]) == {"year", "month"}

    reopened.update_expense(2, amount=610.0, spread="month")
    again = SqliteStore(db)
    updated = again.list_expenses().set_index("id")
    assert updated.loc[2, "amount"] == 610.0
    assert updated.loc[2, "spread"] == "month"
    assert again.delete_expense(1) is True
    assert len(again.list_expenses()) == 1
    actions = [row["action"] for row in again.expense_history()]
    assert actions == ["add", "add", "update", "delete"]

    preview = E.daily_preview(date(2024, 2, 10), 290.0, "month")
    assert preview["days"] == 29
    assert preview["daily_amount"] == 10.0
    assert preview["start"] == date(2024, 2, 1)
    assert preview["end"] == date(2024, 2, 29)


def test_3_1_schema_has_prd_tables_and_restaurant_id(tmp_path):
    store = SqliteStore(str(tmp_path / "schema.db"))
    conn = sqlite3.connect(store.db_path)
    try:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for required in (
            "restaurant", "uploads", "transactions", "menu_items",
            "menu_costs", "cost_history", "expenses", "expense_history", "settings",
        ):
            assert required in tables, required
        for table in ("uploads", "transactions", "menu_items", "menu_costs", "expenses"):
            columns = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
            assert "restaurant_id" in columns, table
        restaurants = conn.execute("SELECT id FROM restaurant").fetchall()
        assert len(restaurants) == 1
    finally:
        conn.close()


# ---- KPI 3.2 — Allocation parity -----------------------------------------

def test_3_2_fixture_61_rows_produces_12440000_to_kobo():
    ex = pd.read_excel(EXPENSES_PATH, sheet_name="Expenses")
    assert len(ex) == 61
    daily = E.allocate_expenses(ex)
    assert round(float(daily["daily_amount"].sum()), 2) == 12_440_000.00

    monthly = daily.groupby("month_start")["daily_amount"].sum()
    expected_monthly = {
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
    for month, expected in expected_monthly.items():
        got = monthly.loc[date.fromisoformat(month + "-01")]
        assert round(float(got), 2) == round(expected, 2), month
    assert round(float(monthly.sum()), 2) == 12_440_000.00

    # Annual rent spread matches each month to the kobo (leap-year 366 days).
    year_rows = daily[daily["spread"] == "year"]
    assert year_rows["detail"].nunique() == 1
    assert len(year_rows) == 366
    assert year_rows["daily_amount"].nunique() == pytest.approx(1, abs=1e-12)
    annual_by_month = year_rows.groupby("month_start")["daily_amount"].sum()
    days_by_month = {
        "2024-01": 31, "2024-02": 29, "2024-03": 31, "2024-04": 30,
        "2024-05": 31, "2024-06": 30, "2024-07": 31, "2024-08": 31,
        "2024-09": 30, "2024-10": 31, "2024-11": 30, "2024-12": 31,
    }
    for month, days in days_by_month.items():
        got = annual_by_month.loc[date.fromisoformat(month + "-01")]
        assert round(float(got), 2) == round(2_000_000 * days / 366, 2), month
    assert abs(float(year_rows["daily_amount"].sum()) - 2_000_000.0) < 0.01


# ---- KPI 3.3 — Boundary behaviour ---------------------------------------

def test_3_3_boundary_fixtures_gate_gross_and_net():
    expected_unlock = {0.0: False, 0.4: False, 0.949: False, 0.95: True, 1.0: True}
    for target, unlocked in expected_unlock.items():
        df = _coverage_frame(target)
        assert M.cost_coverage_pct(df) == pytest.approx(target, abs=1e-9), target
        gp = M.gross_profit(df)
        net = M.net_profit(df)
        gm = M.gross_margin_pct(df)
        nm = M.net_margin_pct(df)
        if unlocked:
            assert gp is not None, target
            assert net is not None, target
            assert gm is not None and nm is not None, target
        else:
            assert gp is None, target
            assert net is None, target
            assert gm is None and nm is None, target
            assert M.cost_status(df).startswith("Cost data incomplete:")
            assert M.gross_text(df) == "-"
            assert M.net_text(df) == "-"


# ---- KPI 3.4 — Coverage realism -----------------------------------------

def test_3_4_coverage_realism_top30_and_top71(baseline):
    top30 = C.coverage_for_top_items(baseline, 30)
    top71 = C.coverage_for_top_items(baseline, 71)
    assert top30 >= 0.55, top30
    assert top30 == pytest.approx(0.5519056852073737, abs=1e-9)
    assert top71 >= 0.80, top71
    assert top71 == pytest.approx(0.8032551885411263, abs=1e-9)


# ---- KPI 3.5 — Gate notice ----------------------------------------------

def test_3_5_gate_notice_exact_percentage_and_uncosted_count():
    rows = []
    for i in range(100):
        rows.append({
            "date": date(2024, 1, 5),
            "item_name": "Item A" if i < 60 else "Item B",
            "qty": 1.0,
            "line_total": 10.0,
            "unit_cost": 5.0 if i < 60 else np.nan,
            "category": "Food",
            "dish": "Dish",
            "receipt_key": "r1",
        })
    df = pd.DataFrame(rows)
    detail = M.cost_coverage_detail(df)
    assert detail["coverage"] == pytest.approx(0.6)
    assert detail["uncosted_items"] == 1
    assert detail["unlocked"] is False

    notice = C.gate_message(detail["coverage"], detail["uncosted_items"])
    assert "60.00%" in notice
    assert "95.00%" in notice
    assert "1 uncosted item(s)" in notice
    assert "60.00%" in M.cost_status(df)


# ---- KPI 3.6 — Negative-margin warning ----------------------------------

def test_3_6_negative_margin_warning_requires_confirmation(tmp_path):
    store = SqliteStore(str(tmp_path / "margin.db"))
    sales = _sales([
        {"item_name": "Item A", "unit_price": 100.0, "line_total": 100.0, "qty": 1.0},
    ])
    book = C.build_cost_book(sales)
    store.ensure_menu_items(book)
    result = C.save_cost_updates(store, book, {"Item A": 120.0})
    assert result["requires_confirmation"] is True
    assert result["saved"] == {}
    assert len(result["warnings"]) == 1
    assert result["warnings"][0]["item_name"] == "Item A"
    assert result["warnings"][0]["unit_margin"] == -20.0
    assert store.get_cost_map() == {}
    assert store.cost_history() == []

    confirmed = C.save_cost_updates(store, book, {"Item A": 120.0}, confirm_negative=True)
    assert confirmed["requires_confirmation"] is False
    assert confirmed["saved"] == {"Item A": 120.0}
    assert store.get_cost_map() == {"Item A": 120.0}
    assert len(store.cost_history()) == 1

    edited = C.apply_cost_map(sales, store.get_cost_map())
    warnings_df = C.negative_margin_items(edited)
    assert len(warnings_df) == 1
    assert warnings_df.iloc[0]["unit_margin"] == -20.0


# ---- KPI 3.7 — Discount honesty -----------------------------------------

def test_3_7_cost_edit_never_changes_revenue(tmp_path):
    store = SqliteStore(str(tmp_path / "honesty.db"))
    sales = _sales([
        {"receipt_key": "r1", "item_name": "Item A", "qty": 2.0, "unit_price": 100.0, "line_total": 200.0},
        {"receipt_key": "r1", "item_name": "Item B", "qty": 1.0, "unit_price": 50.0, "line_total": 50.0},
        {"receipt_key": "r2", "item_name": "Item A", "qty": 1.0, "unit_price": 100.0, "line_total": 100.0},
    ])
    book = C.build_cost_book(sales)
    store.ensure_menu_items(book)
    revenue_before = M.revenue(sales)
    assert revenue_before == 350.0
    assert M.cost_coverage_pct(sales) == 0.0

    result = C.save_cost_updates(store, book, {"Item A": 40.0, "Item B": 20.0}, source="edit")
    assert result["requires_confirmation"] is False
    edited = C.apply_cost_map(sales, store.get_cost_map())

    assert M.revenue(edited) == revenue_before
    assert float(edited["line_total"].sum()) == revenue_before
    assert M.cost_coverage_pct(edited) == 1.0
    assert M.cogs(edited) == pytest.approx(3 * 40.0 + 1 * 20.0)
    assert M.gross_profit(edited) == pytest.approx(revenue_before - 140.0)

    # Another edit changes COGS/coverage only; revenue stays identical.
    store.set_cost("Item A", 55.0, source="edit")
    edited2 = C.apply_cost_map(sales, store.get_cost_map())
    assert M.revenue(edited2) == revenue_before
    assert M.cogs(edited2) == pytest.approx(3 * 55.0 + 1 * 20.0)


# ---- Deliverable helpers: cost book, bulk paste, sort --------------------

def test_cost_book_sorted_by_revenue_and_searchable():
    sales = _sales([
        {"item_name": "Small", "dish": "Dish S", "line_total": 20.0, "qty": 1.0},
        {"item_name": "Big", "dish": "Dish B", "line_total": 200.0, "qty": 2.0},
        {"item_name": "Big", "dish": "Dish B", "line_total": 100.0, "qty": 1.0},
    ])
    book = C.build_cost_book(sales)
    assert list(book["item_name"]) == ["Big", "Small"]
    assert book.loc[book["item_name"] == "Big", "revenue"].iloc[0] == 300.0
    assert book.loc[book["item_name"] == "Big", "units"].iloc[0] == 3.0
    assert book.loc[book["item_name"] == "Big", "unit_price"].iloc[0] == 100.0
    assert pd.isna(book.loc[book["item_name"] == "Big", "unit_cost"].iloc[0])

    assert list(C.search_cost_book(book, "dish b")["item_name"]) == ["Big"]
    assert list(C.search_cost_book(book, "small")["item_name"]) == ["Small"]
    assert len(C.search_cost_book(book, "")) == 2


def test_cost_notes_save_and_survive_restart(tmp_path):
    db = str(tmp_path / "notes.db")
    store = SqliteStore(db)
    sales = _sales([
        {"item_name": "Item A", "unit_price": 100.0, "line_total": 100.0, "qty": 1.0},
    ])
    book = C.build_cost_book(sales)
    store.ensure_menu_items(book)
    result = C.save_cost_updates(
        store, book, {"Item A": 40.0}, notes={"Item A": "Vendor: Market"}, source="edit"
    )
    assert result["saved"] == {"Item A": 40.0}
    assert result["notes_saved"] == {"Item A": "Vendor: Market"}

    reopened = SqliteStore(db)
    row = reopened.list_costs().set_index("item_name").loc["Item A"]
    assert row["unit_cost"] == 40.0
    assert row["note"] == "Vendor: Market"

    # A note-only edit keeps the cost and does not fabricate a cost change.
    note_only = C.save_cost_updates(
        reopened, reopened.list_costs(), {}, notes={"Item A": "Updated invoice"}
    )
    assert note_only["saved"] == {}
    assert note_only["notes_saved"] == {"Item A": "Updated invoice"}
    again = SqliteStore(db).list_costs().set_index("item_name").loc["Item A"]
    assert again["unit_cost"] == 40.0
    assert again["note"] == "Updated invoice"


def test_bulk_paste_parsing_valid_and_invalid():
    updates, errors = C.parse_bulk_costs(
        "item_name,unit_cost\nBig,120.5\nSmall,40\n\nClear,\n",
        valid_items=["Big", "Small", "Clear"],
    )
    assert errors == []
    assert updates == {"Big": 120.5, "Small": 40.0, "Clear": None}

    tab_updates, tab_errors = C.parse_bulk_costs("Big\t25\nSmall\t30")
    assert tab_errors == []
    assert tab_updates == {"Big": 25.0, "Small": 30.0}

    _, errors = C.parse_bulk_costs("Big,-1\nSmall,abc\nUnknown,5\nBadLine", valid_items=["Big", "Small"])
    joined = " ".join(errors)
    assert "must be >= 0" in joined
    assert "not a number" in joined
    assert "unknown item_name" in joined
    assert "expected item_name" in joined
