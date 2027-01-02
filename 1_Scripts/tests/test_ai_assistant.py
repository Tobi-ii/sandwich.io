from __future__ import annotations

import os
import sys

import pandas as pd

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, SCRIPTS)

from ai_context import build_restaurant_context  # noqa: E402
from ai_assistant import answer_question, simulate_what_if  # noqa: E402
from filters import FilterContext  # noqa: E402


def _sales_df():
    return pd.DataFrame([
        {
            "receipt_key": "2026-01-01|R1",
            "receipt_no": "R1",
            "date": "2026-01-01",
            "month": "2026-01",
            "datetime": "2026-01-01 12:00:00",
            "item_name": "Jollof Rice",
            "dish": "Jollof Rice",
            "category": "Food",
            "payment": "Cash",
            "daypart": "Lunch",
            "weekday": "Thursday",
            "hour": 12,
            "qty": 2,
            "line_total": 5000.0,
            "receipt_total": 5000.0,
            "unit_cost": 2000.0,
            "line_cogs": 4000.0,
        },
        {
            "receipt_key": "2026-01-02|R2",
            "receipt_no": "R2",
            "date": "2026-01-02",
            "month": "2026-01",
            "datetime": "2026-01-02 19:00:00",
            "item_name": "Chicken",
            "dish": "Chicken",
            "category": "Food",
            "payment": "Card",
            "daypart": "Dinner",
            "weekday": "Friday",
            "hour": 19,
            "qty": 1,
            "line_total": 3000.0,
            "receipt_total": 3000.0,
            "unit_cost": 1000.0,
            "line_cogs": 1000.0,
        },
    ])


def test_context_builds_without_mutating_source():
    df = _sales_df()
    before = df.copy(deep=True)
    ctx = build_restaurant_context(
        restaurant={"id": "rest_001", "name": "Fraiche", "slug": "fraiche"},
        plan="Growth",
        sales_df=df,
        expenses_df=None,
        filter_context=FilterContext(),
        customers=[{"consent": True, "discount_code": "A", "discount_status": "issued"}],
    )
    assert ctx["restaurant"]["name"] == "Fraiche"
    assert ctx["data"]["has_sales"] is True
    assert ctx["crm"]["total_customers"] == 1
    assert df.equals(before)


def test_what_if_simulation_is_in_memory_only():
    df = _sales_df()
    before = df.copy(deep=True)
    ctx = build_restaurant_context(
        restaurant={"id": "rest_001", "name": "Fraiche", "slug": "fraiche"},
        plan="Growth",
        sales_df=df,
        expenses_df=None,
        filter_context=FilterContext(),
        customers=[],
    )
    sim = simulate_what_if(ctx, "what if costs drop 5%")
    assert sim is not None
    assert "in-memory" in sim["title"].lower()
    assert df.equals(before)


def test_answer_question_returns_grounded_summary():
    df = _sales_df()
    ctx = build_restaurant_context(
        restaurant={"id": "rest_001", "name": "Fraiche", "slug": "fraiche"},
        plan="Growth",
        sales_df=df,
        expenses_df=None,
        filter_context=FilterContext(),
        customers=[],
    )
    result = answer_question("give me a performance summary", ctx, use_local_model=False)
    assert result["mode"] == "deterministic"
    assert "Revenue" in result["answer"]
    assert "NGN" in result["answer"]

def test_context_and_answer_include_receipt_attribution():
    df = _sales_df()
    ctx = build_restaurant_context(
        restaurant={"id": "rest_001", "name": "Fraiche", "slug": "fraiche"},
        plan="Growth",
        sales_df=df,
        expenses_df=None,
        filter_context=FilterContext(),
        customers=[{"id": 1, "consent": True, "discount_code": "A", "discount_status": "issued"}],
        attributions=[{"customer_id": 1, "receipt_key": "2026-01-01|R1", "status": "matched", "receipt_total": 5000.0}],
    )
    assert ctx["crm"]["matched_receipts"] == 1
    assert ctx["crm"]["total_receipts"] == 2
    result = answer_question("How many receipts are linked to customers?", ctx, use_local_model=False)
    assert "Linked receipts: 1 of 2" in result["answer"]
    assert "Only linked receipts count" in result["answer"]
