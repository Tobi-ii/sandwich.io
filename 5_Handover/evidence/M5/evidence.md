# M5 — Reporting and export

Verified on 2026-12-22 against PRD §9 FR-9 and §15 M5 KPIs.

## Test command

```powershell
python -m pytest -q
```

Result: **69 passed** (61 prior M0–M4 tests + 8 new M5 tests in
`1_Scripts\tests\test_m5.py`).

## KPI results

| # | KPI | Result | Evidence |
|---|---|---|---|
| 5.1 | PDF completeness | Pass — 6 pages in order: Overview, Sales, Menu, Customers, Operations, Profitability; every page carries the restaurant, active filter description, generation timestamp, page question and page number | `test_5_1_pdf_has_six_pages_in_order_with_filters_and_timestamp`, `test_5_1_no_filter_description_and_unlocked_profitability_report`; `export.txt` |
| 5.2 | Value fidelity | Pass — every on-screen KPI card value appears on its PDF page; six headline numbers extracted from the PDF equal the screen: Revenue ₦99,142,030, Units Sold 46,617, Menu Income ₦95,398,050, Receipts 9,267, Trading Days 353, OPEX ₦12,440,000 | `test_5_2_pdf_headline_numbers_equal_screen`, `test_5_2_ui_screen_and_pdf_values_match` (AppTest screen markdown vs PDF); `export.txt` |
| 5.3 | Speed | Pass — full baseline build 0.91 s (measures + six page snapshots + PDF), app path 0.18 s (snapshots reused); file 43 KB, limit ≤15 s and ≤10 MB | `test_5_3_pdf_speed_and_size`; `performance.txt` |
| 5.4 | CSV fidelity | Pass — filtered sales CSV row count and `line_total` sum equal the filtered table; ranked menu CSV row count, Menu Income and Menu Units equal the filtered ranked menu/screen; file names follow `sandwich_<restaurant>_<start>_<end>_<timestamp>` | `test_5_4_csv_fidelity_and_export_names`; `export.txt` |
| 5.5 | Failure safety | Pass — simulated PDF failure shows a visible error (`Could not build the PDF export ... Your data is unchanged; try again.`), leaves uploaded sales/expenses unchanged, keeps independent CSV exports available, and restores after recovery; direct builder failure does not mutate input data | `test_5_5_failed_export_keeps_data_and_shows_error`, `test_5_5_export_controls_absent_for_logged_out_and_empty_state` |

**Gate status:** 5.1–5.5 pass. Evidence saved in `5_Handover\evidence\M5\`
(`evidence.md`, `export.txt`, `performance.txt`, `browser_export.txt`).

## Implementation

- `1_Scripts\reporting.py` — pure reporting/export layer:
  - `page_kpi_cards` is shared by the Streamlit renderer and the PDF, so
    exported KPI values are the same formatted strings as the screen.
  - `format_pnl_table` is shared by the on-screen P&L table and the PDF.
  - `describe_filters` renders active date range, category, payment, daypart
    and weekday filters (or `None (all data)`).
  - `build_report_pdf` creates the six-page ReportLab report in memory with
    one page per dashboard page, page-specific summary tables (top dishes,
    revenue by category/payment/daypart, ranked menu top 10, receipts and
    average ticket, daypart summary, monthly P&L) and the active filters plus
    timestamp on every page. No chart scrollbars or incumbrances are involved.
  - `build_sales_csv` exports the current filtered sales rows;
    `build_ranked_menu_csv` exports the full filtered ranked menu.
  - `export_basename` / `export_filename` produce deterministic
    `sandwich_<restaurant>_<start>_<end>_<timestamp>` names with
    `_sales.csv` / `_ranked_menu.csv` suffixes for the two CSVs.
  - Bundled DejaVu Sans Condensed fonts (`3_App\assets\fonts\`, plus the
    DejaVu licence) so the ₦ glyph renders and extracts correctly on Windows
    and Streamlit Cloud Linux.
- `3_App\app.py` — builds all six page datasets once per rerun, renders KPI
  cards via `reporting.page_kpi_cards`, and adds the Overview **Export this
  view** panel with three download buttons:
  - `Download six-page PDF`
  - `Download sales CSV`
  - `Download ranked menu CSV`
  Each export is built in its own `try/except`; a failure shows an error and
  leaves the dashboard/data intact. The Menu tab's existing ranked-menu CSV
  download now uses the same naming and filtered data.
- `3_App\theme.py` — export panel card styling; controls sit in one row on
  desktop and stack full-width on mobile. Browser check in
  `browser_export.txt`: 1440x900 one row, 390x844 stacked, no clipping or
  horizontal overflow.
- `requirements.txt` — added `pypdf` for PDF verification tests.

## Notes

- The export panel is inside the Overview tab. CSV exports reflect the current
  filtered rows at that moment; the PDF reuses the exact page data rendered on
  screen for that rerun.
- Existing M4 item 4.3 (3 non-technical tester sign-off) remains manual and
  pending; M5 was implemented at the user's explicit direction.
- No client 2025/2026 data was read or committed; evidence uses the public
  2024 fixture and synthetic demo data only.
