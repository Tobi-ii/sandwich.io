# Power BI build guide — Fraiche Restaurant 2024

## Files

| File | What it is |
|---|---|
| `2_Processed_Data/PowerBI_Sales.csv` | Fact table — one row per item per receipt (33,222 rows, 9,267 receipts) |
| `2_Processed_Data/PowerBI_Calendar.csv` | Date dimension (355 days, Jan 4 → Dec 23 2024) |
| `4_Docs/PowerBI_Measures.dax` | All DAX measures, ready to paste |

The fact table is already cleaned:
- **date** = ISO `YYYY-MM-DD` (no US/Nigerian locale guessing)
- **time** = 24-hour `HH:MM:SS`
- **line_total / unit_price / qty** = plain numbers (no commas or currency symbols)
- dropped: `customer` (100% empty), `receipt_type` (all "Sales"), `receipt_qty` / `receipt_total` (repeat on every item row), `category_source`
- added: `receipt_key`, `hour`, `daypart`

## 1. Import (Power Query)

1. **Get Data → Text/CSV** → `2_Processed_Data/PowerBI_Sales.csv` → **Transform Data**.
2. Set types:
   - `date` → **Date**
   - `time` → **Time**
   - `receipt`, `item_no`, `hour` → **Whole Number**
   - `qty`, `unit_price`, `line_total` → **Decimal Number**
   - everything else → **Text**
3. Because the date is already ISO `YYYY-MM-DD`, it imports correctly under any locale. (No "Using Locale" step needed.)
4. Repeat for `2_Processed_Data/PowerBI_Calendar.csv` (date → Date, month_no → Whole Number).
5. **Close & Apply**.

## 2. Model

- Create a relationship: `Calendar[date]` (one) → `Sales[date]` (many).
- Mark `Calendar` as a **date table** (Table tools → Mark as date table → `date`).
- Sort columns:
  - `Calendar[month]` → sort by `month_no`
  - `Calendar[weekday]` → sort by `weekday_no`
- Hide from report view: `Sales[receipt_key]`, `Sales[item_no]`, `Sales[hour]` (optional).

## 3. Measures

Paste everything from `4_Docs/PowerBI_Measures.dax`. Core ones:

```dax
Revenue        = SUM ( Sales[line_total] )
Receipts       = DISTINCTCOUNT ( Sales[receipt_key] )
Avg Ticket     = DIVIDE ( [Revenue], [Receipts] )
Units Sold     = SUM ( Sales[qty] )
Items per Receipt = DIVIDE ( [Units Sold], [Receipts] )
Avg Selling Price = DIVIDE ( [Revenue], [Units Sold] )
Cash Share     = DIVIDE ( CALCULATE ( [Revenue], Sales[payment] = "Cash" ), [Revenue] )
Food Revenue   = CALCULATE ( [Revenue], Sales[category] <> "Packaging & Fees" )
```

## 4. Pages

Add a **date slicer** to every page.

### Page 1 — How are we doing?
- Cards: Revenue, Receipts, Avg Ticket, Revenue MoM %
- Line chart: Revenue by day (add a monthly toggle / drill)
- Donut or bar: Revenue by category
- Bar: Revenue by payment

### Page 2 — What sells?
- Top 10 items by revenue — filter out `PACKAGING & FEES`
- Top 10 by units
- Bottom 10 (low sellers)
- Table: category, units, revenue, share of total

### Page 3 — When are we busy?
- Matrix heatmap: `Calendar[weekday]` (rows) × `Sales[hour]` (columns), values = Receipts, conditional colour
- Bar: Revenue by Daypart (Morning / Lunch / Afternoon / Evening)
- Line: Avg Ticket by month

## 5. Guardrails

- **Never sum `receipt_total`** — it was removed for that reason. Use `line_total`.
- **Use `category`**, not `department` (department was the POS "System" catch-all and is not in this table).
- `PACKAGING & FEES` is a real revenue line but should be excluded from Top Items and item counts.
- One known data exception: receipt #1379 (2/27/2024) carries a ₦1,850 discount — items sum ₦18,500 vs receipt ₦16,650. It is the only reconciliation gap.
