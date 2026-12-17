# AGENTS.md — read this first

You are working on **Sandwich**, a restaurant intelligence app for independent restaurants. This is a Phase 0 validation build, not a SaaS.

## Read in this order

1. `PRD.md` — the contract: scope, 39 measures, data model, gating, milestones, KPIs
2. `README.md` — repository map and baseline facts
3. `0_Inputs\README.md` — what each artifact is

## Where the project is

- Product definition: done.
- 2024 baseline data and golden fixture: done.
- Code: **not started**. Begin at **Milestone 0** in `PRD.md` §15.
- The client's 2025/2026 files are private test data. They are not in this repo. Do not read, copy, or summarise them unless the user explicitly asks in the current session.

## First commands

```powershell
cd C:\Users\USER\Downloads\Sandwich
python --version
pip install -r requirements.txt
python -c "import pandas as pd; s=pd.read_csv('0_Inputs/PowerBI_Sales.csv'); print(len(s), s.line_total.sum())"
```

Expected: `33222 99142030.0`

## Non-negotiable rules

1. Revenue is `SUM(line_total)`. Never sum `receipt_total`.
2. Profit is blank below **95%** cost coverage. Blank is correct; zero is a lie.
3. A blank `unit_cost` is uncosted, not zero.
4. Never silently drop rows. Count and explain every exclusion.
5. Do not change a measure definition without updating `PRD.md` and `0_Inputs\golden_2024.json` in the same change.
6. Do not commit client data, the SQLite database, or screenshots with real figures.
7. Phase 0 is Streamlit only. No React, auth, billing, or multi-tenancy.
8. One colour per chart, peak highlighted. No rainbow palettes, no internal chart scrollbars.
9. Insights are deterministic. No LLM-generated numbers in Phase 0.
10. All calculations live in `1_Scripts\`; `3_App\` renders only.

## Milestone discipline

Work M0 → M1 → M2 → M3 → M4 → M5 → M6 → M7, in order. A milestone is complete only when every KPI in its PRD section passes **and** evidence is saved in `5_Handover\evidence\Mx\`.

Do not start the dashboard before the loader and measures pass parity. A polished dashboard on wrong numbers is the failure mode this project exists to avoid.

## Key references

| Need | File |
|---|---|
| Exact DAX for all 39 measures | `0_Inputs\All_39_Measures_Reference.dax` |
| Baseline values for tests | `0_Inputs\golden_2024.json` |
| Cost book / expense schema | `0_Inputs\Fraiche_Cost_Tracker_2024.xlsx` |
| Raw-export flattener | `0_Inputs\flatten_pos_sales.py` |
| Category/dish derivation | `0_Inputs\category_rules.py`, `apply_categories.py` |
| Expense allocation reference | `0_Inputs\build_powerbi.py` (search `expenses_partition`) |
| Owner export instructions | `4_Docs\How_to_Export_Guide.md` |

## Definition of done

Code runs from a clean checkout, tests pass, evidence is saved, `PRD.md` is current, and no client data entered the repository.
