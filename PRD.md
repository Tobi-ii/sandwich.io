# Sandwich — Product Requirements Document

**Version:** 1.0
**Date:** 12 December 2026
**Status:** Approved for Phase 0 build
**Owner:** Fraiche project / Sandwich
**Build target:** Streamlit MVP, single restaurant, local-first
**Source of truth:** this document + `0_Inputs\golden_2024.json`

---

## 0. How a new agent must use this document

1. Read this PRD end to end, then `README.md`, then `0_Inputs\README.md`.
2. Start at **Milestone 0**. Do not jump to dashboards or the PDF.
3. A milestone is **not done** because code exists. It is done when every KPI in that milestone passes and the evidence is saved under `5_Handover\evidence\Mx\`.
4. Never change a metric's definition silently. If a definition must change, update this PRD, `0_Inputs\golden_2024.json`, and the parity test in the same commit.
5. The client's 2025 and 2026 files are **private test data**. Do not read, copy, summarise, or commit them unless the user explicitly asks in that session. Use the 2024 baseline and synthetic data for development.
6. When a requirement is ambiguous, prefer the Power BI behaviour described here. Sandwich must reproduce it, not improve it, in Phase 0.

---

## 1. Product summary

**Sandwich** is a self-service restaurant intelligence application. An independent restaurant owner uploads a POS/accounting export, confirms operating expenses and menu costs, and gets a six-page interactive dashboard that shows revenue, menu performance, trading patterns, payments, and — only when the cost data is trustworthy — profit.

**Tagline:** Take your business apart. Understand what makes it work.
**Descriptor:** Restaurant intelligence, one layer at a time.

**Phase 0 goal:** prove that one real restaurant owner will use it, not build a SaaS.

---

## 2. The problem

Independent restaurants generate years of transaction data and almost no understanding of it.

- The POS shows total sales. It does not show which dishes make money.
- The accountant produces statements months later. They do not explain weekly trading patterns.
- Power BI, Tableau and SQL are unavailable skills for the owner and most of their staff.
- Cheap POS dashboards report revenue, not margin, and never warn when cost data is missing.
- The owner therefore makes pricing, staffing and menu decisions on instinct, while holding data that could answer the question directly.

The result is a specific, expensive blindness: **the owner knows what they sold, not what they earned.**

---

## 3. Vision and philosophy

A sandwich is consumed as one product. Cut it open and you see the layers that made it.

Sandwich does the same to a restaurant: it takes the single number the owner watches (for example ₦10M in sales) and separates it into revenue, menu, costs, operations, customers and profitability — then shows how the layers relate.

> A business should never be judged by its surface numbers. You have to take it apart to understand it.

Three principles follow from that:

1. **Honesty over polish.** If profit cannot be trusted, Sandwich says so instead of drawing a confident chart.
2. **Deterministic first.** Every number is calculated from data, never invented by a model. AI may explain later; it does not calculate.
3. **The owner owns the cost book.** Sandwich supplies structure and arithmetic; the owner supplies the unit costs only they know.

---

## 4. Target user

**Primary (Phase 0):** owner-operator of an independent restaurant, 1–3 locations, 10–60 staff, uses QuickBooks POS or a POS that can export receipt-level sales, has no finance or BI team, and currently reviews performance monthly at best.

**Secondary:** a bookkeeper or manager who prepares the numbers for the owner.

**Not the target in Phase 0:** chains with central IT, franchises with mandated reporting, or businesses already running a dedicated BI stack.

### Personas

**Ada — owner-operator.** Works the floor. Checks sales on her phone. Wants to know whether the new menu is working and whether Saturdays justify the extra staff. Will not learn a query language. Will abandon anything that takes more than ten minutes to set up.

**Emeka — bookkeeper.** Keeps the expense ledger. Cares that totals reconcile and that the P&L is defensible. Will fill in costs if the interface shows him why it matters and what is still missing.

---

## 5. Positioning and differentiation

| Existing option | What it does | What it misses |
|---|---|---|
| POS built-in reports | Revenue, item counts | No costs, no margin, no honest completeness signal |
| Excel | Anything, manually | Breaks, no validation, no shared filters, owner-dependent |
| Power BI / Tableau | Anything, with skill | Requires modelling skill; no restaurant semantics; no cost gate |
| Accounting software | Statutory statements | Monthly lag; no menu or daypart intelligence |

Sandwich's defensible differences:

1. **Restaurant-native metrics** — trading day, menu income, menu units per receipt, best weekday by revenue per trading day.
2. **The 95% cost-coverage gate** — refuses to show profit on incomplete costs. This is the product's signature.
3. **POS-agnostic ingestion** — QuickBooks first, but the internal model is not QuickBooks-shaped.
4. **Plain-language completeness** — every page states whether its figures are actual, estimated, or unavailable.
5. **Owner-editable cost book** — the owner can fix a cost and see the effect immediately.

---

## 6. Scope

### 6.1 In scope — Phase 0

| Area | Included |
|---|---|
| Ingestion | CSV or Excel (.xlsx) upload: raw QuickBooks POS Sales Detail exports or the tidy 16-column Sandwich schema; conversion; validation; summary; explicit row-level rejects |
| Cost book | Per-`item_name` unit cost entry, sorted by revenue, searchable, persistent |
| Expenses | Dated expense entry with `spread` in day / month / quarter / year; allocation preview |
| Dashboard | Six tabs: Overview, Sales, Menu & Dishes, Trading Hours, Payments, Profit & P&L |
| Demo site shell | Public Home, sample-data Analytics preview, and Pricing pages; session-only demo login (`Frainche`) and simulated signup/checkout. No real authentication or payment processing. |
| Filters | Date range, category, payment method, daypart, weekday — shared across pages |
| Gating | Cost coverage %, Cost Status, blank Gross/Net profit below 95% |
| Insights | Deterministic observations only (no AI) |
| Export | Six-page PDF; filtered table to CSV |
| Persistence | Local SQLite database; one restaurant profile |
| Customer CRM (new product layer) | Public QR customer signup, configurable one-time discount codes, customer list/search/view, manual redemption, plan-gated birthdays/segments/message templates/CSV export/notes/tags, tenant-scoped data model. See §6.4 and §11.7. |
| Docs | This PRD, export guide, CRM guide, handover notes |

### 6.2 Explicitly out of scope - Phase 0

- React / Next.js frontend
- Multi-tenant accounts, real authentication, billing (the Phase 0 site shell is demo-only)
- Direct QuickBooks/POS API integration
- Other POS export formats beyond raw QuickBooks POS Sales Detail (CSV or .xlsx workbook) and the tidy 16-column schema
- AI chat or AI-generated commentary
- Mobile layouts (desktop-first at 1280 px and above)
- Email scheduling, alerts, benchmarking against other restaurants
- Live WhatsApp/SMS/email sending and POS customer linkage (CRM automation is a no-send Enterprise stub)
- Currency other than ₦

### 6.3 Later, only after a successful pilot

Multi-restaurant tenancy, subscriptions, additional POS adapters, automated refresh, AI explanation layer, comparative benchmarks, mobile.

### 6.4 Customer CRM - approved new product layer (current single-demo build)

The CRM layer is implemented once as a tenant-ready foundation outside the original Phase 0 analytics scope. It does not change any of the 39 analytics measures, the 95% cost gate, upload handling or dashboard behaviour.

**Current scope and tenant boundary**
- The current build is single-restaurant (`rest_001`, slug `fraiche`, demo login `Frainche` / `resturanttest`); customer records are scoped by `restaurant_id` from day one so future restaurants cannot see each other's customers.
- The public signup route is `?join=<restaurant_slug>` and needs no admin login. The customer submits name, phone, email, optional birthday and marketing consent, then sees a one-time discount code on screen. Customers never see the CRM list.
- Duplicate phone numbers (normalised for comparison) are never silently merged or overwritten. The public flow stops and requires an explicit confirmation before updating the existing profile; an update keeps the original discount code and records audit history.
- **Plan gating** is implemented once in `1_Scripts\crm.py`; `3_App` only renders allowed features:
  - **Starter / Basic:** QR signup, configurable one-time discount code issue/store, customer list (name, phone, email, birthday, consent), basic search/view, manual redemption mark.
  - **Growth / Pro:** all Starter features plus upcoming birthdays, deterministic segments/groups, copyable message templates, consented-only CSV export with explicit exclusion count, internal notes/tags, and manual/confirmed batch outreach (CSV/WhatsApp/mailto fallback; provider-backed send only when configured, with tenant-scoped message log).
  - **Enterprise / Executive:** all Growth features plus scheduled automation, delivery webhooks/receipts, multi-outlet/team roles, POS/receipt linkage (favourite meal/spend insights) and advanced rules. Those automation extras remain **stubbed** in this build; no scheduled/background sending runs.
- Default offer is one-time **30% off your next meal**, configurable per restaurant; existing issued codes retain the offer snapshot they were issued with.
- Consent is required to join and for marketing/export. Customers who withdraw consent remain in the restaurant's record (consent field shows status) but are excluded from CSV export and marketing templates; exclusions are counted, never silently dropped.

---

## 7. User journeys

### 7.1 First run — the ten-minute promise

1. Owner opens Sandwich. One screen: "Upload your sales export."
2. Drops a CSV or Excel (.xlsx) sales export. Sandwich validates: columns, dates, duplicates, quantities, totals.
3. Sandwich shows a summary: rows, date range, receipts, revenue, top category, warnings. Nothing is calculated silently.
4. Sandwich shows the **Menu cost list**, sorted by revenue, with the top 20 highlighted and a progress bar: "Costs entered cover 42% of revenue. Reach 95% to unlock profit."
5. Owner enters costs for the highlighted items, or skips. Skipping is allowed; the Profitability page stays gated.
6. Sandwich asks for expenses: rent, salaries, utilities, fuel. Each row has a spread selector.
7. Dashboard opens on Overview.

**Success:** steps 1–7 in under ten minutes without assistance, with no misleading figure shown at any point.

### 7.2 Returning run — check the month

1. Opens Sandwich; last dataset is loaded.
2. Picks a date range.
3. Reads Overview: revenue, receipts, average ticket, revenue per trading day.
4. Notices the Cost Status card. If costs are incomplete, the card states the percentage and links to the cost book.
5. Opens Menu and Profitability to answer "what made money?"

### 7.3 Updating costs

1. Opens the cost book.
2. Searches an item, edits `unit_cost`, saves.
3. Coverage and gated profit recalculate immediately.
4. The change is auditable: item, old value, new value, timestamp.

---

## 8. Functional requirements

### FR-1 Ingestion

- Accept `.csv` (UTF-8, comma-separated) and `.xlsx` workbooks up to 50 MB.
- Accept a raw QuickBooks POS **Sales Detail** export directly in CSV or Excel: detect its title rows, receipt lines, item lines and report-total row, then convert to the canonical 16-column schema. For `.xlsx`, read the `Sales Detail` sheet when present, otherwise the first sheet, and ignore other sheets. Count every preamble, blank and total row; unreadable rows block the upload with their line numbers.
- Require exactly the 16 columns in §11.1 after conversion. Extra columns are ignored with a warning; missing columns are a hard error naming each one.
- Parse `date` as a date; `time` as text; numeric fields as numbers.
- Reject the file if any row has an unparseable date or non-numeric `qty`, `unit_price`, or `line_total`.
- Never silently drop rows. If rows are excluded (for example zero-quantity lines), report the count and the reason.
- Derive `receipt_key` when absent: `date|receipt`; if that produces collisions, stop and explain.

### FR-2 Validation and reconciliation

Run and display these checks before enabling the dashboard:

| # | Check | Severity |
|---|---|---|
| V1 | All 16 columns present (after raw conversion, if any) | Blocking |
| V2 | Dates parse; range is plausible (not in the future, not before 2000) | Blocking |
| V3 | `line_total` numeric and non-negative except explicit refunds | Blocking |
| V4 | `qty` numeric and non-zero | Blocking |
| V5 | `receipt_key` populated | Blocking |
| V6 | Duplicate `(receipt_key, item_no, item_name, qty, line_total)` rows | Warning, with count |
| V7 | `hour` between 0 and 23; flag outside 8–22 as unusual | Warning |
| V8 | Receipt totals reconcile to item lines within 1% | Warning, with offending receipt count |
| V9 | Categories outside the known set | Warning, listed |
| V10 | Negative `line_total` rows | Warning, listed |
| V11 | File is empty or header-only | Blocking |
| V12 | CSV encoding is readable UTF-8 (or UTF-8 with BOM); .xlsx workbook is readable | Blocking |

**Reconciliation rule:** sum `line_total` per `receipt_key` and compare with the receipt-level total if the export provides one. Do **not** use `receipt_total` as a revenue measure — it double-counts. It exists only for reconciliation.

### FR-3 Cost book

- One row per `item_name` appearing in sales, with `dish`, `size_code`, `category`, `units`, `revenue`, `unit_cost`, `note`.
- Sorted by revenue descending by default.
- Search by item or dish.
- `unit_cost` blank means uncosted; it is not zero.
- Editing a cost updates coverage immediately.
- Bulk paste from a two-column list (`item_name`, `unit_cost`) is supported.
- Validation: cost must be ≥ 0; warn if cost > unit price (negative margin).

### FR-4 Expenses

- Fields: `date`, `category`, `detail`, `amount`, `spread`, `note`.
- `spread` ∈ {`day`, `month`, `quarter`, `year`}; blank defaults to `day`.
- Allocation follows §11.4 exactly.
- Preview shows the daily equivalent before saving.
- Editing or deleting an expense re-runs allocation.
- Expenses are attached to the reporting period by `month_start`, not by the exact payment date.

### FR-5 Filters

Shared across all six pages:

| Filter | Type | Default |
|---|---|---|
| Date range | Start and end date | Full range in the dataset |
| Category | Multi-select | All |
| Payment method | Multi-select | All |
| Daypart | Multi-select | All |
| Weekday | Multi-select | All |

Rules:
- Changing any filter updates every dependent visual on the current page.
- Filters never change the definition of a measure, only its context.
- The Profitability page may show a note when a filter makes Net Profit undefined (see §12).
- Filter state persists while moving between pages.

### FR-6 Dashboard pages

See §9 for the page-by-page specification.

### FR-7 Gating

See §12. The gate is a product requirement, not a cosmetic detail.

### FR-8 Insights

Deterministic observations computed from the current filtered data, each traceable to a number:

- Best weekday by revenue per trading day, with the value.
- Peak hour by revenue, with the value.
- Top dish by revenue and its share.
- Category concentration: share of the largest category.
- Cost completeness: percentage of revenue costed, and how many items remain.
- Expense concentration: largest expense category and its share.
- Gated-profit notice when coverage < 95%.

No LLM in Phase 0. No sentence may contain a number that is not computed from the current filter context.

### FR-9 Export

- **PDF:** six pages, one per dashboard page, with the active filter description and generation timestamp. Values must match the screen at export time.
- **CSV:** export the currently filtered row-level table (sales) and the currently filtered ranked menu table.
- Files are named `sandwich_<restaurant>_<start>_<end>_<timestamp>`.

### FR-10 Persistence

- Local SQLite file at `2_Data\sandwich.db`.
- Tables: `restaurant`, `uploads`, `transactions`, `menu_items`, `menu_costs`, `expenses`, `settings`.
- Every business row carries `restaurant_id` from day one, even though Phase 0 has one restaurant, so tenancy is a later migration rather than a rewrite.
- Uploads are versioned: re-uploading the same period replaces the period after confirmation, and the previous upload is marked superseded, not deleted.

---

## 9. Page specifications

Every page answers exactly one question. If a visual does not help answer it, it is removed.

### 9.1 Overview — "How is the restaurant performing?"

| Element | Definition |
|---|---|
| KPI: Revenue | `Revenue` |
| KPI: Receipts | `Receipts` |
| KPI: Average ticket | `Avg Ticket` |
| KPI: Revenue per trading day | `Revenue per Trading Day` |
| KPI: Cost status | `Cost Status` (text) |
| Chart: Revenue by month | `Revenue per Trading Day` by `month_start`, one colour, peak month highlighted |
| Chart: Revenue by category | `Revenue` by `category`, ranked, top 6 + Other |
| Chart: Revenue by payment | `Revenue` by `payment` |
| Table: Top dishes | top 8 by `Menu Income`, with `Menu Rank` |
| Note | "Sales before discounts" where applicable |

### 9.2 Sales — "Where is revenue coming from?"

| Element | Definition |
|---|---|
| KPI: Revenue | `Revenue` |
| KPI: Units sold | `Units Sold` |
| KPI: Average selling price | `Revenue / Units Sold` |
| Chart: Revenue by category | ranked, all categories |
| Chart: Revenue by dish | top 8 |
| Chart: Revenue by payment | `Cash Share` shown as a caption |
| Chart: Revenue by daypart | all four dayparts |
| Table: Category × payment | revenue matrix |

### 9.3 Menu — "Which products are performing?"

| Element | Definition |
|---|---|
| KPI: Menu income | `Menu Income` |
| KPI: Menu units | `Menu Units` |
| KPI: Average menu price | `Avg Menu Price` |
| KPI: Menu share of revenue | `Menu Share` |
| Chart: Top dishes by menu income | top 8, peak highlighted |
| Chart: Top dishes by units | top 8 |
| Table: Ranked menu | `Menu Rank`, dish, category, `Menu Income`, `Menu Units`, `Avg Menu Price`, `Menu Share` |

Rules:
- `Menu Income` excludes `Packaging & Fees` and `Takeaway`.
- `Menu Rank` is blank on the total row.
- The table must not paginate into a scrollbar; show the top 25 and offer CSV export for the rest.

### 9.4 Customers — "Who is buying?"

| Element | Definition |
|---|---|
| KPI: Receipts | `Receipts` |
| KPI: Average ticket | `Avg Ticket` |
| KPI: Items per receipt | `Items per Receipt` |
| KPI: Menu items per receipt | `Menu Items per Receipt` |
| Chart: Receipts by payment | count of distinct receipts by `payment` |
| Chart: Average ticket by daypart | `Avg Ticket` by `daypart` |
| Chart: Ticket distribution | histogram of receipt total, 10 bins |
| Note | No customer identity exists in the data; this page describes baskets, not people. |

### 9.5 Operations — "When and how is the restaurant operating?"

| Element | Definition |
|---|---|
| KPI: Trading days | `Trading Days` |
| KPI: Best weekday | `Best Weekday` (by `Revenue per Trading Day`) |
| KPI: Peak hour | `Peak Hour` |
| Chart: Revenue by weekday | `Revenue per Trading Day` by weekday, Monday→Sunday, columns |
| Chart: Revenue by hour | `Revenue` by `hour`, 8am→10pm |
| Heatmap: Weekday × hour | `Revenue`, sequential single-hue scale |
| Table: Daypart summary | revenue, receipts, average ticket |

Rules:
- Weekday charts use revenue **per trading day**, never raw revenue, so a closed Monday does not distort the comparison.
- Hours outside 08:00–22:00 are excluded from the hour chart and counted in a footnote.

### 9.6 Profitability — "How much is the business actually making?"

| Element | Definition |
|---|---|
| KPI: Revenue | `Revenue` |
| KPI: OPEX | `OPEX` |
| KPI: Revenue after OPEX, before food cost | `After OPEX, before food cost` |
| KPI: Cost coverage | `Cost Coverage %` |
| KPI: Gross profit | `Gross Profit` (gated) |
| KPI: Net profit | `Net Profit` (gated) |
| Card: Cost status | `Cost Status` |
| Chart: P&L by month | table with Revenue, COGS, Gross, OPEX, Net; `—` for gated cells |
| Chart: Net profit by month | only when coverage ≥ 95% |
| Chart: OPEX by category | `OPEX` by category |

Rules:
- Below 95% coverage the page shows Revenue, OPEX, and "Revenue after OPEX (before food cost)" — never Gross or Net.
- Gated cells render `—`, not `0`, not `(Blank)`.
- Net Profit blanks when the view is sliced by category, dish, payment, or daypart, because pairing part of the sales with all overheads is misleading.
- `OPEX` is only counted for months present in the sales context.

---

## 10. Metric dictionary

All 39 measures must exist and pass parity. Money in ₦, ratios as fractions displayed with one decimal.

### 10.1 Conventions

- `Revenue` always sums `line_total`, never `receipt_total`.
- "Filtered universe" means the rows surviving the shared filters, before the visual's own grouping. In DAX this is `ALLSELECTED`; in Python, pass it explicitly.
- "Single value" means the current grouping has exactly one member. In DAX `HASONEVALUE`; in Python, `group.nunique() == 1`.
- Blank and zero are different. A blank `unit_cost` is uncosted, not free.
- Percentages are stored as fractions and formatted at the edge.

### 10.2 Core sales

| # | Measure | Definition | Format |
|---|---|---|---|
| 1 | Revenue | `SUM(line_total)` | ₦ |
| 2 | Receipts | `DISTINCTCOUNT(receipt_key)` | int |
| 3 | Avg Ticket | `Revenue / Receipts` | ₦ |
| 4 | Units Sold | `SUM(qty)` | number |
| 5 | Food Revenue | `Revenue` where `category != "Packaging & Fees"` | ₦ |
| 6 | Food Receipts | `Receipts` where `category != "Packaging & Fees"` | int |
| 7 | Avg Food Ticket | `Food Revenue / Food Receipts` | ₦ |
| 8 | Cash Share | `Revenue(payment="Cash") / Revenue` | % |
| 9 | Revenue Share | `Revenue / Revenue(ALLSELECTED)` | % |
| 10 | Revenue Rank | `RANKX(ALLSELECTED(dish), Revenue, DESC)` | int |

### 10.3 Menu

| # | Measure | Definition | Format |
|---|---|---|---|
| 11 | Menu Units | `Units Sold` where `category != "Packaging & Fees"` and `dish != "Takeaway"` | number |
| 12 | Menu Receipts | `Receipts` with the same exclusions | int |
| 13 | Avg Menu Price | `Menu Income / Menu Units` | ₦ |
| 14 | Menu Share | `Menu Income / Menu Income(ALLSELECTED)` | % |
| 15 | Menu Rank | `IF(single dish, RANKX(ALLSELECTED(dish, category), Menu Income, DESC))` | int |
| 16 | Menu Dishes | distinct `dish` with the same exclusions | int |
| 17 | Top Dish | dish with maximum `Revenue` | text |
| 18 | Menu Income | `Revenue` where `category != "Packaging & Fees"` and `dish != "Takeaway"` | ₦ |
| 19 | Menu Items per Receipt | `Menu Units / Receipts` | 0.00 |
| 20 | Menu Avg Ticket | `Menu Income / Receipts` | ₦ |

### 10.4 Time and operations

| # | Measure | Definition | Format |
|---|---|---|---|
| 21 | Best Weekday | weekday with maximum `Revenue per Trading Day` | text |
| 22 | Peak Hour | hour with maximum `Revenue`, formatted `8am…10pm` | text |
| 23 | Trading Days | `DISTINCTCOUNT(date)` | int |
| 24 | Revenue per Trading Day | `Revenue / Trading Days` | ₦ |

### 10.5 Cost and profit

| # | Measure | Definition | Format |
|---|---|---|---|
| 25 | Cost Coverage % | `Revenue(rows with unit_cost) / Revenue`, `0` if denominator is 0 | % |
| 26 | COGS | `SUM(qty * unit_cost)` | ₦ |
| 27 | Gross Profit | `IF(Cost Coverage % >= 0.95, Revenue - COGS)` | ₦ |
| 28 | Gross Margin % | `Gross Profit / Revenue` | % |
| 29 | OPEX | sum of `daily_amount` for months present in the sales context | ₦ |
| 30 | OPEX % | `OPEX / Revenue` | % |
| 31 | Net Profit | blank if `Gross Profit` blank, or if filtered by category/dish/payment/daypart; else `Gross Profit - OPEX` | ₦ |
| 32 | Net Margin % | `Net Profit / Revenue` | % |
| 33 | After OPEX, before food cost | `Revenue - OPEX` | ₦ |

### 10.6 Display twins

| # | Measure | Definition |
|---|---|---|
| 34 | Cost Status | `"Cost data loaded"` if coverage ≥ 95%, else `"Cost data incomplete: X% of revenue costed"` |
| 35 | COGS Text | `"-"` if COGS blank, else formatted COGS |
| 36 | Gross Text | `"-"` if Gross Profit blank, else formatted |
| 37 | Net Text | `"-"` if Net Profit blank, else formatted |

### 10.7 Expense detail helpers

| # | Measure | Definition |
|---|---|---|
| 38 | Fuel Generator | `OPEX` where `category = "Fuel"` and `detail = "Generator"` |
| 39 | Fuel Delivery Bikes | `OPEX` where `category = "Fuel"` and `detail = "Delivery bikes"` |

### 10.8 Implementation notes for the Python port

- **ALLSELECTED:** implement each measure as `f(df, universe)` where `df` is the current group and `universe` is the filtered data before grouping. For a total row, `universe == df`.
- **RANKX:** rank over the distinct dimension values in `universe`; ties share the lower rank (DAX default is skip? verify against the model with a tie fixture).
- **ISFILTERED:** track whether a filter is active on each dimension separately from grouping. Do not infer it from `df`.
- **TREATAS / OPEX:** build a month key on sales and expenses; sum `daily_amount` only for month keys present in `df`. This is what makes a single month's OPEX correct without allocating all 12 months.
- **COGS with blank costs:** uncosted rows contribute 0 to COGS but 0 to the coverage numerator. That mismatch is exactly why the gate exists; never let COGS alone imply profitability.
- **Text twins:** return the string `"—"` for the UI; the DAX twin uses `"-"`. Match the report's visual convention, which is the em dash.

**Documented but not in the 39:** `Revenue PY`, `Revenue vs PY %`, `Revenue Prev Month`, `Revenue MoM %`. They were drafted for a single-year report and are not in the model. Add them only when multi-year data lands (M6), and define them then.

---

## 11. Data model

### 11.1 Input schema — 16 columns

| Column | Type | Example | Rules |
|---|---|---|---|
| `date` | date | 2024-03-15 | Required; parseable |
| `time` | text | 8:42:11 PM | Required; 12-hour clock from POS |
| `receipt` | integer | 10422 | Receipt number within the export |
| `receipt_key` | text | 2024-03-15\|10422 | Unique per receipt |
| `payment` | text | Cash / Debit Card | Two values in the baseline |
| `item_no` | integer | 305 | POS item code |
| `item_name` | text | Jollof Rice (Plate) | Cost-book key |
| `category` | text | Rice, Pasta & Beans | 11 values in the baseline |
| `dish` | text | Jollof Rice | Menu grouping, coarser than item |
| `size_code` | text | P / R / L | POS size code |
| `size_meaning` | text | Plate | Human meaning |
| `qty` | number | 2 | > 0 |
| `unit_price` | number | 2500 | ≥ 0 |
| `line_total` | number | 5000 | The only revenue column |
| `hour` | integer | 20 | 0–23; baseline trades 8–22 |
| `daypart` | text | Evening | Morning / Lunch / Afternoon / Evening |

Derived during processing:

| Column | Rule |
|---|---|
| `year` | `date.year` |
| `month_start` | first day of the month |
| `month_no` | `year * 100 + month` |
| `month_label` | `"Mar 2024"` |
| `weekday` | `date.day_name()` |
| `weekday_no` | Monday = 1 … Sunday = 7 |
| `hour_time` | time object from `hour` |
| `unit_cost` | lookup from the cost book on `item_name`; blank if missing |

### 11.2 Cost book

Sheet/table `Item Costs`:

| Column | Meaning |
|---|---|
| `item_name` | Key; must match sales exactly |
| `dish` | Menu grouping |
| `size_code` | POS size |
| `category` | Menu category |
| `units_2024` | Reference volume, not used in calculations |
| `revenue_2024` | Reference revenue, not used in calculations |
| `unit_cost` | Owner-entered cost of one unit; blank = uncosted |
| `note` | Free text |

Baseline: 320 rows, 0 costed.

### 11.3 Expense ledger

Sheet/table `Expenses`:

| Column | Meaning |
|---|---|
| `date` | Payment date; also the anchor for spreading |
| `category` | Salaries & Wages, Rent & Property, Utilities, Fuel, Miscellaneous, Other |
| `detail` | Free text; `Generator` and `Delivery bikes` are used by measures 38–39 |
| `amount` | Total amount paid |
| `spread` | `day` (default), `month`, `quarter`, `year` |
| `note` | Free text |

Baseline: 61 rows, ₦12,440,000. Spread values present: `month`, `year`.

### 11.4 Expense allocation algorithm (must match exactly)

For each row where `date` and `amount` are present and `amount != 0`:

1. `mode = lower(trim(spread))`, default `day` when blank.
2. `start_date`:
   - `month` → first day of the month of `date`
   - `quarter` → first day of the quarter containing `date`
   - `year` → 1 January of the year of `date`
   - otherwise → `date`
3. `end_date`:
   - `month` → last day of the month of `date`
   - `quarter` → last day of the month two months after `start_date`
   - `year` → 31 December of the year of `date`
   - otherwise → `date`
4. `days = (end_date - start_date).days + 1`
5. `daily_amount = amount / days`
6. Emit one row per day from `start_date` to `end_date`, with `month_start = first day of that day's month`.

Consequences to preserve:
- A monthly salary is divided by the actual number of days in that month, not by 30.
- An annual rent payment is divided across 366 days in a leap year.
- A `day` expense sits on its date only.
- OPEX for a month is the sum of daily amounts whose `month_start` matches that month.

### 11.5 Relationships

- `Sales[month_start]` ↔ `Expenses[month_start]` (logical; implemented via month keys, not a physical many-to-many join).
- `Sales[item_name]` → `menu_costs[item_name]` (lookup; unmatched rows remain uncosted).
- A calendar table is optional in Phase 0. Add one when multi-year comparisons arrive.

### 11.6 Invariants

1. Revenue is always `SUM(line_total)`.
2. `receipt_key` identifies a receipt; `receipt` + `date` must map one-to-one to it.
3. Coverage is revenue-weighted, never row-count-weighted.
4. A blank cost is not zero.
5. OPEX only counts months present in the current sales context.
6. Gross and Net profit are blank below 95% coverage.
7. Net profit is blank under category/dish/payment/daypart filters.
8. Totals must equal the sum of their parts within ₦1, or the discrepancy is explained.

### 11.7 CRM data model (new product layer)

Every CRM row carries `restaurant_id`, and every query/write in the SQLite adapter is scoped to the active restaurant.

| Table | Key fields | Rules |
|---|---|---|
| `restaurant` | `id`, `name`, `created_at`, `slug` | Existing table extended with public QR reference `slug`; unique index. |
| `customers` | `id`, `restaurant_id`, `name`, `phone`, `phone_normalized`, `email`, `birthday`, `consent`, `consent_at`, `notes`, `tags` (JSON), `created_at`, `updated_at` | Unique `(restaurant_id, phone_normalized)`; birthday optional `YYYY-MM-DD`; tags normalised/deduplicated; updates are explicit and audited. |
| `discount_codes` | `id`, `restaurant_id`, `customer_id`, `code`, `offer_label`, `discount_percent`, `status` (`issued` / `redeemed` / `void`), `issued_at`, `redeemed_at`, `redeemed_by` | Unique `(restaurant_id, code)`; one-time manual redemption; offer snapshot stored per code. |
| `customer_history` | `id`, `restaurant_id`, `customer_id`, `action`, `old_value`, `new_value`, `changed_at` | Append-only audit trail for create, explicit update, notes/tags, consent and discount events. |
| `settings` (existing) | `restaurant_id`, `key`, `value` | CRM keys `crm_discount_percent`, `crm_offer_label`. |

Phone normalisation is rule-based (`1_Scripts\crm.py`): Nigerian local numbers map to `+234...`; explicit international numbers keep their `+` country code. The normalised value is used for duplicate detection and display.

---

## 12. Gating logic

### 12.1 Definition

`Cost Coverage % = revenue of rows with a non-blank unit_cost ÷ total revenue`, floored at 0 when revenue is 0.

### 12.2 Decision table

| Coverage | Gross Profit | Net Profit | Profit page shows | Cost Status |
|---|---|---|---|---|
| 0% | blank | blank | Revenue, OPEX, Revenue after OPEX; gate card | "Cost data incomplete: 0% of revenue costed" |
| 1–94.9% | blank | blank | same, plus coverage progress and missing-items count | "Cost data incomplete: X% of revenue costed" |
| 95–100% | `Revenue − COGS` | `Gross − OPEX` (unfiltered only) | full P&L | "Cost data loaded" |

The threshold is **inclusive**: exactly 95.0% unlocks profit.

### 12.3 What is never suppressed

Revenue, Receipts, Trading Days, Menu Income, Units, Average Ticket, OPEX, Cost Coverage, Revenue after OPEX, and the cost-completeness notice are always shown. The gate suppresses only Gross Profit, Gross Margin, Net Profit, Net Margin, and any chart that depends on them.

### 12.4 Why it matters

An owner who has costed 40% of the menu and sees a confident gross margin will make pricing decisions on a number that is wrong in an unknown direction. The gate converts a silent error into an explicit to-do. This is the product's main claim to trustworthiness and must not be relaxed for demo convenience.

---

## 13. Non-functional requirements

| Area | Requirement |
|---|---|
| Performance | 33k rows: upload → validated dashboard in ≤ 15 s on a 4-core laptop. Filters respond in ≤ 1 s. Three years of data in ≤ 60 s. |
| Correctness | 39/39 measures pass parity. No silent coercion or dropped rows. |
| Determinism | Same input, same output. No random sampling in calculations. |
| Privacy | Data stays local. No telemetry, no external API calls with client data. The client name is replaced with "Demo Restaurant" in any screenshot used publicly. |
| Security | SQLite file permissions restricted to the user. No secrets in the repo. |
| Accessibility | Text contrast ≥ 4.5:1; never encode meaning by colour alone; every chart has a title and a value axis or labels. |
| Layout | Designed at 1280×720; usable at 1440×900; no horizontal scrollbars; charts show all bars without inner scroll. |
| Currency | ₦ with thousands separators; no decimals on headline money. |
| Reliability | Failed upload leaves the previous dataset intact. PDF export failure does not corrupt data. |
| Maintainability | Typed Python, docstrings on every measure, tests for every measure, one module per concern. |
| Portability | Runs on Windows 10/11 with Python 3.11+. No Power BI dependency. |

---

## 14. Architecture

### 14.1 Stack (Phase 0)

| Layer | Choice |
|---|---|
| UI | Streamlit |
| Data processing | pandas + openpyxl |
| Charts | Plotly |
| Storage | SQLite (`2_Data\sandwich.db`) |
| PDF | ReportLab |
| Tests | pytest |

### 14.2 Repository layout

```
Sandwich\
├── PRD.md
├── README.md
├── requirements.txt
├── 0_Inputs\            reference data and frozen source artifacts
├── 1_Scripts\           pipeline, metrics, allocation, validation
│   ├── schema.py        column contract and dtypes
│   ├── raw_export.py    QuickBooks Sales Detail flattener (CSV and .xlsx)
│   ├── item_rules.py    category, dish and size rules for raw items
│   ├── ingest.py        read, validate, derive
│   ├── metrics.py       39 measures as pure functions
│   ├── expenses.py      allocation algorithm
│   ├── costs.py         cost-book operations and coverage
│   ├── crm.py           CRM validation, gating, templates, CSV, QR rules
│   ├── sqlite_store.py  persistent analytics + tenant-scoped CRM tables
│   └── tests\           pytest suite + parity fixture
├── 2_Data\              local database and uploads (git-ignored)
├── 3_App\               Streamlit pages and components
│   ├── app.py           entry point, routing, public QR join route
│   ├── crm_views.py     Customers workspace + public signup rendering
│   ├── pages\           six pages
│   └── components\      KPI cards, filters, gate banner
├── 4_Docs\              export guide and user documentation
└── 5_Handover\          evidence, screenshots, pilot notes
```

### 14.3 Processing flow

```
CSV or .xlsx upload
  → ingest.read (encoding/delimiter or Excel sheet, dates, times, numbers)
  → raw_export.parse (QuickBooks Sales Detail → 16-column rows, if raw)
  → ingest.validate (V1–V12)
  → ingest.derive (month, weekday, hour_time)
  → costs.attach (unit_cost lookup, coverage flag)
  → persist (SQLite, versioned upload)
  → metrics.compute (per page, per filter)
  → render (Streamlit + Plotly)
  → export (PDF / CSV)
```

Python calculates once per filter change; the UI never recomputes business rules in the browser.

### 14.4 Module boundaries

- `metrics.py` knows nothing about Streamlit or SQLite. It takes DataFrames and returns numbers.
- `expenses.py` knows nothing about charts. It returns a daily ledger.
- `crm.py` owns all CRM validation, phone normalisation, plan gating, birthday/segment rules, message templates, CSV export and QR encoding. It imports no Streamlit or SQLite.
- `sqlite_store.py` is the only CRM persistence boundary; every CRM query/write filters by `restaurant_id`.
- `3_App` orchestrates; it contains no business formulas. `crm_views.py` renders only.

This boundary is what makes parity testing possible.

---

## 15. Milestones and qualification KPIs

**Rule:** a milestone passes only when every KPI has evidence in `5_Handover\evidence\Mx\`. If a KPI fails, fix it before starting the next milestone. Do not carry a failing KPI forward "to revisit later".

### M0 — Data contract and baseline (target: day 1)

**Goal:** freeze the input contract and prove the baseline is reproducible.

Deliverables:
- `1_Scripts\schema.py` with the 16-column contract and dtypes.
- A loader that reads `0_Inputs\PowerBI_Sales.csv`.
- `5_Handover\evidence\M0\baseline.txt` with the computed figures.

KPIs:
| # | KPI | Pass condition |
|---|---|---|
| 0.1 | Schema match | Exactly 16 columns, names and order as §11.1 |
| 0.2 | Row count | 33,222 |
| 0.3 | Date range | 2024-01-04 to 2024-12-23 |
| 0.4 | Revenue | ₦99,142,030 ± ₦1 |
| 0.5 | Receipts | 9,267 exactly |
| 0.6 | Trading days | 353 exactly |
| 0.7 | Menu income | ₦95,398,050 ± ₦1 |
| 0.8 | Golden fixture | `golden_2024.json` regenerated and identical to the committed file |

**Gate:** all eight pass. Otherwise fix the loader, not the fixture.

### M1 — Ingestion, validation and upload UI (target: days 2–4)

**Goal:** a non-technical user can upload a file and see exactly what Sandwich understood.

Deliverables:
- `ingest.py` with V1–V12.
- Streamlit upload screen with summary and warnings.
- Eight seeded bad files under `1_Scripts\tests\fixtures\`.

KPIs:
| # | KPI | Pass condition |
|---|---|---|
| 1.1 | Happy path | Valid 2024 file uploads and summarises in ≤ 15 s |
| 1.2 | Blocking errors | 8/8 bad fixtures rejected, each naming the failing rule and column |
| 1.3 | No silent loss | Any excluded row is counted and explained on screen |
| 1.4 | Summary accuracy | Displayed rows, dates, revenue, receipts match M0 exactly |
| 1.5 | Encoding | UTF-8 and UTF-8-BOM both accepted; Latin-1 rejected with guidance |
| 1.6 | Re-upload | Same period re-upload prompts, then replaces; previous version retained as superseded |

**Gate:** 8/8 invalid cases produce an actionable message; happy path is clean. Do not build pages on an unvalidated loader.

### M2 — Metric parity (target: days 5–7)

**Goal:** every number Sandwich shows equals the Power BI number on the same input.

Deliverables:
- `metrics.py` with all 39 measures.
- `1_Scripts\tests\test_metrics.py`.
- `5_Handover\evidence\M2\parity.md` with a measure-by-measure table.

KPIs:
| # | KPI | Pass condition |
|---|---|---|
| 2.1 | Coverage of measures | 39/39 implemented and unit-tested |
| 2.2 | Headline parity | Revenue, Receipts, Avg Ticket, Units, Trading Days, Menu Income, Menu Units, Menu Share match `golden_2024.json` (money ± ₦0.01; ratios ± 1e-6; counts exact) |
| 2.3 | Breakdown parity | Revenue by month, category, payment, daypart, hour, and weekday match the fixture within the same tolerances |
| 2.4 | Gate parity | With zero costs: coverage 0%, Gross and Net return None |
| 2.5 | OPEX parity | ₦12,440,000 exactly; per-month allocation matches the DAX algorithm |
| 2.6 | Rank behaviour | Total row has blank Menu Rank; single dish returns its rank |
| 2.7 | No unexplained delta | Every mismatch is either fixed or documented with a reason |

**Gate:** 2.1–2.6 pass. If any measure disagrees, stop. A dashboard built on unverified measures is worse than no dashboard.

### M3 — Cost book, expenses and the gate (target: days 8–11)

**Goal:** the owner can supply the missing knowledge, and the gate behaves correctly at every boundary.

Deliverables:
- Cost entry screen with search, sort by revenue, bulk paste.
- Expense entry with spread selector and daily preview.
- Coverage and gating wired into a test page.
- Boundary fixtures: 0%, 40%, 94.9%, 95.0%, 100%.

KPIs:
| # | KPI | Pass condition |
|---|---|---|
| 3.1 | Persistence | Cost survives restart; edit history recorded |
| 3.2 | Allocation parity | 61-row fixture produces OPEX ₦12,440,000; month and year spreads match to the kobo |
| 3.3 | Boundary behaviour | 0/40/94.9% → Gross and Net blank; 95.0/100% → populated |
| 3.4 | Coverage realism | Top 30 items by revenue produce ≥ 55% coverage (2024 measurement: 55.2%); 71 items produce ≥ 80% |
| 3.5 | Gate notice | Below 95%, the screen states the exact percentage and the count of uncosted items |
| 3.6 | Negative-margin warning | Cost above unit price triggers a warning, not a silent save |
| 3.7 | Discount honesty | A cost edit never changes Revenue; only COGS and coverage |

**Gate:** 3.1–3.7 pass. The gate is the product's trust claim; a boundary bug here invalidates the demo.

### M4 — Six pages and shared filters (target: days 12–16)

**Goal:** each page answers its question, with consistent filters and no visual debt.

Deliverables:
- Six pages per §9.
- Shared filter bar.
- Empty states for every chart.

KPIs:
| # | KPI | Pass condition |
|---|---|---|
| 4.1 | Completeness | 6/6 pages render on 2024 data with zero exceptions |
| 4.2 | Filter propagation | 6 pages × 5 filters: every dependent visual updates; 30/30 cases pass |
| 4.3 | Question test | 3 non-technical testers answer each page's question unaided; ≥ 2/3 per page |
| 4.4 | No scrollbars | No chart or table scrolls internally at 1280×720 and 1440×900 |
| 4.5 | Empty states | Filtering to zero rows shows an explanation, not a broken chart |
| 4.6 | Performance | Page switch ≤ 1 s; filter change ≤ 1 s warm |
| 4.7 | Consistency | Same measure shows the same value on every page under the same filters |
| 4.8 | Colour discipline | One colour per chart, with the peak highlighted; no rainbow palettes |

**Gate:** 4.1–4.8 pass. A page that cannot be understood unaided is redesigned, not shipped.

### M5 — Reporting and export (target: days 17–18)

**Goal:** the owner can take the numbers out of the app.

Deliverables:
- Six-page PDF.
- CSV exports for sales rows and ranked menu.

KPIs:
| # | KPI | Pass condition |
|---|---|---|
| 5.1 | PDF completeness | All six pages present, in order, with filters and timestamp |
| 5.2 | Value fidelity | Six headline numbers extracted from the PDF equal the screen |
| 5.3 | Speed | PDF in ≤ 15 s; file ≤ 10 MB |
| 5.4 | CSV fidelity | Row count and revenue of the export equal the filtered table |
| 5.5 | Failure safety | A failed export leaves data intact and shows an error |

**Gate:** 5.1–5.5 pass.

### M6 — Real-data rehearsal, private (target: days 19–21)

**Goal:** prove the pipeline on 2025 and 2026 data the owner supplied, before the owner sees it.

Deliverables:
- Run logs for 2024, 2025, 2026.
- `5_Handover\evidence\M6\diff.md` describing schema or behaviour differences.

KPIs:
| # | KPI | Pass condition |
|---|---|---|
| 6.1 | End-to-end | All three years ingest and render without a crash |
| 6.2 | Validation honesty | Every warning is read and either fixed or explained; none ignored |
| 6.3 | Performance | A full year processes in ≤ 60 s |
| 6.4 | Multi-year correctness | Year filter and month keys do not mix years |
| 6.5 | Privacy | No client file or database is committed; screenshots anonymised |
| 6.6 | Regression | 2024 parity still passes after the multi-year changes |

**Gate:** 6.1–6.6 pass, with the user's explicit approval before any owner-facing demo.

### M7 — Owner pilot and decision (target: weeks 4–6)

**Goal:** replace opinion with evidence about whether this is a product.

Pilot protocol:
- Run alongside the owner's current process for two weeks. Sandwich is extra, not a replacement.
- 15-minute onboarding call, with the export guide.

KPIs:
| # | KPI | Pass condition |
|---|---|---|
| 7.1 | Unaided start | Owner opens the app and reaches the dashboard without help in ≤ 10 min |
| 7.2 | Decision test | Owner correctly answers "which items made money last quarter?" in ≤ 5 min |
| 7.3 | Return use | Owner opens it in 2 consecutive weeks |
| 7.4 | Cost adoption | Owner enters ≥ 30 item costs |
| 7.5 | Demand signal | Owner requests at least one feature or change |
| 7.6 | Trust | Owner does not dispute a figure they checked against the POS |

Decision rule:
- **5–6 of 7.1–7.6:** invest in the commercial track.
- **3–4:** keep as a portfolio piece; run one more guided pilot.
- **≤ 2:** stop. The problem is real but this solution is not the one they will use.

### M8 - Customer CRM foundation (approved new product layer)

**Goal:** give the restaurant a working customer capture and retention layer without weakening the analytics contract. This runs alongside the existing M0-M7 track and does not mark M4's manual 4.3 or M6/M7 as complete.

KPIs:
| # | KPI | Pass condition |
|---|---|---|
| 8.1 | Public QR capture | `?join=<slug>` opens without admin login; valid name/phone/email/optional birthday/consent creates one customer and issues one discount code; customer sees the code immediately |
| 8.2 | Duplicate and consent handling | Duplicate normalised phone is rejected without changing data; explicit update keeps original code and records history; consent is required to join, and withdrawn-consent customers are excluded from CSV/export with a counted exclusion |
| 8.3 | Discount lifecycle | Configurable one-time offer (default 30% off); issued code stores its snapshot; manual redeem marks once and rejects a second redeem |
| 8.4 | Plan gating | Starter gets QR/capture/list/search/view/redeem; Growth/Pro adds birthdays, segments, copyable templates, consented CSV export and notes/tags; Enterprise/Executive entitles automation hooks but shows only a no-send stub |
| 8.5 | Tenant isolation | Customers, discount codes and history are scoped by `restaurant_id`; one restaurant cannot list, update or redeem another restaurant's records/codes |
| 8.6 | Analytics regression | All existing M0-M5 tests remain green; 39 measures, 95% gate, CSV/Excel upload and dashboard behaviour unchanged |
| 8.7 | CRM evidence | Tests and saved evidence in `5_Handover\evidence\M8\evidence.md`; no client data, database or real-figure screenshots committed |

**Gate:** 8.1-8.7 pass. Enterprise automation, multi-outlet accounts/roles and POS/receipt linkage remain future work.

---

## 16. Acceptance test plan

### 16.1 Golden baseline (2024, zero costs)

| Metric | Value |
|---|---|
| Rows | 33,222 |
| Date range | 2024-01-04 → 2024-12-23 |
| Revenue | ₦99,142,030 |
| Receipts | 9,267 |
| Trading days | 353 |
| Units | 46,617 |
| Average ticket | ₦10,698.40 |
| Items per receipt | 5.0304 |
| Revenue per trading day | ₦280,855.61 |
| Menu income | ₦95,398,050 |
| Menu units | 36,631 |
| Menu dishes | 181 |
| Menu share | 96.2236% |
| Average menu price | ₦2,604.30 |
| Menu items per receipt | 3.9528 |
| Menu average ticket | ₦10,294.38 |
| Cash share | 0.9707% |
| OPEX | ₦12,440,000 |
| OPEX % | 12.5477% |
| Revenue after OPEX, before food cost | ₦86,702,030 |
| Cost coverage | 0.0% |
| Gross profit | blank |
| Net profit | blank |
| Top dish | Fisherman Soup, ₦8,964,300 |
| Best weekday | Saturday, ₦307,857.20 per trading day |
| Peak hour | 20:00, ₦12,977,750 |

The machine-readable version is `0_Inputs\golden_2024.json`.

### 16.2 Parity procedure

1. Load the 2024 CSV through the Sandwich pipeline.
2. Compute each measure at total level and for each breakdown in the fixture.
3. Compare with the tolerances in M2.
4. Write the result table to `5_Handover\evidence\M2\parity.md`.
5. Any delta: fix, or record why the DAX and Python differ and which one is correct.

### 16.3 Gating scenarios

| Scenario | Coverage | Expected |
|---|---|---|
| No costs | 0% | Gate card; Gross and Net blank |
| Partial | 40% | Gate card with 40%; Gross and Net blank |
| Just below | 94.9% | Gate still closed |
| Exactly at | 95.0% | Gate opens |
| Full | 100% | Full P&L |
| Filtered | any | Net blank when sliced by category/dish/payment/daypart |

### 16.4 UI checks

- 1280×720 and 1440×900 screenshots for all six pages.
- Keyboard navigation through filters and cost entry.
- Colour-blind check on the heatmap.
- Print/PDF check.

---

## 17. Risks and mitigations

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | 2025/2026 export format differs from 2024 | Medium | High | M6 rehearsal before the owner sees anything; adapt ingest, not the schema |
| R2 | Owner skips cost entry | High | High | Top-30 prompt; show coverage progress; never fake profit |
| R3 | Owner does not return after week 1 | Medium | High | Two-week parallel run; short onboarding; weekly check-in |
| R4 | Client data exposed in portfolio | Low | Severe | Anonymised demo dataset; no client files in repo or screenshots |
| R5 | Measure semantics drift from Power BI | Medium | High | Golden fixture + 39-measure parity gate |
| R6 | Scope creeps into a SaaS | High | Medium | Hard milestone dates; React and tenancy explicitly out of scope |
| R7 | Expense allocation misread as cash flow | Medium | Medium | Label OPEX as allocated, show daily equivalent, explain spread |
| R8 | Streamlit limits custom design | Medium | Low | Accept for Phase 0; only rebuild after pilot |
| R9 | Name collision / trademark | Medium | Low | Subtitle "Restaurant Intelligence"; revisit before commercial launch |
| R10 | Single-file uploads hide data loss | Low | Medium | Validation summary and reject counts are mandatory |

---

## 18. Open questions and decisions needed

| # | Question | Owner | Needed by |
|---|---|---|---|
| Q1 | Does the 2025 export keep the same columns and receipt structure? | User (private test) | M6 |
| Q2 | May 2025/2026 figures appear in any public portfolio material, or only anonymised? | Client | Before any public use |
| Q3 | Will the owner fill costs for at least 30 items? | Client conversation | Before M7 |
| Q4 | Where will the pilot run: owner's laptop, your laptop, or a hosted instance? | User | M7 |
| Q5 | Are 2025/2026 expenses available in the same category structure? | User | M6 |
| Q6 | Is "Sandwich" the final name for public use? | User | Before landing page |
| Q7 | Should the pilot include a second restaurant for comparison? | User | After M7 |

---

## 19. Glossary

| Term | Meaning |
|---|---|
| Trading day | A date on which at least one sale occurred |
| Revenue per trading day | Revenue divided by trading days, used to compare months fairly |
| Menu income | Revenue excluding packaging/fees and takeaway |
| Menu item | A row in the cost book, keyed by `item_name` |
| Dish | A coarser menu grouping used for ranking |
| Cost coverage | Share of revenue whose items have a unit cost |
| Gate | The rule that hides profit below 95% coverage |
| OPEX | Operating expenses allocated to the reporting period |
| COGS | Cost of goods sold, quantity × unit cost |
| Gross profit | Revenue − COGS, only when coverage ≥ 95% |
| Net profit | Gross profit − OPEX, only for whole-business views |
| Spread | How a single expense is allocated across days |
| Golden fixture | The frozen 2024 baseline used for parity tests |

---

## Appendix A — Input inventory

| File | Purpose |
|---|---|
| `0_Inputs\PowerBI_Sales.csv` | 2024 baseline fact table, 33,222 rows, 16 columns |
| `0_Inputs\PowerBI_Calendar.csv` | 2024 calendar, available if a date table is needed |
| `0_Inputs\golden_2024.json` | Machine-readable baseline for parity tests |
| `0_Inputs\flatten_pos_sales.py` | Existing QuickBooks "Sales Detail" flattener; starting point for real exports |
| `0_Inputs\All_39_Measures_Reference.dax` | Authoritative DAX for all 39 measures |
| `0_Inputs\PowerBI_Measures.dax` | Older 12-measure doc; superseded by the 39 reference |
| `0_Inputs\Fraiche_Cost_Tracker_2024.xlsx` | Cost book, expense ledger and glossary template |
| `0_Inputs\build_powerbi.py` | Reference implementation of the Power BI report and M queries |
| `0_Inputs\paths_reference.py` | Original path conventions |

## Appendix B — Why the 95% number

The threshold is a product decision, not a statistical one. At 95%, an owner can trust a margin to within roughly a twentieth of revenue; below it, a single uncosted high-volume dish can swing the answer by more than the margin itself. The number is deliberately strict and deliberately visible. If a future version changes it, the change must be argued in this document, not in code.

## Appendix C — Definition of done for any task

A task is done when:

1. The code runs on a clean checkout with `pip install -r requirements.txt`.
2. Tests pass.
3. The behaviour is demonstrated in `5_Handover\evidence\`.
4. This PRD is updated if a definition or scope changed.
5. No client data was added to the repository.
