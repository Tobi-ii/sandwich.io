#!/usr/bin/env python3
"""
Enrich the flattened POS sales CSV with item metadata from the "Item Summary"
export: department, the summary's average unit price, and a derived category
that fills in the POS "System" catch-all department.

Usage:
    python enrich_items.py "Books 2024 Full Breakdown_items.csv" "Book1 2024 new.xlsx" out.csv

The Item Summary layout (blank cells dropped) is either:
    6 cells: Department, Item Name, Qty Sold, Ext Price, Ext Cost, Margin %
    7 cells: Department, System, Item Name, Qty Sold, Ext Price, Ext Cost, Margin %
Department subtotal / grand-total rows are ignored.

`category` is authoritative (the POS department) for real departments and is
derived heuristically from the item name only for the "System" catch-all.
"""
import sys
from pathlib import Path

import pandas as pd

from flatten_pos_sales import load_rows

# ---- keyword rules (order matters) -----------------------------------------
PACKAGING = ["TAKEAWAY", "PACK", "DISPATCH", "DELIVERY"]
DRINK = ["WATER", "COKE", "FANTA", "SPRITE", "PEPSI", "TEEM", "MIRANDA", "CHIVITA",
         "CHI EXOTIC", "FAYROUZ", "HOLLANDIA", "MALTA", "MALTINA", "AMSTEL", "MONSTER",
         "SCHWEPPS", "SMIRNOFF", "BUDWEISER", "COUSINS", "TIGERNUT", "VITAMILK",
         "FRESHYO", "ZOBO", "CHAMDOR", "POWER HORSE", "MILK", "WINE", "DRINK"]
RICE = ["RICE", "JOLLOF", "JAMBALAYA", "BASMATI", "SPAGHETTI", "PASTA", "NOODLES"]
SOUP = ["SOUP", "AFANG", "OGBONO", "OKRA", "EFO", "EDIKA", "ATAMA", "BITTERLEAF",
        "MELON", "VEGETABLE", "FISHERMAN", "SEAFOOD", "OFE", "UKWO", "PEPPERSOUP",
        "EDITAN", "BANGA", "EGUSI"]
PROTEIN = ["CHICKEN", "BEEF", "GOAT", "TURKEY", "FISH", "CROAKER", "CATFISH", "TITUS",
           "SNAIL", "SHRIMP", "CRAB", "INTESTINE", "COW LEG", "PONMO", "ASUN", "MEAT",
           "PEPPERED", "ISI EWU"]
SNACKS = ["CHIN CHIN", "CHIPS"]
SAUCE = ["SAUCE", "STEW"]
SIDES = ["FUFU", "GARRI", "SEMO", "WHEAT", "POUNDO", "AMALA", "EWEDU", "GBEGIRI",
         "PLANTAIN", "YAM", "POTATO", "BEANS", "EWA", "MOI MOI", "SALAD", "COLESLAW",
         "ABACHA", "NKWOBI", "PINEAPPLE", "FRUIT", "EGG"]


def derive_category(name):
    n = name.upper()
    for keywords, label in ((PACKAGING, "PACKAGING & FEES"),
                            (DRINK, "DRINK"),
                            (RICE, "RICE"),
                            (SOUP, "SOUP"),
                            (PROTEIN, "PROTEIN"),
                            (SNACKS, "SNACKS"),
                            (SIDES, "SIDES"),
                            (SAUCE, "SAUCE & STEW")):
        if any(k in n for k in keywords):
            return label
    return "OTHER"


def load_item_summary(path):
    """Return {item_name: {department, summary_qty, summary_ext, avg_unit_price}}."""
    items = {}
    for t in load_rows(path):
        if len(t) == 6:
            dept, name = t[0], t[1]
            qty_s, ext_s = t[2], t[3]
        elif len(t) == 7:
            dept, name = t[0], t[2]
            qty_s, ext_s = t[3], t[4]
        else:
            continue
        if dept.lower() == "department" or name.lower() == "item name":
            continue
        try:
            qty = float(qty_s.replace(",", ""))
            ext = float(ext_s.replace(",", ""))
        except (ValueError, AttributeError):
            continue
        rec = items.setdefault(name, {"department": dept,
                                      "summary_qty": 0.0,
                                      "summary_ext": 0.0})
        rec["summary_qty"] += qty
        rec["summary_ext"] += ext
    for rec in items.values():
        q = rec["summary_qty"]
        rec["avg_unit_price"] = round(rec["summary_ext"] / q, 2) if q else None
    return items


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    csv_path = Path(sys.argv[1])
    summary_path = Path(sys.argv[2])
    out_path = Path(sys.argv[3]) if len(sys.argv) > 3 else \
        csv_path.with_name(csv_path.stem + "_enriched.csv")

    df = pd.read_csv(csv_path)
    items = load_item_summary(summary_path)

    meta = pd.DataFrame([
        {"item_name": name,
         "department": rec["department"],
         "category": rec["department"] if rec["department"] != "System"
                     else derive_category(name),
         "avg_unit_price": rec["avg_unit_price"]}
        for name, rec in items.items()
    ])
    df = df.merge(meta, on="item_name", how="left")

    cols = ["date", "time", "receipt", "receipt_type", "payment", "customer",
            "item_no", "item_name", "department", "category", "qty", "unit_price",
            "line_total", "receipt_qty", "receipt_total", "avg_unit_price"]
    df = df[cols]
    df.to_csv(out_path, index=False, encoding="utf-8-sig")

    print(f"{len(df)} rows enriched -> {out_path}")
    print(f"items with no department match: {df['department'].isna().sum()}")
    print(f"items still OTHER: {(df['category'] == 'OTHER').sum()}")
    print("categories:", ", ".join(sorted(df['category'].dropna().unique())))
    print(f"total qty: {df['qty'].sum():,.0f} | total line sales: {df['line_total'].sum():,.0f}")


if __name__ == "__main__":
    main()
