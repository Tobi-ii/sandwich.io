# M3 — Cost book, expenses and the 95% gate

Verified on 2026-12-21 against the PRD §15 M3 KPIs, the 61-row 2024 expense
ledger and the baseline sales fixture.

## Test command

```powershell
python -m pytest -q
```

Result: **49 passed** (12 M3 tests in `1_Scripts\tests\test_m3.py` plus the
37 M0–M2 tests). UI smoke checks (site shell, M1 upload flow, M3 cost/expense
flow) also passed against a temporary SQLite database.

## KPI results

| # | KPI | Result | Evidence |
|---|---|---|---|
| 3.1 | Persistence | Pass — costs, notes, expenses and edit history survive a store restart in SQLite; `cost_history` records old value, new value, source and timestamp | `test_3_1_cost_survives_restart_and_records_history`, `test_3_1_expenses_persist_edit_delete_and_preview`, `test_3_1_schema_has_prd_tables_and_restaurant_id` |
| 3.2 | Allocation parity | Pass — 61-row fixture produces **₦12,440,000.00**; all 12 monthly totals and the 366-day annual spread match to the kobo | `test_3_2_fixture_61_rows_produces_12440000_to_kobo` |
| 3.3 | Boundary behaviour | Pass — 0%, 40%, 94.9% return blank Gross and Net; 95.0% and 100% populate both | `test_3_3_boundary_fixtures_gate_gross_and_net`; `5_Handover\evidence\M3\boundary.txt` |
| 3.4 | Coverage realism | Pass — top 30 items by revenue give **55.19%** coverage (2024 reference 55.2%); top 71 give **80.33%** | `test_3_4_coverage_realism_top30_and_top71` |
| 3.5 | Gate notice | Pass — below 95% the screen shows the exact coverage percentage and the number of uncosted items | `test_3_5_gate_notice_exact_percentage_and_uncosted_count`; `costs.gate_message`; UI smoke |
| 3.6 | Negative-margin warning | Pass — cost above average selling price blocks the save and lists the item/price/cost until explicitly confirmed with “Save anyway” | `test_3_6_negative_margin_warning_requires_confirmation`; UI smoke |
| 3.7 | Discount honesty | Pass — cost edits change COGS and coverage only; Revenue is byte-for-byte unchanged | `test_3_7_cost_edit_never_changes_revenue` |

## Architecture delivered

- `1_Scripts\storage.py` — storage contract (`Storage` ABC) used by the app;
  Supabase-ready method boundary. Every business entity is keyed by
  `restaurant_id` from day one.
- `1_Scripts\sqlite_store.py` — local SQLite adapter at `2_Data\sandwich.db`
  (git-ignored). Tables: `restaurant`, `uploads`, `transactions`, `menu_items`,
  `menu_costs`, `cost_history`, `expenses`, `expense_history`, `settings`.
  Connections are opened per operation so edits survive Streamlit reruns and
  process restarts.
- `1_Scripts\costs.py` — cost-book builder (one row per `item_name`, sorted by
  revenue), search, bulk-paste parser, negative-margin detection/confirmation,
  top-N coverage helper, gate message.
- `1_Scripts\expenses.py` — shared `period_bounds` / `daily_preview` and the
  PRD §11.4 allocator.
- `3_App\app.py` — cost book screen with search, sort, data editor and bulk
  paste; expense entry with date, category, detail, amount, spread and note,
  live daily-equivalent preview; expense edit and hover-revealed delete;
  dashboard “Edit costs & expenses” entry. Calculations stay in `1_Scripts`.
- `3_App\ui_components.py` — gate panel now always shows the uncosted item
  count while below the 95% threshold.

## Cost book and UI checks

- Cost book baseline: **320 items** (one row per `item_name`), revenue-descending.
- Blank cost cells stay `NaN`/`NULL` (uncosted), never zero.
- Bulk paste accepts `item_name, unit_cost` or tab-separated rows with optional
  header; blank cost clears a cost; negative/non-numeric/unknown items are
  rejected with line numbers.
- Coverage progress and gate notice recalculate immediately after saving.
- Expenses: `date`, `category`, `detail`, `amount`, `spread`, `note`; preview
  shows daily equivalent and day span; edit/delete re-run allocation on next
  render and persist history.
- Negative-margin confirmation: clicking Apply/Bulk paste shows the warning and
  saves nothing; “Save anyway” persists the edit and records history; “Cancel”
  discards the pending edit.
- Discount honesty verified against Revenue = `SUM(line_total)` before/after
  multiple edits.

## Allocation parity detail

Fixture: `0_Inputs\Fraiche_Cost_Tracker_2024.xlsx` sheet `Expenses`, 61 rows,
total non-null amounts **₦12,440,000** (24 blank-amount placeholder rows are
ignored by the allocator exactly as §11.4 requires).

| Month | Allocated OPEX |
|---|---:|
| 2024-01 | 1,039,398.91 |
| 2024-02 | 1,028,469.95 |
| 2024-03 | 1,039,398.91 |
| 2024-04 | 1,033,934.43 |
| 2024-05 | 1,039,398.91 |
| 2024-06 | 1,033,934.43 |
| 2024-07 | 1,039,398.91 |
| 2024-08 | 1,039,398.91 |
| 2024-09 | 1,033,934.43 |
| 2024-10 | 1,039,398.91 |
| 2024-11 | 1,033,934.43 |
| 2024-12 | 1,039,398.91 |
| **Total** | **12,440,000.00** |

Annual rent of ₦2,000,000 is spread over 366 leap-year days
(₦5,464.48/day); its monthly totals match `2,000,000 × days_in_month / 366`
to the kobo. Monthly salaries use the actual days in each month (29 in
February 2024). `day`, `month`, `quarter`, `year` and blank→`day` are
unit-tested.

## Coverage realism detail (KPI 3.4)

Using baseline revenue by `item_name`, costing only the top N items gives:

| Items costed | Revenue coverage |
|---:|---:|
| 30 | 55.1906% (≥ 55%; rounds to 55.2%) |
| 71 | 80.3255% (≥ 80%) |

## Persistence detail (KPI 3.1)

- Editing a cost in one `SqliteStore` instance and reopening a new instance on
  the same file returns the saved value.
- `cost_history` stores `(item_name, old_value, new_value, changed_at, source)`;
  clearing a cost stores `NULL` as the new value, not `0`.
- Expense add/update/delete persists and records `add`/`update`/`delete`
  history snapshots.
- SQLite schema includes every FR-10 table and `restaurant_id` on all business
  tables. The database file stays under git-ignored `2_Data\`.
