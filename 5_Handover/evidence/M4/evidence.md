# M4 — Six dashboard pages and shared filters

Verified on 2026-12-21 against PRD §9, §13 and §15 M4 KPIs.

## Test command

```powershell
python -m pytest -q
```

Result: **61 passed** (12 M4 tests in `1_Scripts\tests\test_m4.py`, 12 M3 tests,
and the 37 M0–M2 tests). UI smokes `smoke_site.py`, `smoke_m1_ui.py` and
`smoke_m3_ui.py` also passed against a temporary SQLite database.

## KPI results

| # | KPI | Result | Evidence |
|---|---|---|---|
| 4.1 | Completeness | Pass — 6/6 pages render on the 2024 baseline with zero exceptions | `test_4_1_six_pages_render_expected_visuals_on_2024_data`, `test_4_1_ui_renders_all_six_pages_on_2024_data`; AppTest sees tabs `Overview`, `Sales`, `Menu`, `Customers`, `Operations`, `Profitability`, 15+ charts, question text per page, and gated profit captions |
| 4.2 | Filter propagation | Pass — **30/30** page × filter cases update every dependent visual; shared filter state and active count work | `test_4_2_filter_application_and_net_profit_blocking`, `test_4_2_filter_propagation_six_pages_times_five_filters`; `1_Scripts\filters.py`; `3_App\shared.py` collapsible `Filters · N active` panel with Clear filters; browser/AppTest label verified `Filters · 0 active` → `Filters · 2 active` → `Filters · 0 active` |
| 4.3 | Question test | **Pending manual** — requires 3 non-technical testers to answer each page's question unaided, ≥ 2/3 per page | Cannot be automated. Page questions are rendered verbatim at the top of each page and asserted by `test_4_1_ui_renders_all_six_pages_on_2024_data`; tester sessions still need to be run and recorded |
| 4.4 | No scrollbars | Pass — no chart or table scrolls internally at **1280×720** and **1440×900** | `test_4_4_no_internal_chart_or_table_scrollbars` (static: no height-capped containers, no `overflow-y`/`max-height`, no `scroll_table`) plus headless Chrome 159 browser check across all 6 pages × 2 viewports: 12/12 runs had `scrolls: []`, no horizontal overflow, all chart/table cards fit; see `browser_layout.txt` |
| 4.5 | Empty states | Pass — filtering to zero rows shows an explanation, not a broken chart; Clear filters restores data | `test_4_5_empty_states_on_zero_rows_and_partial_visuals`, `test_4_5_ui_zero_row_filter_shows_explanation` (demo zero-row combo Drinks + Morning + Cash + Monday shows `No data available`, caption, 0 charts; clearing restores 17 charts) |
| 4.6 | Performance | Pass — page build ≤ 1 s and warm filter change ≤ 1 s | `test_4_6_warm_page_build_and_filter_change_under_one_second`; `performance.txt` (warm page builds 0.055–0.145 s; warm filter change full six pages 0.52–0.77 s) |
| 4.7 | Consistency | Pass — same measure shows the same value on every page under the same filters | `test_4_7_same_measure_same_value_across_pages`, `test_4_7_net_profit_gate_and_opex_month_context`; Revenue/Receipts agree across all six pages; category/daypart/matrix/P&L reconcile; OPEX only uses sales-context months; Net Profit blanks under category/payment/daypart filters |
| 4.8 | Colour discipline | Pass — one hue per chart with peak highlighted; no rainbow palettes | `test_4_8_one_colour_per_chart_with_peak_highlighted`, `test_4_8_dashboard_uses_only_peak_and_single_hue_figure_helpers`; bars use `#F5C08C` with peak `#E87500`; heatmap uses sequential orange `#FFF7EF → #F5C08C → #E87500`; no raw `go.Figure` in `3_App\app.py` |

**Gate status:** 7/8 automated KPIs pass; **4.3 is pending manual tester evidence**, so
M4 is not yet signed off.

## Page implementation

- `1_Scripts\dashboard.py` — pure builders for the six PRD §9 pages:
  `overview_data`, `sales_data`, `menu_data`, `customers_data`,
  `operations_data`, `profitability_data` (`PAGE_NAMES`, `PAGE_BUILDERS`).
- `1_Scripts\filters.py` — `FilterContext`, `filter_options`, `apply_filters`;
  date, category, payment, daypart and weekday filters; Net Profit blocking for
  category/payment/daypart.
- `3_App\shared.py` — collapsible sidebar filter panel with active-filter count
  and Clear filters; resets on upload/new account/sign-out.
- `3_App\app.py` — six existing dashboard tabs named exactly per PRD §9:
  Overview, Sales, Menu, Customers, Operations, Profitability. Rendering only;
  all aggregations come from `1_Scripts\`.
- `3_App\ui_components.py` — `peak_figure`, `heatmap_figure`, `chart_card`,
  `table_card`, `chart_empty`, `gate_panel`, `kpi_grid`, `page_question`.
- `3_App\theme.py` — dashboard card/table/expander styles; no inner chart or
  table scrollbars; KPI grid responsive.

## KPI details

### 4.1 Page contents verified on 2024 baseline

- **Overview:** Revenue ₦99,142,030, Receipts 9,267, Avg Ticket, Revenue per
  Trading Day, Cost Status; 12-month revenue-per-trading-day chart, top 6 +
  Other category chart, payment chart, top 8 dishes by Menu Income table.
- **Sales:** Revenue, Units Sold 46,617, Avg Selling Price; all categories,
  top 8 dishes, payment + Cash Share, all four dayparts, category × payment
  matrix.
- **Menu:** Menu Income ₦95,398,050, Menu Units 36,631, Avg Menu Price, Menu
  Share; top 8 by income, top 8 by units, ranked menu 181 rows (top 25 shown,
  total row with blank rank, full CSV download for all 181).
- **Customers:** Receipts 9,267, Avg Ticket, Items per Receipt, Menu Items per
  Receipt; receipts by payment, average ticket by daypart, 10-bin ticket
  distribution, note that the data describes baskets not people.
- **Operations:** Trading Days 353, Best Weekday Saturday, Peak Hour 8pm;
  weekday revenue per trading day Monday→Sunday, hourly revenue 08:00–22:00,
  weekday × hour single-hue heatmap, daypart summary table, outside-hours
  footnote.
- **Profitability:** Revenue, OPEX ₦12,440,000, After OPEX before food cost,
  Cost Coverage 0%, Gross/Net Profit blank with `—` cells and locked captions,
  Cost Status; monthly P&L table with gated cells `—`, Net Profit by month
  hidden below 95% coverage, OPEX by category chart.

### 4.2 Shared filters

- Date range, Category, Payment, Daypart, Weekday; options
  computed from the loaded dataset (baseline: 2024-01-04→2024-12-23,
  11 categories, Cash/Debit Card, 4 dayparts, Monday→Sunday).
- 30/30 propagation cases assert every dependent visual plus Revenue changes
  for each of the six pages under date range, category, payment, daypart and
  weekday filters.
- Profitability OPEX by category intentionally only follows sales-context
  months (overheads are not allocated to category/payment/daypart/weekday).
- Net Profit is blank when category, payment or daypart is active, per PRD §10
  rule 7; weekday and date filters do not block Net Profit.

### 4.3 Manual question test protocol (pending)

Ask three non-technical testers to answer each page's question unaided:
Overview "How is the restaurant performing?", Sales "Where is revenue coming
from?", Menu "Which products are performing?", Customers "Who is buying?",
Operations "When and how is the restaurant operating?", Profitability "How much
is the business actually making?". Pass condition: at least 2 of 3 testers
answer each page's question correctly. Record tester names/dates and per-page
results in this folder once run.

### 4.6 Timing detail

Timings in `performance.txt` measure the pure Python data layer (filter,
`all_measures`, and all six page builders) warm; Streamlit/browser overhead is
excluded. The browser layout check confirmed client-side tab switching works
on all six tabs at both target viewports.
