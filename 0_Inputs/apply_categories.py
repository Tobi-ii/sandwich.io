#!/usr/bin/env python3
"""
Add category / dish / size_code to a flattened POS sales file (output of
flatten_pos_sales.py or your enriched CSV), using category_map.csv.

Usage:
    python apply_categories.py sales_2025_items.csv
    python apply_categories.py sales_2025_items.csv category_map.csv sales_2025_final.csv
    python apply_categories.py sales_2025_items.csv --append-new

What it does
  * Every item_name found in category_map.csv gets the mapped category/dish/size_code.
  * Any item_name NOT in the map (a new menu item) gets a suggestion from category_rules.py,
    is marked category_source = "suggested", and is written to new_items_to_review.csv.
  * With --append-new those suggestions are added to category_map.csv (confidence "New - review")
    so next year's run treats them as known. Review and correct them in the map afterwards.
"""
import sys
from pathlib import Path

import pandas as pd

import paths
from category_rules import classify


def read_any(path):
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(p)
    return pd.read_csv(p, encoding="utf-8-sig")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    append_new = "--append-new" in sys.argv
    if not args:
        sys.exit(__doc__)
    src = Path(args[0])
    map_path = Path(args[1]) if len(args) > 1 else paths.CATEGORY_MAP
    dst = Path(args[2]) if len(args) > 2 else src.with_name(src.stem + "_categorized.csv")

    sales = read_any(src)
    if "item_name" not in sales.columns:
        sys.exit("The sales file needs an item_name column (use the flattened export).")
    cmap = pd.read_csv(map_path, encoding="utf-8-sig", dtype=str).fillna("")
    cmap["item_name"] = cmap["item_name"].str.strip()
    lookup = cmap.drop_duplicates("item_name").set_index("item_name")

    sales["item_name"] = sales["item_name"].astype(str).str.strip()
    for col in ("category", "dish", "size_code", "size_meaning"):
        sales.drop(columns=[col], errors="ignore", inplace=True)
    join_cols = [c for c in ("category", "dish", "size_code", "size_meaning") if c in lookup.columns]
    out = sales.join(lookup[join_cols], on="item_name")
    out["category_source"] = "map"

    missing = out["category"].isna()
    new_rows = []
    for name in sorted(out.loc[missing, "item_name"].unique()):
        cat, dish, size, _ = classify(name)
        mask = out["item_name"] == name
        out.loc[mask, ["category", "dish", "size_code"]] = [cat, dish, size]
        out.loc[mask, "category_source"] = "suggested"
        qty = out.loc[mask, "qty"].sum() if "qty" in out else None
        rev = out.loc[mask, "line_total"].sum() if "line_total" in out else None
        new_rows.append({"item_name": name, "category": cat, "dish": dish, "size_code": size,
                         "confidence": "New - review", "qty": qty, "revenue": rev})

    out.to_csv(dst, index=False, encoding="utf-8-sig")
    print(f"{len(out)} rows -> {dst}")
    print(f"Mapped from category_map.csv: {(~missing).sum()} rows; suggested for new items: {missing.sum()} rows")

    if new_rows:
        review = pd.DataFrame(new_rows).sort_values("revenue", ascending=False, na_position="last")
        review_path = src.with_name("new_items_to_review.csv")
        review.to_csv(review_path, index=False, encoding="utf-8-sig")
        print(f"{len(review)} new item name(s) not in the map. Review them in {review_path}:")
        print(review[["item_name", "category", "revenue"]].to_string(index=False))
        if append_new:
            add = review[["item_name", "category", "dish", "size_code", "confidence"]]
            pd.concat([cmap, add], ignore_index=True).to_csv(map_path, index=False, encoding="utf-8-sig")
            print(f"Appended {len(add)} item(s) to {map_path}. Correct any wrong ones there.")
    else:
        print("Every item name was already in the map.")


if __name__ == "__main__":
    main()
