"""Currency settings and formatting for Sandwich.

Default is Nigerian Naira (NGN / ₦). Settings can be changed per restaurant via
the Settings page; the app applies them at runtime.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

DEFAULT_CURRENCY = {"code": "NGN", "symbol": "₦"}
_CURRENT = dict(DEFAULT_CURRENCY)

PRESETS = [
    {"code": "NGN", "symbol": "₦", "label": "NGN (₦) - Nigerian Naira"},
    {"code": "USD", "symbol": "$", "label": "USD ($) - US Dollar"},
    {"code": "GBP", "symbol": "£", "label": "GBP (£) - British Pound"},
    {"code": "EUR", "symbol": "€", "label": "EUR (€) - Euro"},
    {"code": "GHS", "symbol": "GH₵", "label": "GHS (GH₵) - Ghanaian Cedi"},
    {"code": "KES", "symbol": "KSh", "label": "KES (KSh) - Kenyan Shilling"},
    {"code": "ZAR", "symbol": "R", "label": "ZAR (R) - South African Rand"},
]


def normalize_currency(code: Any = None, symbol: Any = None) -> dict[str, str]:
    code_text = str(code or DEFAULT_CURRENCY["code"]).strip().upper() or DEFAULT_CURRENCY["code"]
    symbol_text = str(symbol if symbol is not None else DEFAULT_CURRENCY["symbol"]).strip()
    if not symbol_text:
        # fall back to preset symbol if known
        for preset in PRESETS:
            if preset["code"] == code_text:
                symbol_text = preset["symbol"]
                break
        else:
            symbol_text = code_text + " "
    return {"code": code_text, "symbol": symbol_text}


def set_currency(code: Any = None, symbol: Any = None) -> dict[str, str]:
    global _CURRENT
    _CURRENT = normalize_currency(code, symbol)
    return dict(_CURRENT)


def get_currency() -> dict[str, str]:
    return dict(_CURRENT)


def currency_symbol() -> str:
    return _CURRENT["symbol"]


def currency_code() -> str:
    return _CURRENT["code"]


def format_money(value: Any) -> str:
    return f"{_CURRENT['symbol']}{float(value):,.0f}"


def format_optional_money(value: Any, dash: str = "—") -> str:
    if value is None:
        return dash
    try:
        if pd.isna(value):
            return dash
    except (TypeError, ValueError):
        pass
    return format_money(value)
