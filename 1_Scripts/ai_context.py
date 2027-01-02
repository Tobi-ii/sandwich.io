"""Read-only restaurant context for Sandwich AI guidance.

This module builds a tenant-scoped context pack from deterministic metrics.
It never writes to uploads, the database, or source files.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

import metrics as M
import crm as crm_lib
from filters import FilterContext


def _money(value: float | None) -> str:
    if value is None:
        return "unavailable"
    import currency as currency_lib
    cur = currency_lib.get_currency()
    return f"{cur['code']} {value:,.0f}"


def _pct(value: float | None) -> str:
    if value is None:
        return "unavailable"
    return f"{value * 100:.1f}%"


def build_restaurant_context(
    *,
    restaurant: dict[str, Any] | None,
    plan: str | None,
    sales_df: pd.DataFrame | None,
    expenses_df: pd.DataFrame | None,
    filter_context: FilterContext | None = None,
    customers: list[dict[str, Any]] | None = None,
    attributions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a compact, read-only context pack for AI guidance."""
    df = sales_df.copy() if sales_df is not None else pd.DataFrame()
    expenses = expenses_df.copy() if expenses_df is not None else None
    ctx = filter_context or FilterContext()
    measures = M.all_measures(df, expenses, ctx) if not df.empty else {}
    coverage = M.cost_coverage_detail(df) if not df.empty else {"coverage": 0.0, "uncosted_items": 0, "unlocked": False}

    top_items = []
    if not df.empty:
        try:
            ranked = M.top_dishes_by_revenue(df, top=5)
            if not ranked.empty:
                for _, row in ranked.reset_index().iterrows():
                    name = row.get("item_name") or row.get("index") or row.get("Dish")
                    rev = row.get("line_total") or row.get("Revenue")
                    if name is not None:
                        top_items.append({"item": str(name), "revenue": float(rev or 0.0)})
        except Exception:
            top_items = []

    category_mix = []
    if not df.empty:
        try:
            by_cat = M.revenue_by_category(df)
            for name, value in by_cat.head(5).items():
                category_mix.append({"category": str(name), "revenue": float(value)})
        except Exception:
            category_mix = []

    customer_rows = list(customers or [])
    attribution_rows = list(attributions or [])
    receipts = crm_lib.receipt_summaries(df) if not df.empty else []
    coverage = crm_lib.attribution_coverage(receipts, attribution_rows)
    linked_customers = [c for c in customer_rows if int(c.get("linked_receipt_count") or 0) > 0]
    repeat_linked = [c for c in customer_rows if int(c.get("linked_receipt_count") or 0) >= 2]
    top_linked = sorted(
        [c for c in customer_rows if float(c.get("linked_total_spend") or 0) > 0],
        key=lambda c: float(c.get("linked_total_spend") or 0),
        reverse=True,
    )[:3]
    crm = {
        "total_customers": len(customer_rows),
        "consented_customers": sum(1 for c in customer_rows if c.get("consent")),
        "issued_codes": sum(1 for c in customer_rows if c.get("discount_code")),
        "redeemed_codes": sum(1 for c in customer_rows if c.get("discount_status") == "redeemed"),
        "birthdays_next_30_days": len(crm_lib.upcoming_birthdays(customer_rows, days=30)),
        "matched_receipts": int(coverage.get("matched_receipts") or 0),
        "total_receipts": int(coverage.get("total_receipts") or 0),
        "receipt_coverage_pct": float(coverage.get("receipt_coverage_pct") or 0.0),
        "matched_sales": float(coverage.get("matched_sales") or 0.0),
        "sales_coverage_pct": float(coverage.get("sales_coverage_pct") or 0.0),
        "linked_customers": len(linked_customers),
        "repeat_linked_customers": len(repeat_linked),
        "top_linked_customers": [
            {"name": c.get("name"), "spend": float(c.get("linked_total_spend") or 0), "visits": int(c.get("linked_receipt_count") or 0)}
            for c in top_linked
        ],
    }

    gate = {
        "cost_coverage_pct": float(coverage.get("coverage") or 0.0),
        "cost_coverage_label": _pct(float(coverage.get("coverage") or 0.0)),
        "uncosted_items": int(coverage.get("uncosted_items") or 0),
        "unlocked": bool(coverage.get("unlocked")),
        "net_profit_blocked_by_filter": bool(ctx.blocks_net_profit()) if not df.empty else False,
        "blocking_filters": ctx.blocking_labels() if not df.empty else [],
    }

    money = {
        "revenue": measures.get("Revenue"),
        "cogs": measures.get("COGS"),
        "gross_profit": measures.get("Gross Profit"),
        "net_profit": measures.get("Net Profit"),
        "opex": measures.get("OPEX"),
        "avg_ticket": measures.get("Avg Ticket"),
    }

    return {
        "restaurant": {
            "id": (restaurant or {}).get("id"),
            "name": (restaurant or {}).get("name"),
            "slug": (restaurant or {}).get("slug"),
            "plan": plan,
        },
        "filters": {
            "active": bool(ctx.active_count),
            "active_count": int(ctx.active_count),
            "date_start": str(ctx.date_start) if ctx.date_start else None,
            "date_end": str(ctx.date_end) if ctx.date_end else None,
            "categories": list(ctx.categories),
            "payments": list(ctx.payments),
            "dayparts": list(ctx.dayparts),
            "weekdays": list(ctx.weekdays),
        },
        "data": {
            "has_sales": not df.empty,
            "rows": int(len(df)),
            "receipts": int(measures.get("Receipts") or 0),
            "trading_days": int(measures.get("Trading Days") or 0),
        },
        "kpis": {
            "revenue": _money(measures.get("Revenue")),
            "gross_profit": _money(measures.get("Gross Profit")),
            "net_profit": _money(measures.get("Net Profit")),
            "avg_ticket": _money(measures.get("Avg Ticket")),
            "opex": _money(measures.get("OPEX")),
            "cogs": _money(measures.get("COGS")),
            "best_weekday": measures.get("Best Weekday"),
            "peak_hour": measures.get("Peak Hour"),
            "top_dish": measures.get("Top Dish"),
        },
        "raw": money,
        "gate": gate,
        "top_items": top_items,
        "category_mix": category_mix,
        "crm": crm,
    }


def context_prompt(context: dict[str, Any]) -> str:
    """Render context as compact text for a local LLM prompt."""
    r = context.get("restaurant") or {}
    k = context.get("kpis") or {}
    g = context.get("gate") or {}
    crm = context.get("crm") or {}
    lines = [
        f"Restaurant: {r.get('name')} ({r.get('id')}, plan={r.get('plan')})",
        f"Data rows={context.get('data',{}).get('rows',0)} receipts={context.get('data',{}).get('receipts',0)} trading_days={context.get('data',{}).get('trading_days',0)}",
        f"Revenue={k.get('revenue')} Avg ticket={k.get('avg_ticket')} COGS={k.get('cogs')} Gross={k.get('gross_profit')} OPEX={k.get('opex')} Net={k.get('net_profit')}",
        f"Top dish={k.get('top_dish')} Best weekday={k.get('best_weekday')} Peak hour={k.get('peak_hour')}",
        f"Cost coverage={g.get('cost_coverage_label')} unlocked={g.get('unlocked')} uncosted_items={g.get('uncosted_items')} net_blocked_by_filter={g.get('net_profit_blocked_by_filter')} blocking_filters={g.get('blocking_filters')}",
        f"CRM customers={crm.get('total_customers')} consented={crm.get('consented_customers')} birthdays_next_30_days={crm.get('birthdays_next_30_days')} redeemed_codes={crm.get('redeemed_codes')}",
        f"Receipt attribution matched={crm.get('matched_receipts')}/{crm.get('total_receipts')} ({_pct(crm.get('receipt_coverage_pct'))}) matched_sales={_money(crm.get('matched_sales'))} ({_pct(crm.get('sales_coverage_pct'))})",
    ]
    top = context.get("top_items") or []
    if top:
        lines.append("Top items: " + "; ".join(f"{i['item']} ({_money(i['revenue'])})" for i in top))
    return "\n".join(lines)
