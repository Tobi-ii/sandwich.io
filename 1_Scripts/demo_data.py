"""Deterministic fake restaurant data for the public demo dashboard.

This is synthetic data only. It follows the 16-column sales schema contract so
every measure and chart runs through the real calculation layer.
"""

from __future__ import annotations

from datetime import date, timedelta
import numpy as np
import pandas as pd

from schema import SALES_COLUMNS, add_derived

# item_name, dish, category, unit_price, unit_cost, pick_weight
_ITEMS = [
    ("Jollof Rice", "Jollof Rice", "Rice, Pasta & Beans", 3500.0, 1350.0, 1.4),
    ("Fried Rice", "Fried Rice", "Rice, Pasta & Beans", 3800.0, 1450.0, 1.1),
    ("White Rice & Stew", "White Rice", "Rice, Pasta & Beans", 3000.0, 1100.0, 0.9),
    ("Afang Soup", "Afang Soup", "Soups & Swallow Combos", 4800.0, 2000.0, 1.3),
    ("Fisherman Soup", "Fisherman Soup", "Soups & Swallow Combos", 5200.0, 2300.0, 1.2),
    ("Vegetable Soup", "Vegetable Soup", "Soups & Swallow Combos", 4200.0, 1700.0, 0.9),
    ("Pepper Soup", "Pepper Soup", "Peppersoup", 4500.0, 1850.0, 0.9),
    ("Grilled Chicken", "Chicken", "Proteins", 3200.0, 1400.0, 1.3),
    ("Grilled Turkey", "Turkey", "Proteins", 4800.0, 2300.0, 0.9),
    ("Beef", "Beef", "Proteins", 2600.0, 1150.0, 1.1),
    ("Pounded Yam", "Swallow", "Swallow & Extras", 1600.0, 550.0, 1.1),
    ("Plantain", "Plantain", "Swallow & Extras", 1200.0, 450.0, 0.7),
    ("Bottled Water", "Water", "Drinks", 500.0, 200.0, 1.5),
    ("Chapman", "Chapman", "Drinks", 1500.0, 550.0, 1.0),
    ("Zobo", "Zobo", "Drinks", 1200.0, 400.0, 0.8),
    ("Takeaway Pack", "Takeaway", "Packaging & Fees", 200.0, 80.0, 1.0),
    ("Delivery Fee", "Takeaway", "Packaging & Fees", 700.0, 250.0, 0.5),
]

_HOURS = np.array([9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21])
_HOUR_P = np.array([0.02, 0.04, 0.07, 0.11, 0.12, 0.10, 0.07, 0.06, 0.07, 0.09, 0.11, 0.09, 0.05])
_HOUR_P = _HOUR_P / _HOUR_P.sum()
_PAYMENTS = ["Debit Card", "Cash", "Transfer"]
_PAY_P = [0.68, 0.10, 0.22]

_MONTHLY_EXPENSES = [
    ("Staff salaries", "Salaries & Wages", 700000.0),
    ("Rent", "Rent & Property", 250000.0),
    ("Electricity & water", "Utilities", 80000.0),
    ("Generator diesel", "Fuel", 100000.0),
    ("Marketing & supplies", "Miscellaneous", 60000.0),
]


def build_demo_data(seed: int = 42):
    """Return (sales_df, expenses_df) of deterministic synthetic data."""
    rng = np.random.default_rng(seed)
    weights = np.array([it[5] for it in _ITEMS], dtype=float)
    weights = weights / weights.sum()

    rows = []
    receipt_id = 0
    day = date(2024, 1, 1)
    end = date(2024, 6, 30)
    while day <= end:
        base = 9 if day.weekday() == 6 else 13
        n_receipts = int(rng.integers(max(5, base - 3), base + 4))
        for _ in range(n_receipts):
            receipt_id += 1
            receipt_key = f"DEMO-{receipt_id:06d}"
            hour = int(rng.choice(_HOURS, p=_HOUR_P))
            if hour < 11:
                daypart = "Morning"
            elif hour < 15:
                daypart = "Lunch"
            elif hour < 18:
                daypart = "Afternoon"
            else:
                daypart = "Evening"
            payment = str(rng.choice(_PAYMENTS, p=_PAY_P))
            n_items = int(rng.integers(1, 4))
            picks = rng.choice(len(_ITEMS), size=n_items, replace=True, p=weights)
            for item_no, idx in enumerate(picks, start=1):
                item_name, dish, category, price, cost, _ = _ITEMS[int(idx)]
                max_qty = 3 if category in ("Drinks", "Packaging & Fees") else 2
                qty = int(rng.integers(1, max_qty + 1))
                rows.append({
                    "date": day,
                    "time": f"{hour:02d}:{int(rng.integers(0, 60)):02d}",
                    "receipt": receipt_id,
                    "receipt_key": receipt_key,
                    "payment": payment,
                    "item_no": item_no,
                    "item_name": item_name,
                    "category": category,
                    "dish": dish,
                    "size_code": "",
                    "size_meaning": "",
                    "qty": float(qty),
                    "unit_price": float(price),
                    "line_total": float(qty * price),
                    "hour": hour,
                    "daypart": daypart,
                })
        day += timedelta(days=1)

    df = pd.DataFrame(rows, columns=SALES_COLUMNS)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df["receipt"] = df["receipt"].astype("int64")
    df["item_no"] = df["item_no"].astype("int64")
    df["qty"] = df["qty"].astype("float64")
    df["unit_price"] = df["unit_price"].astype("float64")
    df["line_total"] = df["line_total"].astype("float64")
    df["hour"] = df["hour"].astype("int64")
    cost_map = {it[0]: float(it[4]) for it in _ITEMS}
    df["unit_cost"] = df["item_name"].map(cost_map).astype("float64")
    df = add_derived(df)

    ex_rows = []
    for ts in pd.date_range("2024-01-01", "2024-06-01", freq="MS"):
        month = ts.date()
        for detail, category, amount in _MONTHLY_EXPENSES:
            ex_rows.append({
                "date": month,
                "amount": float(amount),
                "spread": "month",
                "category": category,
                "detail": detail,
            })
    ex = pd.DataFrame(ex_rows)
    return df, ex
