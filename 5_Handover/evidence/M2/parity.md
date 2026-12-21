# M2 — Metric parity (39 measures)

Verified on 2026-12-21 against `0_Inputs\PowerBI_Sales.csv`, `0_Inputs\golden_2024.json`
and `0_Inputs\All_39_Measures_Reference.dax`.

## Test command

```powershell
python -m pytest -q
```

Result: **37 passed** (6 gate/demo tests + 13 M1 ingestion tests + 18 M2 parity tests in
`1_Scripts\tests\test_metrics.py`). All 39 measures have unit tests and baseline assertions.

## KPI results

| # | KPI | Result | Evidence |
|---|---|---|---|
| 2.1 | Coverage of measures | Pass — **39/39** implemented, named against the DAX reference and unit-tested | `test_2_1_exactly_39_measures_match_dax_reference` plus per-measure tests |
| 2.2 | Headline parity | Pass — revenue, receipts, avg ticket, units, trading days, menu income, menu units, menu share all match golden | `test_2_2_headline_parity_with_golden`; table below |
| 2.3 | Breakdown parity | Pass — month, category, payment, daypart, hour, weekday and top-10 dishes match golden | `test_2_3_breakdown_parity_with_golden`; tables below |
| 2.4 | Gate parity | Pass — zero costs: coverage 0%, Gross and Net return `None` | `test_2_4_zero_cost_gate_parity`; `test_2_1_cost_coverage_cogs_profit_and_texts` |
| 2.5 | OPEX parity | Pass — ₦12,440,000 exactly; 12 monthly allocations match the DAX `expenses_partition` algorithm | `test_2_5_opex_total_and_monthly_allocation`; `test_expense_allocation_modes_and_filters` |
| 2.6 | Rank behaviour | Pass — total row has blank Menu Rank/Revenue Rank; single dish returns its global rank | `test_2_6_rank_behaviour`; `test_2_1_revenue_rank_handles_ties_and_missing`; `test_2_1_menu_measures_and_ranks` |
| 2.7 | No unexplained delta | Pass — every mismatch found during the audit was fixed or documented below | Deltas section |

## Measure-by-measure parity (39/39)

Money tolerance ±₦0.01; ratios ±1e-6; counts exact.

| # | Measure | Computed baseline | Golden / expected | Match |
|---|---|---|---|---|
| 1 | Revenue | 99,142,030.00 | 99,142,030.00 | yes |
| 2 | Receipts | 9,267 | 9,267 | yes |
| 3 | Avg Ticket | 10,698.395381461098 | 10,698.395381461098 | yes |
| 4 | Units Sold | 46,617.0 | 46,617.0 | yes |
| 5 | Food Revenue | 95,398,050.00 | 95,398,050.00 | yes |
| 6 | Food Receipts | 9,236 | 9,236 (distinct receipts excluding Packaging) | yes |
| 7 | Avg Food Ticket | 10,328.935686444349 | 10,328.935686444349 (Food Revenue / Food Receipts) | yes |
| 8 | Cash Share | 0.009706781271273142 | 0.009706781271273142 | yes |
| 9 | Revenue Share | 1.0 | 1.0 at total; filtered subset tested separately | yes |
| 10 | Revenue Rank | `None` on total row | Fisherman Soup rank 1, Afang Soup rank 2 | yes |
| 11 | Menu Units | 36,631.0 | 36,631.0 | yes |
| 12 | Menu Receipts | 9,236 | 9,236 (distinct menu receipts) | yes |
| 13 | Avg Menu Price | 2,604.2982719554475 | 2,604.2982719554475 | yes |
| 14 | Menu Share | 0.9622361979071843 | 0.9622361979071843 | yes |
| 15 | Menu Rank | `None` on total row | single dish returns its global rank | yes |
| 16 | Menu Dishes | 181 | 181 | yes |
| 17 | Top Dish | Fisherman Soup | Fisherman Soup (₦8,964,300) | yes |
| 18 | Best Weekday | Saturday | Saturday (₦307,857.20/trading day) | yes |
| 19 | Peak Hour | 8pm | 20:00 / ₦12,977,750 | yes (same hour; formatted per DAX) |
| 20 | Trading Days | 353 | 353 | yes |
| 21 | Revenue per Trading Day | 280,855.6090651558 | 280,855.6090651558 | yes |
| 22 | Menu Income | 95,398,050.00 | 95,398,050.00 | yes |
| 23 | Menu Items per Receipt | 3.952843422898457 | 3.952843422898457 | yes |
| 24 | Menu Avg Ticket | 10,294.383295564909 | 10,294.383295564909 | yes |
| 25 | Cost Coverage % | 0.0 | 0.0 | yes |
| 26 | COGS | 0.0 | 0.0 | yes |
| 27 | Gross Profit | `None` | blank (gated at 0% coverage) | yes |
| 28 | Gross Margin % | `None` | blank (gated) | yes |
| 29 | OPEX | 12,440,000.00 | 12,440,000.00 | yes |
| 30 | OPEX % | 0.12547655116603926 | 0.12547655116603926 | yes |
| 31 | Net Profit | `None` | blank (gated) | yes |
| 32 | Net Margin % | `None` | blank (gated) | yes |
| 33 | After OPEX, before food cost | 86,702,030.00 | 86,702,030.00 | yes |
| 34 | Cost Status | `Cost data incomplete: 0% of revenue costed` | exact coverage notice | yes |
| 35 | COGS Text | `-` | `-` when no revenue is costed | yes |
| 36 | Gross Text | `-` | `-` when gross profit is blank | yes |
| 37 | Net Text | `-` | `-` when net profit is blank | yes |
| 38 | Fuel Generator | 2,040,000.00 | 12 × ₦170,000 generator rows | yes |
| 39 | Fuel Delivery Bikes | 0.0 | blank-amount placeholder rows excluded; synthetic positive case tested | yes |

Reference: `0_Inputs\All_39_Measures_Reference.dax` (39 measure declarations) and
`0_Inputs\golden_2024.json`. Measures not stored in the fixture are asserted against their DAX
definition in `1_Scripts\tests\test_metrics.py`.

## Headline baseline check

- Rows: **33,222**; dates **2024-01-04 → 2024-12-23**
- Revenue: **₦99,142,030** (`SUM(line_total)`)
- Receipts: **9,267**; Trading days: **353**
- Units: **46,617**; Avg ticket: **₦10,698.40**; Items per receipt: **5.0304**
- Avg selling price: **₦2,126.74**; Revenue per trading day: **₦280,855.61**
- Menu income: **₦95,398,050**; Menu units: **36,631**; Menu dishes: **181**
- Menu share: **96.2236%**; Avg menu price: **₦2,604.30**
- Menu items per receipt: **3.9528**; Menu avg ticket: **₦10,294.38**
- Cash share: **0.9707%**; Food revenue: **₦95,398,050**
- Cost coverage: **0.0%**; COGS: **₦0**; Gross/Net profit: **blank**
- OPEX: **₦12,440,000**; OPEX %: **12.5477%**; After OPEX before food cost: **₦86,702,030**

## Breakdown parity (KPI 2.3)

All rows below were compared to `golden_2024.json` within ±₦0.01 (weekday: revenue per
trading day).

### Revenue by month

| Month | Computed | Golden | Match |
|---|---:|---:|---|
| 2024-01 | 4,109,650.00 | 4,109,650.00 | yes |
| 2024-02 | 6,883,250.00 | 6,883,250.00 | yes |
| 2024-03 | 8,496,600.00 | 8,496,600.00 | yes |
| 2024-04 | 7,810,250.00 | 7,810,250.00 | yes |
| 2024-05 | 7,273,000.00 | 7,273,000.00 | yes |
| 2024-06 | 8,320,850.00 | 8,320,850.00 | yes |
| 2024-07 | 9,104,800.00 | 9,104,800.00 | yes |
| 2024-08 | 9,609,400.00 | 9,609,400.00 | yes |
| 2024-09 | 10,567,200.00 | 10,567,200.00 | yes |
| 2024-10 | 8,955,200.00 | 8,955,200.00 | yes |
| 2024-11 | 10,041,750.00 | 10,041,750.00 | yes |
| 2024-12 | 7,970,080.00 | 7,970,080.00 | yes |

### Revenue by category

| Category | Computed | Golden | Match |
|---|---:|---:|---|
| Drinks | 5,446,750.00 | 5,446,750.00 | yes |
| Local Meals | 4,971,300.00 | 4,971,300.00 | yes |
| Packaging & Fees | 3,743,980.00 | 3,743,980.00 | yes |
| Peppersoup | 1,977,400.00 | 1,977,400.00 | yes |
| Proteins | 19,714,100.00 | 19,714,100.00 | yes |
| Rice, Pasta & Beans | 16,621,000.00 | 16,621,000.00 | yes |
| Salads & Fruit | 219,550.00 | 219,550.00 | yes |
| Sauces & Stews | 902,500.00 | 902,500.00 | yes |
| Snacks & Chips | 529,300.00 | 529,300.00 | yes |
| Soups & Swallow Combos | 38,281,200.00 | 38,281,200.00 | yes |
| Swallow & Extras | 6,734,950.00 | 6,734,950.00 | yes |

### Revenue by payment

| Payment | Computed | Golden | Match |
|---|---:|---:|---|
| Cash | 962,350.00 | 962,350.00 | yes |
| Debit Card | 98,179,680.00 | 98,179,680.00 | yes |

### Revenue by daypart

| Daypart | Computed | Golden | Match |
|---|---:|---:|---|
| Afternoon | 23,802,130.00 | 23,802,130.00 | yes |
| Evening | 47,446,870.00 | 47,446,870.00 | yes |
| Lunch | 23,617,010.00 | 23,617,010.00 | yes |
| Morning | 4,276,020.00 | 4,276,020.00 | yes |

### Revenue by hour

| Hour | Computed | Golden | Match |
|---|---:|---:|---|
| 8:00 | 120,600.00 | 120,600.00 | yes |
| 9:00 | 1,146,020.00 | 1,146,020.00 | yes |
| 10:00 | 3,009,400.00 | 3,009,400.00 | yes |
| 11:00 | 4,479,250.00 | 4,479,250.00 | yes |
| 12:00 | 5,791,900.00 | 5,791,900.00 | yes |
| 13:00 | 6,265,260.00 | 6,265,260.00 | yes |
| 14:00 | 7,080,600.00 | 7,080,600.00 | yes |
| 15:00 | 7,866,560.00 | 7,866,560.00 | yes |
| 16:00 | 8,079,660.00 | 8,079,660.00 | yes |
| 17:00 | 7,855,910.00 | 7,855,910.00 | yes |
| 18:00 | 8,864,450.00 | 8,864,450.00 | yes |
| 19:00 | 10,630,100.00 | 10,630,100.00 | yes |
| 20:00 | 12,977,750.00 | 12,977,750.00 | yes |
| 21:00 | 12,942,110.00 | 12,942,110.00 | yes |
| 22:00 | 2,032,460.00 | 2,032,460.00 | yes |

### Revenue per trading day by weekday

| Weekday | Computed | Golden | Match |
|---|---:|---:|---|
| Friday | 289,785.80 | 289,785.80 | yes |
| Monday | 278,648.04 | 278,648.04 | yes |
| Saturday | 307,857.20 | 307,857.20 | yes |
| Sunday | 273,926.67 | 273,926.67 | yes |
| Thursday | 275,561.57 | 275,561.57 | yes |
| Tuesday | 266,764.40 | 266,764.40 | yes |
| Wednesday | 273,734.20 | 273,734.20 | yes |

### Top 10 dishes by revenue

| Dish | Computed | Golden | Match |
|---|---:|---:|---|
| Fisherman Soup | 8,964,300.00 | 8,964,300.00 | yes |
| Afang Soup | 8,883,500.00 | 8,883,500.00 | yes |
| Jollof Rice | 4,900,800.00 | 4,900,800.00 | yes |
| Chicken | 4,318,500.00 | 4,318,500.00 | yes |
| Turkey | 3,813,000.00 | 3,813,000.00 | yes |
| White Soup | 3,326,500.00 | 3,326,500.00 | yes |
| Melon Soup | 3,191,800.00 | 3,191,800.00 | yes |
| Beef | 3,075,000.00 | 3,075,000.00 | yes |
| Vegetable Soup | 2,970,800.00 | 2,970,800.00 | yes |
| Seafood Okra | 2,899,900.00 | 2,899,900.00 | yes |

## OPEX parity and monthly allocation (KPI 2.5)

Baseline ledger: 61 rows, total amounts **₦12,440,000**. Rows with blank amount are ignored
exactly as the DAX `Table.SelectRows(..., [amount] <> null and [amount] <> 0)` step does.

Algorithm implemented in `1_Scripts\expenses.py` (`allocate_expenses`):
- `month`: actual days in that month (leap-year February = 29); `quarter`: actual quarter days;
  `year`: 365/366 days; `day` or blank: one day.
- `daily_amount = amount / days`; each emitted day carries its own `month_start`.
- OPEX sums allocated daily amounts whose `month_start` is present in the sales context.

| Month | Computed OPEX | Expected | Match |
|---|---:|---:|---|
| 2024-01 | 1,039,398.9071038251 | 1,039,398.9071038251 | yes |
| 2024-02 | 1,028,469.9453551914 | 1,028,469.9453551914 | yes |
| 2024-03 | 1,039,398.9071038251 | 1,039,398.9071038251 | yes |
| 2024-04 | 1,033,934.4262295081 | 1,033,934.4262295081 | yes |
| 2024-05 | 1,039,398.9071038251 | 1,039,398.9071038251 | yes |
| 2024-06 | 1,033,934.4262295081 | 1,033,934.4262295081 | yes |
| 2024-07 | 1,039,398.9071038251 | 1,039,398.9071038251 | yes |
| 2024-08 | 1,039,398.9071038251 | 1,039,398.9071038251 | yes |
| 2024-09 | 1,033,934.4262295081 | 1,033,934.4262295081 | yes |
| 2024-10 | 1,039,398.9071038251 | 1,039,398.9071038251 | yes |
| 2024-11 | 1,033,934.4262295081 | 1,033,934.4262295081 | yes |
| 2024-12 | 1,039,398.9071038251 | 1,039,398.9071038251 | yes |
| **Total** | **12,440,000.00** | **12,440,000.00** | **yes** |

Manual check (January): ₦600,000 salaries + ₦170,000 generator + ₦100,000 miscellaneous
+ ₦2,000,000 annual rent × 31 / 366 = **₦1,039,398.9071038251**.

Allocation modes are unit-tested with synthetic rows: month (leap February, 29 days),
quarter (Q2, 91 days spread across 30/31/30 day months), year (366 days in 2024), day,
blank default-to-day, plus null amount and zero amount exclusion.

## Gate and rank parity (KPIs 2.4, 2.6)

- Zero cost baseline: coverage **0%**, COGS **0**, `gross_profit is None`,
  `net_profit is None`; texts return `-`.
- Threshold test: 95.0% coverage unlocks Gross Profit; below 95% stays `None`.
- Total row: `Menu Rank` and `Revenue Rank` are blank (`None`).
- Single dish: Fisherman Soup returns rank **1**, Afang Soup rank **2**; a filtered
  single-dish frame also returns rank 1.
- Ties use RANKX skip semantics (method `min`): tied dishes share rank 2 and the next rank is 4.

## Deltas found and resolved (KPI 2.7)

| Delta | Resolution |
|---|---|
| `Menu Share` returned 1.0 instead of golden **0.9622361979071843** | Fixed to `Menu Income / Revenue`, matching `golden_2024.json` and PRD §16.1 (₦95,398,050 / ₦99,142,030). The reference DAX line `DIVIDE([Menu Income], CALCULATE([Menu Income], ALLSELECTED(Sales)))` would evaluate to 100% at an unfiltered total; the frozen fixture and PRD acceptance table are the M2 contract, so the implementation follows the golden value. No fixture was edited. |
| `items_per_receipt` / `avg_selling_price` were only implied, not callable | Added `metrics.items_per_receipt` and `metrics.avg_selling_price`; both match golden. These are headline helper measures beyond the 39 DAX declarations. |
| `_expand_expenses` iterated blank-amount expense rows and did not implement the DAX null/zero row filter explicitly | Moved allocation to `expenses.py::allocate_expenses`; blank/zero amounts excluded; all spread modes and month boundaries match PRD §11.4. |
| `cogs` used a convoluted conditional expression | Replaced with typed `SUMX` port ignoring blank costs (not zero-costing them), with tests for partial and full coverage. |
| `menu_rank` had dead code and could not rank on a total row | Replaced with a deterministic global dish rank by Menu Income; blank on total row; tested filtered and full frame. |
| `revenue_rank`, breakdown helpers and all measure functions lacked full docstrings/type hints | Rewritten with typed pure functions and docstrings; chart aggregation helpers added for category, payment, hour, weekday and top dishes. |

No unexplained delta remains. `0_Inputs\golden_2024.json` was not modified.
