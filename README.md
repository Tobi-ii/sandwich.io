# Sandwich — Restaurant Intelligence

**Take your business apart. Understand what makes it work.**
Restaurant intelligence, one layer at a time.

This repository is the Phase 0 validation build: a Streamlit app that turns a restaurant's POS export, cost book and expense ledger into a six-tab business intelligence dashboard with an honest 95% cost-coverage gate.

**Read `PRD.md` before writing code.** It defines the product, the 39 measures, the data contract, and the milestones that gate progress.

---

## Where things stand

| Item | Status |
|---|---|
| Product definition | Locked (PRD v1.0) |
| 2024 baseline data | Local `0_Inputs\PowerBI_Sales.csv` (git-ignored, not pushed) |
| Golden baseline fixture | In `0_Inputs\golden_2024.json` |
| Measure specification | In `0_Inputs\All_39_Measures_Reference.dax` |
| Phase 0 app | Built — public Home, Analytics preview and Pricing; demo sign-in/sign-up/checkout; upload CSV or Excel → review → costs → six-tab dashboard with collapsible shared filters (`3_App\app.py`) |
| Customer CRM layer | Built for the single demo restaurant (`Fraiche`): login-free QR signup at `?join=fraiche`, configurable one-time discount codes, Customers workspace with refresh, side passport detail, Starter/Growth gating, batch outreach (CSV/WhatsApp/mailto fallback; provider-backed send when configured) and tenant-scoped message log (`1_Scripts\\crm.py`, `1_Scripts\\messaging.py`, `3_App\\crm_views.py`) |
| Automated tests | `python -m pytest -q` ? 96 passed |
| Milestone evidence | `M0`?`M5`, `M8` and `M9` folders exist; **M0, M1, M2, M3 and M5 are complete**; M4 has automated/browser evidence for 4.1?4.2 and 4.4?4.8 with **4.3 manual tester sign-off pending**; M5 evidence is saved in `5_Handover\\evidence\\M5\\`; CRM foundation evidence is in `5_Handover\\evidence\\M8\\evidence.md`; CRM improvements in `5_Handover\\evidence\\M9\\evidence.md` |
| Client 2025/2026 data | Private; not in this repo; do not inspect without explicit instruction |
| Owner pilot | Not started; blocked until M6 passes |

Demo login for the local build: **`Frainche`** / **`resturanttest`**.

---

## Milestone status (what is actually done)

| Milestone | Status | Remaining work |
|---|---|---|
| M0 — Baseline | Evidence saved in `5_Handover\evidence\M0\baseline.txt`; values match `golden_2024.json` | None |
| M1 — Ingestion/validation | Complete | Evidence saved in `5_Handover\evidence\M1\ingest.md`; 8/8 bad fixtures rejected on the upload screen; UTF-8/BOM accepted, Latin-1 rejected with guidance; same-period re-upload prompts and archives the superseded version |
| M2 — Metric parity | Complete | Evidence saved in `5_Handover\evidence\M2\parity.md`; 39/39 measures unit-tested and matched to `golden_2024.json`; breakdowns, OPEX monthly allocation, gate and ranks verified |
| M3 — Costs/expenses/gate | Complete | Evidence saved in `5_Handover\evidence\M3\evidence.md`; SQLite persistence + edit history, cost book search/sort/bulk paste, expense entry with spread + daily preview, gate boundaries, coverage realism (top 30 = 55.19%, top 71 = 80.33%), negative-margin confirmation and discount honesty all verified |
| M4 — Six pages/filters | Implemented; 4.3 manual pending | Evidence saved in `5_Handover\evidence\M4\evidence.md` (`browser_layout.txt`, `performance.txt`); 30/30 filter propagation, 6/6 pages, no internal scrollbars at 1280x720/1440x900, empty states, warm performance, cross-page consistency and colour discipline verified; **4.3 requires 3 non-technical testers to answer each page's question unaided (>= 2/3 per page)** |
| M5 — Reporting/export | Complete | Evidence saved in `5_Handover\evidence\M5\evidence.md` (`export.txt`, `performance.txt`); six-page PDF in PRD page order with active filters/timestamp, KPI parity with screen, filtered sales CSV and ranked-menu CSV with deterministic names, ≤15 s / ≤10 MB, and failure-safe export panel verified |
| M6 – Private rehearsal | Blocked | Needs explicit user approval and the private 2025/2026 files |
| M7 – Owner pilot | Not started | Runs only after M6 passes |
| M8 – Customer CRM foundation | Complete (approved new layer) | QR capture, discount lifecycle, Customer workspace, Starter/Growth gating, Enterprise no-send stub and tenant-scoped tables; evidence in `5_Handover\evidence\M8\evidence.md` |

**Next up, in order:** M4 4.3 manual question test sign-off → M6 (with approval) → M7. Future CRM work (live messaging automation, multi-outlet accounts/roles, POS/receipt linkage) remains deferred.

---

## First 30 minutes for a new agent

1. Read `PRD.md` §10, §11, §12, §15.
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

5. Review `5_Handover\evidence\` and continue at the first incomplete gate — M4's only remaining item is the manual 4.3 question test (3 non-technical testers); automated checks 4.1-4.2 and 4.4-4.8 pass. M5 is complete; do not start M6 until the user approves the private rehearsal.

---

## Repository map

```
Sandwich\
├─ PRD.md                  the contract: scope, metrics, milestones, KPIs
├─ README.md               this file
├─ requirements.txt
├─ .gitignore
├─ .streamlit\config.toml  Streamlit theme configuration
├─ 0_Inputs\               frozen inputs — do not edit
│  ├─ PowerBI_Sales.csv            2024 fact table (33,222 rows; git-ignored)
│  ├─ PowerBI_Calendar.csv         2024 calendar
│  ├─ golden_2024.json             baseline for parity tests
│  ├─ All_39_Measures_Reference.dax
│  ├─ PowerBI_Measures.dax         older 12-measure doc (superseded)
│  ├─ Fraiche_Cost_Tracker_2024.xlsx
│  ├─ flatten_pos_sales.py         QuickBooks flattener
│  ├─ build_powerbi.py             reference implementation
│  └─ paths_reference.py
├─ 1_Scripts\              pipeline, metrics, tests
│  ├─ schema.py            16-column contract and loader
│  ├─ raw_export.py        raw QuickBooks Sales Detail flattener (CSV and .xlsx) and receipt checks
│  ├─ item_rules.py        category/dish/size rules for raw item names
│  ├─ ingest.py            validation rules
│  ├─ upload_checks.py     upload summary and data checks
│  ├─ costs.py             cost book, coverage, gate, negative-margin helpers
│  ├─ expenses.py          daily expense allocation (day/month/quarter/year)
│  ├─ storage.py           storage contract (analytics + tenant-scoped CRM)
│  ├─ sqlite_store.py      local SQLite adapter, CRM tables + audit history
│  ├─ crm.py               CRM validation, gating, templates, CSV, QR
│  ├─ metrics.py           the 39 measures and chart helpers
│  ├─ filters.py          shared filter context/application and Net Profit blocking
│  ├─ dashboard.py        pure data builders for the six dashboard pages
│  ├─ demo_data.py         deterministic synthetic demo dataset
│  └─ tests\               test_metrics.py, test_metrics_gate.py, test_m1_ingest.py, test_raw_export.py, test_m3.py, test_m4.py, test_crm.py, fixtures\ (8 bad CSVs + synthetic raw CSV and .xlsx export)
├─ 2_Data\                 SQLite DB and uploads (git-ignored)
├─ 3_App\                  Streamlit application
│  ├─ app.py               site shell, auth/checkout, upload flow, six-tab dashboard, join route
│  ├─ crm_views.py         Customers workspace + login-free QR signup rendering
│  ├─ loader.py            reusable SVG/CSS sandwich loader
│  ├─ shared.py            sidebar filters and filter context
│  ├─ theme.py             design tokens and CSS
│  └─ ui_components.py     KPI cards, gate panel, charts, tables
├─ 4_Docs\                 export guide, CRM guide, user docs
└─ 5_Handover\             evidence, screenshots, pilot notes
```

---

## Build order (do not reorder)

| Milestone | Deliverable | Gate | Status |
|---|---|---|---|
| M0 | Schema + baseline loader | 8/8 baseline KPIs match | Evidence saved |
| M1 | Upload + validation UI | 8/8 bad files rejected with clear messages | Evidence saved |
| M2 | 39 measures + parity tests | 39/39 match the golden fixture | Evidence saved |
| M3 | Cost book + expenses + gate | Correct at 0/40/94.9/95/100% | Evidence saved |
| M4 | Six pages + filters | 3 testers answer each page's question | Automated KPIs pass; 4.3 manual pending |
| M5 | PDF + CSV export | Values match the screen | Complete; evidence saved |
| M6 | Private 2025/2026 rehearsal | No crash, no unexplained warning, 2024 still passes | Blocked |
| M7 | Owner pilot | 5–6 of the seven pilot KPIs | Not started |
| M8 | Customer CRM foundation (new layer) | QR capture, discount lifecycle, tier gating, tenant isolation, no analytics regression | Complete; evidence saved |
| M9 | CRM improvements | Refresh, passport panel, assemble loader, template-preview fix, consented batch outreach/logging | Complete; evidence saved |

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

Run the app:

```powershell
python -m streamlit run 3_App\app.py
```

Then open `http://localhost:8501`. The demo login is `Frainche` / `resturanttest`.

---

## Data handling

- The 2024 dataset is the development baseline.
- `0_Inputs\PowerBI_Sales.csv` is git-ignored and is not pushed to GitHub.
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
- `SANDWICH_PRODUCT_ROADMAP.md` — longer-term modules (CRM, marketing, groups) beyond Phase 0
- `SANDWICH_UI_UX.md` — interface specification and design rules
- `4_Docs\How_to_Export_Guide.md` — the owner-facing export instructions (draft)
- `4_Docs\CRM_Guide.md` — QR customer signup, discount codes, consent and plan tier guide
- `5_Handover\README.md` — what the pilot package will contain
