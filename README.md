# Sandwich — Restaurant Intelligence

**Take your business apart. Understand what makes it work.**
Restaurant intelligence, one layer at a time.

This repository is the Phase 0 validation build: a Streamlit app that turns a restaurant's POS export, cost book and expense ledger into a six-page business intelligence dashboard with an honest 95% cost-coverage gate.

**Read `PRD.md` before writing code.** It defines the product, the 39 measures, the data contract, and the milestones that gate progress.

---

## Where things stand

| Item | Status |
|---|---|
| Product definition | Locked (PRD v1.0) |
| 2024 baseline data | In `0_Inputs\PowerBI_Sales.csv` |
| Golden baseline fixture | In `0_Inputs\golden_2024.json` |
| Measure specification | In `0_Inputs\All_39_Measures_Reference.dax` |
| Code | Not started — begin at Milestone 0 |
| Client 2025/2026 data | Private; not in this repo; do not inspect without explicit instruction |
| Owner pilot | Not started; blocked until M6 passes |

---

## First 30 minutes for a new agent

1. Read `PRD.md` §0, §10, §11, §12, §15.
2. Read `0_Inputs\README.md` for the artifact inventory.
3. Confirm Python works and dependencies install:

   ```powershell
   cd C:\Users\USER\Downloads\Sandwich
   python --version
   pip install -r requirements.txt
   ```

4. Run the baseline sanity check:

   ```powershell
   python -c "import pandas as pd; s=pd.read_csv('0_Inputs/PowerBI_Sales.csv'); print(len(s), s.line_total.sum())"
   ```

   Expected: `33222 99142030.0`

5. Start **M0**: create `1_Scripts\schema.py`, load the CSV, and write the evidence file. Do not open a dashboard task first.

---

## Repository map

```
Sandwich\
├── PRD.md                  the contract: scope, metrics, milestones, KPIs
├── README.md               this file
├── requirements.txt
├── .gitignore
├── 0_Inputs\               frozen inputs — do not edit
│   ├── PowerBI_Sales.csv           2024 fact table (33,222 rows)
│   ├── PowerBI_Calendar.csv        2024 calendar
│   ├── golden_2024.json            baseline for parity tests
│   ├── All_39_Measures_Reference.dax
│   ├── PowerBI_Measures.dax        older 12-measure doc (superseded)
│   ├── Fraiche_Cost_Tracker_2024.xlsx
│   ├── flatten_pos_sales.py        QuickBooks flattener
│   ├── build_powerbi.py            reference implementation
│   └── paths_reference.py
├── 1_Scripts\              pipeline, metrics, tests
├── 2_Data\                 SQLite DB and uploads (git-ignored)
├── 3_App\                  Streamlit application
├── 4_Docs\                 export guide, user docs
└── 5_Handover\             evidence, screenshots, pilot notes
```

---

## Build order (do not reorder)

| Milestone | Deliverable | Gate |
|---|---|---|
| M0 | Schema + baseline loader | 8/8 baseline KPIs match |
| M1 | Upload + validation UI | 8/8 bad files rejected with clear messages |
| M2 | 39 measures + parity tests | 39/39 match the golden fixture |
| M3 | Cost book + expenses + gate | Correct at 0/40/94.9/95/100% |
| M4 | Six pages + filters | 3 testers answer each page's question |
| M5 | PDF + CSV export | Values match the screen |
| M6 | Private 2025/2026 rehearsal | No crash, no unexplained warning, 2024 still passes |
| M7 | Owner pilot | 5–6 of the seven pilot KPIs |

Evidence for every gate goes in `5_Handover\evidence\Mx\`. A milestone without evidence is not complete.

---

## Hard rules

1. **Never sum `receipt_total`.** Revenue is `SUM(line_total)`.
2. **Never show profit below 95% cost coverage.** Blank is correct; zero is a lie.
3. **A blank `unit_cost` is not zero.** It is uncosted.
4. **Never silently drop rows.** Count and explain every exclusion.
5. **Do not change a measure definition** without updating `PRD.md` and `golden_2024.json` in the same change.
6. **Do not commit client data.** 2025/2026 files, screenshots with real figures, and the SQLite database stay out of git.
7. **Do not touch the client's 2025/2026 files** unless the user explicitly asks in the current session.
8. **Do not build React, auth, billing, or multi-tenancy** in Phase 0.
9. **One colour per chart**, peak highlighted. No rainbow palettes, no internal chart scrollbars.
10. **Deterministic insights only.** No LLM-generated numbers in Phase 0.

---

## Baseline facts (2024, costs empty)

| Metric | Value |
|---|---|
| Revenue | ₦99,142,030 |
| Receipts | 9,267 |
| Trading days | 353 |
| Units | 46,617 |
| Menu income | ₦95,398,050 |
| Menu units | 36,631 |
| Menu dishes | 181 |
| OPEX | ₦12,440,000 |
| Coverage | 0.0% |
| Gross / Net profit | blank (gated) |
| Top dish | Fisherman Soup — ₦8,964,300 |
| Best weekday | Saturday — ₦307,857 per trading day |
| Peak hour | 20:00 |

Full values, including every breakdown, are in `0_Inputs\golden_2024.json`.

---

## Environment

- Python 3.11+
- Windows 10/11 (development machine)
- No Power BI installation required to run Sandwich
- Currency: Nigerian naira (₦)

Run the app once `3_App\app.py` exists:

```powershell
streamlit run 3_App\app.py
```

---

## Data handling

- The 2024 dataset is the development baseline.
- The client's 2025/2026 exports are **test data held privately by the user**. They are not part of this repository and must not be read, copied, or summarised unless the user asks in that session.
- Any public portfolio material uses an anonymised dataset with the client name replaced by "Demo Restaurant".
- `2_Data\` is git-ignored.

---

## Definition of done

Before calling any task finished:

1. It runs from a clean checkout with `pip install -r requirements.txt`.
2. Tests pass.
3. Evidence is saved under `5_Handover\evidence\`.
4. `PRD.md` reflects any changed definition or scope.
5. No client data entered the repository.

---

## Supporting documents

- `PRD.md` — product requirements, metric dictionary, milestones, KPIs
- `4_Docs\How_to_Export_Guide.md` — the owner-facing export instructions (draft)
- `5_Handover\README.md` — what the pilot package will contain
