# M1 — Ingestion, validation and upload UI

All six M1 KPIs pass. Verified on 2026-12-21 against the 2024 baseline. Raw QuickBooks POS Sales Detail acceptance was added and re-verified on 2026-12-23. Excel (`.xlsx`) Sales Detail upload support was added and verified on 2026-12-24.

## Test command

```powershell
python -m pytest -q
```

Result: **77 passed** (includes the M1 tests in `1_Scripts\tests\test_m1_ingest.py` and the raw CSV/Excel tests in `1_Scripts\tests\test_raw_export.py`).

## KPI results

| # | KPI | Result | Evidence |
|---|---|---|---|
| 1.1 | Happy path | Pass — valid 2024 file summarises in **1.09s** (limit 15s) | `test_1_1_happy_path_uploads_and_summarises_under_15s`; see timing below |
| 1.2 | Blocking errors | Pass — **8/8** fixtures rejected, each naming the failing rule and column | `test_1_2_bad_fixtures_rejected_with_rule_and_column`; UI smoke below |
| 1.3 | No silent loss | Pass — duplicate lines kept and counted, no rows dropped | `test_1_3_nothing_silently_dropped` (6 rows in = 6 rows out, repeated lines shown as review) |
| 1.4 | Summary accuracy | Pass — displayed rows, dates, revenue and receipts match M0 | `test_1_4_summary_matches_m0_baseline` |
| 1.5 | Encoding | Pass — UTF-8 and UTF-8-BOM accepted; Latin-1 rejected with UTF-8 guidance | `test_1_5_encoding_utf8_and_bom_accepted_latin1_rejected` |
| 1.6 | Re-upload | Pass — same-period re-upload prompts, then replaces; previous version stored as superseded | `test_1_6_same_period_reupload_is_detected`; AppTest re-upload smoke below |

## 1.1 / 1.4 — Baseline summary (1.09s)

Computed with `upload_checks.analyse_bytes` + `ingest.validate` on `0_Inputs\PowerBI_Sales.csv`:

- Rows: 33,222
- Date range: 2024-01-04 to 2024-12-23
- Revenue (SUM `line_total`): ₦99,142,030
- Receipts: 9,267
- Trading days: 353 of 355 days in range

Matches `0_Inputs\golden_2024.json` and `5_Handover\evidence\M0\baseline.txt`.

## 1.2 — 8/8 bad fixtures rejected on the upload screen

| Fixture | Screen message |
|---|---|
| `bad_date.csv` | Dates: 1 line has a date that could not be read. Use year-month-day, for example 2024-01-04. |
| `bad_empty.csv` | File: This file is empty. Export the sales report again with the sales lines included. |
| `bad_header_only.csv` | File: The file has no sales lines. Check that you exported the right report. |
| `bad_hour.csv` | Data rules: V7: 1 rows have hour outside 0-23 |
| `bad_latin1.csv` | Encoding: This file is not UTF-8. Re-export it as UTF-8 (with or without BOM); Latin-1 is not accepted. |
| `bad_missing_col.csv` | Required columns: These columns are missing: line_total. Re-export the file with them included. |
| `bad_qty.csv` | Data rules: V4: 1 rows have qty == 0 |
| `bad_receipt_key.csv` | Data rules: V5: 1 rows have empty receipt_key |

AppTest UI smoke (8 separate upload-screen renders): all 8 blocked with "before you can continue" and no exceptions.

## 1.6 — Re-upload flow (AppTest)

1. Simulated a loaded file (`v1.csv`) and a new file (`v2.csv`) covering the same period.
2. Screen showed: **"v2.csv covers the same period as the loaded file v1.csv (4 Jan to 4 Jan 2024). Replace the current file or keep it?"**
3. Clicked **Replace with the new file**.
4. Session state confirmed: active file `v2.csv`, pending prompt cleared, `upload_history[0] = {name: "v1.csv", superseded_by: <v2 hash>}`.

## Raw QuickBooks Sales Detail acceptance (2026-12-23)

A raw POS "Sales Detail" CSV is now accepted directly and converted to the 16-column schema before validation:

- Synthetic fixture `1_Scripts\tests\fixtures\raw_pos_export.csv`: 5 item lines from 3 receipts tests conversion, canonical columns, category/dish/size derivation, dayparts, receipt reconciliation, and unreadable-row blocking.
- Real 2024 raw Sales Detail parity: 42,498 CSV rows → **33,222** item lines from **9,267** receipts, revenue **₦99,142,030**, 2024-01-04 to 2024-12-23, 353 trading days. Matches `golden_2024.json`.
- Exclusions are counted and explained on screen: 6 preamble/header rows, 1 blank row, 1 report-total row and 1 zero-value receipt row (not a sale line). The report-total discrepancy (₦1,850) and 1 receipt (2/27/2024 #1379) are surfaced as review checks; revenue still uses only `SUM(line_total)`.
- `python -m pytest -q` → **74 passed** on 2026-12-23.
- Local browser upload (raw 2024 export, 2.7 MB): review screen shows revenue ₦99,142,030, 9,267 receipts, 33,222 sales lines, 353 of 355 days; Continue → costs → dashboard loads without exceptions.

## Excel (.xlsx) QuickBooks Sales Detail acceptance (2026-12-24)

QuickBooks Sales Detail workbooks are accepted directly without converting to CSV, using the same validation, counts and dashboard flow:

- Synthetic fixture `1_Scripts\tests\fixtures\raw_pos_export.xlsx`: 5 item lines from 3 receipts, with date/time/number cells, preamble, footer and extra sheets; conversion matches the CSV fixture frame exactly (dates, times, receipt keys, categories, dayparts, totals, receipt reconciliation, unreadable-row blocking).
- Sheet rule tested: `Sales Detail` is selected when present; otherwise the first sheet is read and other sheets ignored.
- Error paths tested: broken workbook bytes → `Excel file` fix check; workbook without Sales Detail layout → `Excel format` fix check; malformed item row → counted in `Unparsed rows` and blocked; workbook file path validated identically via `ingest.validate`.
- Attached 2024 workbook structurally verified locally (not committed): 42,498 rows → **33,222** item lines from **9,267** receipts, revenue **₦99,142,030**, 2024-01-04 to 2024-12-23, 353 trading days; same exclusions counted (1 zero-value receipt row, report-total row with mismatch noted), no unparsed rows.
- `python -m pytest -q` → **77 passed** on 2026-12-24.

## Changes made for M1

- `1_Scripts\raw_export.py` — detect raw QuickBooks Sales Detail layout, convert receipt/item rows to the canonical 16 columns, count skipped/unreadable rows, reconcile receipt totals; read `.xlsx` workbooks (`Sales Detail` sheet or first sheet) into the same row parser.
- `1_Scripts\item_rules.py` — category, dish and size-code rules ported from the reference material so the pipeline has no runtime dependency on `0_Inputs`.
- `1_Scripts\ingest.py` — UTF-8/BOM encoding detection, actionable Latin-1 message, `same_period()` helper, explicit date parsing format; accepts raw exports and validates already-parsed frames without a temp file.
- `1_Scripts\upload_checks.py` — encoding pre-check with UTF-8 guidance, empty-file message, `add_blocking_checks()` to surface ingest rules in the upload UI; raw-export summary and receipt reconciliation checks; `.xlsx` detection and friendly workbook errors before UTF-8 decoding.
- `3_App\app.py` — merge ingest blocking rules into upload checks; same-period re-upload prompt with Replace / Keep; superseded history retained in session; "Upload a different file" control; cache upload analysis per file hash; reusable sandwich loader around blocking operations.
- `1_Scripts\tests\test_m1_ingest.py`, `1_Scripts\tests\test_raw_export.py` — M1 and raw-export test suites.
