# Scripts — pipeline, metrics and tests

Product logic lives here. Nothing in this folder imports Streamlit or renders anything.

## Modules

| Module | Responsibility | Status |
|---|---|---|
| `schema.py` | The 16-column contract, dtypes, required/optional columns, derived columns | M0 done |
| `raw_export.py` | Detect and flatten raw QuickBooks POS Sales Detail exports; count every skipped/unreadable row and reconcile receipt totals | Done |
| `item_rules.py` | Derive `category`, `dish`, `size_code` and `size_meaning` from raw item names | Done |
| `ingest.py` | Read CSV, run V1–V12, derive month/weekday/hour columns | M0–M1 done |
| `upload_checks.py` | Upload screen summary and review/fix checks | M1 done |
| `costs.py` | Cost-book operations, `unit_cost` lookup, coverage, bulk paste, negative-margin confirmation | M3 done |
| `expenses.py` | Spread allocation (day/month/quarter/year), daily preview, memoised daily ledger | M3 done |
| `storage.py` | Storage contract (Supabase-ready interface) | M3 done |
| `sqlite_store.py` | Local SQLite adapter and edit history | M3 done |
| `metrics.py` | All 39 measures plus chart/aggregation helpers | M2 done; M4 helpers added |
| `filters.py` | Shared `FilterContext`, filter options/application, Net Profit blocking | M4 done |
| `dashboard.py` | Pure data builders for the six dashboard pages (PRD §9) | M4 done |
| `demo_data.py` | Deterministic synthetic demo dataset (no client data) | Done |
| `insights.py` | Deterministic observations from filtered data (FR-8) | Not implemented |
| `reporting.py` | Six-page PDF report, filtered sales/ranked-menu CSV exports, filter description and file names | M5 done |
| `tests/` | pytest suite and fixtures | M0 onward |

## Rules

1. `metrics.py` takes `(group_df, universe_df, flags)` and returns a value or `None`. It does not know about the UI.
2. `None` means "not applicable / gated"; `0.0` means a real zero.
3. Every measure has a unit test and a parity assertion against `0_Inputs\golden_2024.json`.
4. Validation never drops rows silently. It returns kept rows plus a rejection report.
5. Expense allocation is one function with one behaviour: emit a daily ledger. No duplicated logic in the UI.
6. Page builders in `dashboard.py` are pure aggregations; `3_App` only renders.

## Tests

```powershell
cd C:\Users\USER\Downloads\Sandwich
pytest 1_Scripts\tests -q
```

Expected: **74 passed** (M0–M2, M1 ingestion and raw POS exports, M3 costs/expenses/gate, M4 pages/filters, M5 reporting/export).

Fixtures for bad uploads belong in `1_Scripts\tests\fixtures\` and must cover the eight blocking cases in the PRD (M1). `raw_pos_export.csv` is a synthetic raw Sales Detail fixture; never add client 2025/2026 data.

## Baseline check

```powershell
python -c "import pandas as pd; s=pd.read_csv('0_Inputs/PowerBI_Sales.csv'); print(len(s), s.line_total.sum())"
```

Expected: `33222 99142030.0`
