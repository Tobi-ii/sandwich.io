# Inputs — frozen reference material

Everything in this folder is **input**, not product code. Do not edit these files; copy what you need into `1_Scripts\` or `2_Data\`.

## Inventory

| File | What it is | Use it for |
|---|---|---|
| `PowerBI_Sales.csv` | 2024 fact table: 33,222 rows, 16 columns | Development baseline and parity input |
| `PowerBI_Calendar.csv` | 2024 calendar table | Add only if a date table is needed (M6+) |
| `golden_2024.json` | Frozen baseline: totals, breakdowns, weekday/hour peaks | Source of truth for parity tests (M2) |
| `All_39_Measures_Reference.dax` | All 39 DAX measures extracted from the model | Behavioural specification for the Python port |
| `PowerBI_Measures.dax` | Older 12-measure document | Historical context only; superseded |
| `Fraiche_Cost_Tracker_2024.xlsx` | `Item Costs` (320 rows), `Expenses` (61 rows), `Notes` | Cost-book and expense-ledger schema |
| `flatten_pos_sales.py` | QuickBooks "Sales Detail" flattener | Starting point for real POS exports |
| `apply_categories.py`, `category_rules.py` | Rules that turn POS item names into `category`, `dish`, `size` | Needed to recreate the 16-column schema from a raw export |
| `enrich_items.py`, `update_meanings.py` | Item enrichment and size-meaning updates | Same |
| `make_powerbi_table.py`, `run_all.py` | End-to-end pipeline that produced `PowerBI_Sales.csv` | Reference for ingestion order |
| `build_powerbi.py` | Power BI report generator (model, measures, M queries, pages) | Reference for measure semantics and expense allocation |
| `paths_reference.py` | Original path conventions | Reference only; replace with local config |

## Baseline verification

```powershell
python -c "import pandas as pd; s=pd.read_csv('0_Inputs/PowerBI_Sales.csv'); print(len(s), s.line_total.sum())"
```

Expected:

```
33222 99142030.0
```

## The 16-column schema

```
date, time, receipt, receipt_key, payment, item_no, item_name, category,
dish, size_code, size_meaning, qty, unit_price, line_total, hour, daypart
```

`line_total` is the only revenue column. `receipt_total` must never be summed.

## Pipeline order used to build the baseline

1. `flatten_pos_sales.py` — receipt rows + item rows → tidy item lines.
2. `apply_categories.py` / `category_rules.py` — assign `category`, `dish`, `size`.
3. `enrich_items.py` — normalise item names and sizes.
4. `make_powerbi_table.py` — add `receipt_key`, `hour`, `daypart`, and write the CSV.

Check each script's docstring for its exact inputs. They were written for the 2024 export; the 2025/2026 rehearsal (M6) decides whether they still fit.

## Client data rule

The client's 2025 and 2026 exports are **not here**. They are held privately by the user as test data. Do not read, copy, or summarise them unless the user explicitly asks in that session. Never commit them.
