"""Read-only AI guidance for Sandwich.

Design goals:
- Deterministic math/analytics come from existing code and context.
- No Gemini/ChatGPT dependency; optional local Ollama model (open HF models).
- What-if calculations run in-memory only and never mutate uploads/DB.
- Answers are grounded in the provided restaurant context.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable, Mapping
from urllib import request as urlrequest

from ai_context import context_prompt


class AssistantError(ValueError):
    """Base assistant error."""


def _f(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except Exception:
        return None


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


def simulate_what_if(context: Mapping[str, Any], question: str) -> dict[str, Any] | None:
    """Run a simple in-memory simulation from deterministic aggregates.

    Never writes to files or DB. Returns None when no simulation was requested.
    """
    q = (question or "").lower()
    raw = context.get("raw") or {}
    revenue = _f(raw.get("revenue"))
    cogs = _f(raw.get("cogs"))
    opex = _f(raw.get("opex"))
    gross = _f(raw.get("gross_profit"))
    net = _f(raw.get("net_profit"))
    avg_ticket = _f(raw.get("avg_ticket"))

    pct_match = re.search(r"(-?\d+(?:\.\d+)?)\s*%", q)
    pct = float(pct_match.group(1)) / 100.0 if pct_match else None

    # Price/revenue change
    if pct is not None and any(k in q for k in ["price", "revenue", "sales increase", "sell more"]):
        if revenue is None:
            return {"title": "What-if simulation", "lines": ["Revenue is unavailable, so this simulation cannot run."]}
        new_revenue = revenue * (1 + pct)
        new_gross = (gross * (1 + pct)) if gross is not None else None
        # keep opex fixed, adjust gross proportionally only as rough simulation when components exist
        if gross is not None and opex is not None:
            new_net = new_gross - opex if new_gross is not None else None
        elif net is not None:
            # fallback rough estimate
            new_net = net + (new_revenue - revenue)
        else:
            new_net = None
        return {
            "title": "What-if simulation (in-memory, no files changed)",
            "lines": [
                f"Assumption: revenue changes by {_pct(pct)}; costs held constant unless noted.",
                f"Revenue: {_money(revenue)} -> {_money(new_revenue)}",
                f"Gross profit: {_money(gross)} -> {_money(new_gross)}",
                f"Net profit: {_money(net)} -> {_money(new_net)}",
            ],
        }

    # COGS/cost change
    if pct is not None and any(k in q for k in ["cost", "cogs", "ingredient", "food cost"]):
        if cogs is None and gross is None:
            return {"title": "What-if simulation", "lines": ["Cost/profit data is unavailable (cost coverage may be below 95%)."]}
        new_cogs = cogs * (1 + pct) if cogs is not None else None
        if revenue is not None and new_cogs is not None:
            new_gross = revenue - new_cogs
        elif gross is not None and cogs is not None and new_cogs is not None:
            new_gross = gross + (cogs - new_cogs)
        else:
            new_gross = gross
        new_net = (new_gross - opex) if (new_gross is not None and opex is not None) else net
        return {
            "title": "What-if simulation (in-memory, no files changed)",
            "lines": [
                f"Assumption: COGS/ingredient cost changes by {_pct(pct)}; revenue and OPEX held constant.",
                f"COGS: {_money(cogs)} -> {_money(new_cogs)}",
                f"Gross profit: {_money(gross)} -> {_money(new_gross)}",
                f"Net profit: {_money(net)} -> {_money(new_net)}",
            ],
        }

    # OPEX change
    if pct is not None and any(k in q for k in ["opex", "rent", "salary", "expense", "overhead"]):
        if opex is None:
            return {"title": "What-if simulation", "lines": ["OPEX is unavailable for this period."]}
        new_opex = opex * (1 + pct)
        new_net = (gross - new_opex) if gross is not None else (net + (opex - new_opex) if net is not None else None)
        return {
            "title": "What-if simulation (in-memory, no files changed)",
            "lines": [
                f"Assumption: OPEX changes by {_pct(pct)}; revenue and COGS held constant.",
                f"OPEX: {_money(opex)} -> {_money(new_opex)}",
                f"Net profit: {_money(net)} -> {_money(new_net)}",
            ],
        }

    # Volume/orders
    qty_match = re.search(r"(\d+(?:\.\d+)?)\s*(orders?|customers?|tickets?)", q)
    if qty_match and avg_ticket is not None and revenue is not None:
        qty = float(qty_match.group(1))
        delta = qty * avg_ticket
        direction = -1 if any(k in q for k in ["lose", "drop", "fewer", "down"]) else 1
        new_revenue = revenue + (direction * delta)
        new_gross = gross + (direction * delta) if gross is not None else None
        new_net = net + (direction * delta) if net is not None else None
        return {
            "title": "What-if simulation (in-memory, no files changed)",
            "lines": [
                f"Assumption: {qty:g} {'fewer' if direction < 0 else 'more'} orders at avg ticket {_money(avg_ticket)}; margins held constant.",
                f"Revenue: {_money(revenue)} -> {_money(new_revenue)}",
                f"Gross profit: {_money(gross)} -> {_money(new_gross)}",
                f"Net profit: {_money(net)} -> {_money(new_net)}",
            ],
        }

    return None


def _deterministic_answer(question: str, context: Mapping[str, Any]) -> str:
    q = (question or "").strip().lower()
    k = context.get("kpis") or {}
    g = context.get("gate") or {}
    crm = context.get("crm") or {}
    data = context.get("data") or {}

    if not data.get("has_sales"):
        return (
            "I don't have sales data loaded for this restaurant yet. "
            "Upload POS data in Analytics first, then I can explain performance, costs, and what-if scenarios."
        )

    sim = simulate_what_if(context, question)
    if sim:
        return "\n".join([sim["title"], *[f"- {line}" for line in sim["lines"]]])

    if any(x in q for x in ["net profit", "why net", "locked", "cost coverage", "uncosted"]):
        lines = [
            f"Cost coverage is {g.get('cost_coverage_label')} ({g.get('uncosted_items', 0)} uncosted items).",
            "Net profit is only shown when coverage is >= 95% and the view is not sliced by category/payment/daypart.",
        ]
        if g.get("net_profit_blocked_by_filter"):
            lines.append(f"Current filters block net profit: {', '.join(g.get('blocking_filters') or [])}.")
        lines.append(f"Current net profit: {k.get('net_profit')}.")
        return "\n".join(f"- {l}" for l in lines)

    if any(x in q for x in ["how did", "performance", "summary", "overview", "this month", "sales"]):
        return "\n".join([
            f"- Revenue: {k.get('revenue')} across {data.get('receipts', 0)} receipts ({data.get('trading_days', 0)} trading days).",
            f"- Avg ticket: {k.get('avg_ticket')}. Best weekday: {k.get('best_weekday')}. Peak hour: {k.get('peak_hour')}.",
            f"- Top dish: {k.get('top_dish')}.",
            f"- Gross profit: {k.get('gross_profit')} (COGS {k.get('cogs')}, OPEX {k.get('opex')}). Net profit: {k.get('net_profit')}.",
            f"- Data gate: cost coverage {g.get('cost_coverage_label')}, uncosted items {g.get('uncosted_items', 0)}.",
        ])

    if any(x in q for x in ["receipt match", "linked receipt", "linked customer", "attribution", "linked sales", "who bought", "purchase history", "receipts are linked", "linked to customers"]):
        return "\n".join([
            f"- Linked receipts: {crm.get('matched_receipts', 0)} of {crm.get('total_receipts', 0)} ({_pct(crm.get('receipt_coverage_pct') or 0.0)}). Matched sales: {_money(crm.get('matched_sales'))} ({_pct(crm.get('sales_coverage_pct') or 0.0)} of visible sales)." ,
            f"- Customers: {crm.get('total_customers', 0)} total, {crm.get('consented_customers', 0)} consented.",
            "- Only linked receipts count as a customer's purchase history. Anonymous/unlinked sales stay anonymous.",
            "- Next step: in Customers, use Receipt matching to link a receipt to a confirmed customer (phone/QR/manual). Unmatch mistakes; never guess.",
        ])

    if any(x in q for x in ["customer", "crm", "birthday", "message", "campaign", "whatsapp", "email"]):
        return "\n".join([
            f"- Customers: {crm.get('total_customers', 0)} total, {crm.get('consented_customers', 0)} consented.",
            f"- Birthdays in next 30 days: {crm.get('birthdays_next_30_days', 0)}.",
            f"- Discount codes redeemed: {crm.get('redeemed_codes', 0)} of {crm.get('issued_codes', 0)} issued.",
            f"- Receipt linkage: {crm.get('matched_receipts', 0)}/{crm.get('total_receipts', 0)} receipts linked ({_pct(crm.get('receipt_coverage_pct') or 0.0)})." ,
            "- Next step: use Growth outreach to pick a segment/template, preview consented recipients, then send via configured sender identity or export CSV.",
        ])

    if any(x in q for x in ["what should i do", "improve", "recommend", "advice", "next"]):
        advice = []
        if not g.get("unlocked"):
            advice.append(f"Finish cost coverage ({g.get('cost_coverage_label')} now). Add unit costs for uncosted items to unlock gross/net profit.")
        if (crm.get('consented_customers') or 0) > 0 and (crm.get('birthdays_next_30_days') or 0) > 0:
            advice.append("Send a birthday batch to consented customers (low effort, high relevance).")
        if k.get('top_dish'):
            advice.append(f"Protect and promote top performer: {k.get('top_dish')}.")
        advice.append("Use a what-if simulation before changing prices/costs (e.g. 'what if costs drop 5%').")
        return "\n".join(f"- {a}" for a in advice)

    # Default grounded summary
    return "\n".join([
        f"- I can answer using this restaurant's loaded data only.",
        f"- Revenue {k.get('revenue')}, net profit {k.get('net_profit')}, cost coverage {g.get('cost_coverage_label')}.",
        "- Ask for: performance summary, why net profit is locked, CRM next steps, or a what-if like 'what if costs drop 5%'.",
    ])


def _try_ollama(question: str, context: Mapping[str, Any]) -> str | None:
    """Optional local-model answer via Ollama (no Gemini/ChatGPT)."""
    base = os.environ.get("SANDWICH_OLLAMA_URL", "http://localhost:11434").rstrip("/")
    model = os.environ.get("SANDWICH_OLLAMA_MODEL", "").strip()
    if not model:
        return None
    prompt = (
        "You are Sandwich AI, a restaurant assistant. Use ONLY the context below. "
        "Do not invent numbers. Do not claim to have changed files or database. "
        "Calculations are deterministic and what-if simulations are in-memory only. "
        "Be concise and practical.\n\n"
        f"CONTEXT:\n{context_prompt(context)}\n\n"
        f"QUESTION:\n{question}\n\nANSWER:"
    )
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.2},
    }).encode("utf-8")
    req = urlrequest.Request(
        f"{base}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlrequest.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    text = str(body.get("response") or "").strip()
    return text or None


def answer_question(
    question: str,
    context: Mapping[str, Any],
    *,
    use_local_model: bool = True,
) -> dict[str, Any]:
    """Return a grounded answer. Uses local Ollama when configured, else deterministic."""
    question = (question or "").strip()
    if not question:
        return {"answer": "Ask a question about sales, profit, customers, or run a what-if simulation.", "mode": "empty"}

    # Always compute deterministic simulation/answer first.
    deterministic = _deterministic_answer(question, context)
    sim = simulate_what_if(context, question)

    model_answer = _try_ollama(question, context) if (use_local_model and not sim) else None
    if model_answer:
        # Keep deterministic facts visible.
        answer = model_answer.strip() + "\n\n---\nDeterministic facts:\n" + deterministic
        return {"answer": answer, "mode": "ollama+deterministic", "simulation": sim}

    return {"answer": deterministic, "mode": "deterministic", "simulation": sim}
