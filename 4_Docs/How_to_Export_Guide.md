# How to Export Your Sales Data for Sandwich

**For:** the restaurant owner or manager
**Time:** about 10 minutes the first time, 2 minutes after that
**You will produce:** one CSV or Excel (`.xlsx`) file containing every item sold, line by line, for the period you choose

> **Draft status:** this guide is written from the 2024 export structure. Before the pilot, confirm each screen name against the owner's actual QuickBooks version and add screenshots. Menu names differ slightly between QuickBooks POS, QuickBooks Desktop and QuickBooks Online.

---

## 1. What Sandwich needs, and why

Sandwich does not need your profit and loss statement. It needs the **sales detail**: one row for every item on every receipt.

That is what makes questions like these answerable:

- Which dishes earned the most last quarter?
- Which day of the week earns the most per trading day?
- What time of day are we busiest?
- If I cost this plate, what margin does it actually make?

A summary report that only gives totals per item cannot answer the first three, because it loses the receipt and the time. **Export the detail, not the summary.**

You can upload the QuickBooks **Sales Detail** export as CSV or as an Excel workbook (`.xlsx`). Sandwich recognises the report title rows and the receipt/item layout, converts it to its tidy line-by-line format, and shows what it read and skipped before you continue. For an `.xlsx` workbook, Sandwich reads the sheet named `Sales Detail` when present, otherwise the first sheet; other sheets are ignored.

---

## 2. Before you start

1. Make sure everyone has finished trading for the day, or choose a period that ended yesterday. A live day produces a partial file.
2. Decide the period. For the pilot, export **one full calendar year**: 1 January to 31 December.
3. Know where the file will save. Use a folder you can find again, for example `Documents\Sandwich\`.
4. Have your POS login ready. Reporting usually needs manager access.

---

## 3. Step-by-step: QuickBooks POS

Menu names vary by version. Look for the closest match.

1. Open **Reports**.
2. Open **Sales**.
3. Choose **Sales Detail** (sometimes called **Sales by Item Detail**, **Item Sales Detail**, or **Transaction Detail**).
   - If you only see **Sales Summary** or **Item Summary**, stop and read §4.
4. Set the date range to the full period, for example `01/01/2024` to `31/12/2024`.
5. Set the filter to **All items** and **All payment types**.
6. Run the report.
7. Check the preview: each item on a receipt should appear as its own line, with a date and a time.
8. Choose **Export** or **Print → Export to Excel**.
9. Save as **CSV (Comma delimited)** or keep the Excel workbook as **Excel Workbook (`.xlsx`)**. Both are accepted. Keep the report layout as exported; do not delete its title rows, and keep date/time columns as real date/time cells in Excel.
10. Name the file with the period, for example `SalesDetail_2024.csv` or `SalesDetail_2024.xlsx`.

### If your QuickBooks is Online

1. Go to **Reports**.
2. Search for **Sales by Product/Service Detail**.
3. Set the period to the full year.
4. Run the report, then **Export → Export to Excel**.
5. If the export has no time column, export **Transaction List by Date** as well; Sandwich can combine them.

### If your POS is not QuickBooks

The requirement is the same: a line-level sales export with date, time, receipt number, item name, quantity, unit price and line total. Send one sample month before the pilot so the columns can be mapped.

---

## 4. If you can only export a summary

An item summary tells you **what** sold, not **when** or **on which receipt**. Sandwich can show item totals from it, but it cannot show trading patterns, average basket, or daypart performance.

You have two options:

- **Preferred:** find the detail report. It usually exists under Sales → Detail.
- **Fallback:** ask your POS provider or accountant to enable the detail export. It is normally a permission or report-template setting.

Do not send a summary and describe it as detail. The numbers will look plausible and be wrong for half the pages.

---

## 5. Check the file before uploading

Open the CSV or `.xlsx` in Excel. Confirm:

| Check | What good looks like |
|---|---|
| One row per item line | A receipt with three items has three rows |
| Date column | A real date, not text like "Jan-24" |
| Time column | A time such as `8:42:11 PM` |
| Receipt column | The same receipt number repeats for items on one bill |
| Item column | The item name, not only a code |
| Quantity | A number, usually 1 or more |
| Amount | The line amount, in naira (commas such as `"7,500.00"` are fine) |
| Receipt layout | A receipt row followed by its item rows (the standard Sales Detail layout) |
| Report footer | A final report-total row is recognised and skipped; it is not counted as a sale |

For a raw QuickBooks Sales Detail export (CSV or `.xlsx`), leave the title rows ("Sales Detail", the date and time, blank rows) and the report-total row in place. Sandwich detects them, shows how many rows it skipped, and never counts the total row as revenue. If you are uploading a tidy file from another POS, the first row should be the column headers described in §9.

---

## 6. Upload to Sandwich

1. Open Sandwich.
2. Choose **Upload sales file**.
3. Select the CSV or `.xlsx` file.
4. Wait for the validation summary. It shows rows read, date range, receipts, revenue, and any warnings. A raw Sales Detail file also shows a **Raw POS export** note with the receipt/item counts and skipped title, blank and total rows.
5. Read the warnings. If a warning says rows were excluded, check the file before continuing.
6. Confirm.

Nothing is calculated until you confirm. If the summary looks wrong, cancel and fix the file; the previous data stays intact.

---

## 7. What Sandwich checks

| Check | If it fails |
|---|---|
| Raw POS export (Sales Detail) | It counts every preamble, blank, total and unreadable row; unreadable rows stop the upload |
| Excel workbook (`.xlsx`) | It reads the `Sales Detail` sheet when present, otherwise the first sheet; a broken workbook or missing Sales Detail layout stops the upload |
| The 16 required columns exist (tidy file) | It names the missing columns; the file is not loaded |
| Dates parse | It names the rows with bad dates |
| Quantities and amounts are numbers | It names the rows with text in numeric columns |
| Receipt keys are present | It offers to build them as `date\|receipt` |
| Duplicate rows | It reports the count; you decide whether to keep |
| Receipt totals reconcile with item lines | It reports the receipt count that differs by more than 1% |
| Unusual hours | It flags sales outside 8am–10pm |
| Unknown categories | It lists them for confirmation |

---

## 8. Common problems

| Symptom | Cause | Fix |
|---|---|---|
| "Missing column: line_total" | The file is not a recognised QuickBooks Sales Detail export and uses different column names | Upload the Sales Detail export as CSV or `.xlsx`, or rename the tidy columns to match §9 |
| Dates show as numbers like 45321 | Excel stored dates as serial numbers instead of real dates | Format the column as Date in Excel (or export CSV from the POS), then upload again |
| Currency shows `₦2,500.00` | Formatted text, not a number | Remove the symbol and thousands separators |
| Every row is a total | You exported the summary report | Export Sales Detail |
| Receipt numbers repeat across years | The POS reuses numbers | Use `date + receipt` as the key; Sandwich does this automatically |
| Time column missing | Summary export | Export the transaction list, or use a POS report that includes time |
| File opens with strange characters | Wrong encoding | Save as CSV UTF-8 |
| Revenue is double the POS | A summary total row was imported as a sale | Export Sales Detail; Sandwich skips the report-total row automatically |
| A raw export is rejected as missing columns | The file is not a Sales Detail layout | Check the report is **Sales Detail**, not Item Summary; export it again as CSV or `.xlsx` |

---

## 9. Column mapping

QuickBooks POS **Sales Detail** exports (CSV and `.xlsx`) are the primary upload and do not need this mapping: Sandwich flattens the receipt/item rows and derives `category`, `dish`, `size_code`, `size_meaning`, `hour` and `daypart` using its item rules. Review the category suggestions on the upload screen before continuing.

If you need to prepare a tidy file by hand for another POS, this is the target. Extra columns are ignored; missing required columns stop the upload.

| Sandwich column | Required | Typical QuickBooks column | Notes |
|---|---|---|---|
| `date` | Yes | Date | Real date |
| `time` | Yes | Time | 12-hour with AM/PM |
| `receipt` | Yes | Receipt # / Doc Num | Number or text |
| `receipt_key` | Auto | — | Built as `date\|receipt` if absent |
| `payment` | Yes | Payment Type / Tender | Cash, Debit Card, Transfer |
| `item_no` | No | Item # / SKU | Helps match costs |
| `item_name` | Yes | Item / Product/Service | Must match the cost book |
| `category` | No | — | Sandwich proposes one; you confirm |
| `dish` | No | — | Coarser grouping, for ranking |
| `size_code` | No | — | e.g. P, R, L |
| `size_meaning` | No | — | e.g. Plate, Pack |
| `qty` | Yes | Qty | Number |
| `unit_price` | Yes | Price / Rate | Number |
| `line_total` | Yes | Amount | Number; the only revenue column |
| `hour` | Auto | — | Derived from `time` |
| `daypart` | Auto | — | Derived from `hour` |

`category`, `dish`, `size_code` and `size_meaning` are usually **not** in a POS export. They come from Sandwich's category rules and your confirmation. Do not invent them in Excel; the app will help you assign them.

---

## 10. Your data stays yours

- The file is processed on the machine where Sandwich runs.
- Nothing is uploaded to a third party in Phase 0.
- Your figures are not shared, benchmarked, or published.
- Any screenshot used to demonstrate Sandwich uses an anonymised dataset.

---

## 11. Screenshots to add before the pilot

- [ ] The Reports menu with Sales open
- [ ] The Sales Detail report options
- [ ] The date range selector
- [ ] The Export button
- [ ] A correct CSV/Excel export open in Excel, with the header row visible
- [ ] The Sandwich validation summary

Replace each checkbox with a cropped screenshot from the owner's actual system. A guide with someone else's menus is worse than no guide.

---

## 12. If you get stuck

Send:

1. The report name you used.
2. A screenshot of the export options.
3. The first five rows of the file, with customer names removed.

Do not send the whole year by email. Use a shared folder or a USB drive.
