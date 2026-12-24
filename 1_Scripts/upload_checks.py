"""
Checks and summary figures for an uploaded Sandwich sales CSV.

No Streamlit imports on purpose: this is the part that will be reused by the
analytics engine and by tests. The page (upload_page.py) only displays what
analyse() returns.

Rules carried over from the PRD non-negotiables:
  * revenue = SUM(line_total)
  * nothing is dropped or changed silently - problems are reported, not fixed
"""
from __future__ import annotations

import io
from dataclasses import dataclass

import pandas as pd

from raw_export import (
    RawConversion,
    is_xlsx_bytes,
    parse_excel_export,
    parse_raw_export,
)
from schema import SALES_COLUMNS

REQUIRED = ["date", "receipt_key", "item_name", "qty", "unit_price", "line_total"]
DUP_KEY = ["receipt_key", "item_no", "item_name", "qty", "unit_price", "line_total"]
SEVERITY = {"fix": 0, "review": 1, "note": 2, "pass": 3}


@dataclass
class Check:
    status: str                      # "fix" | "review" | "note" | "pass"
    title: str
    detail: str
    rows: pd.DataFrame | None = None  # the lines behind the message, if any
    rows_label: str = ""


@dataclass
class Report:
    ok_to_continue: bool
    checks: list[Check]
    summary: dict | None
    canonical: pd.DataFrame | None = None
    source: str = "flat"
    conversion: dict | None = None


def read_csv(raw: bytes) -> pd.DataFrame:
    """Read the upload as text. Picks the delimiter (comma, semicolon or tab) from the header line."""
    head = raw[:4096].decode("utf-8-sig", errors="replace").splitlines()[:1]
    first = head[0] if head else ""
    sep = max([",", ";", "\t"], key=first.count) if first else ","
    df = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False, encoding="utf-8-sig", sep=sep)
    df.columns = [c.strip().lower() for c in df.columns]
    return df


def _raw_summary_text(conv: RawConversion) -> str:
    s = conv.stats
    bits = [
        f"Read {s['file_rows']:,} rows.",
        f"Converted {s['item_rows']:,} sales lines from {s['receipts_with_items']:,} receipts.",
        f"Skipped {_n(s['rows_before_header'], 'title/header row', 'title/header rows')}, "
        f"{_n(s['blank_rows'], 'blank row', 'blank rows')} and "
        f"{_n(s['footer_rows'], 'report-total row', 'report-total rows')} (not sales lines).",
    ]
    if s.get("empty_receipt_rows"):
        bits.append(
            f"{_n(s['empty_receipt_rows'], 'receipt row had', 'receipt rows had')} no item lines "
            "(zero-value receipt) and was not counted."
        )
    if s["footer_total_matches"] is False or s["footer_qty_matches"] is False:
        bits.append("The report's own total row does not match the sum of its item lines.")
    if conv.receipt_mismatches is not None and len(conv.receipt_mismatches):
        bits.append(f"{_n(len(conv.receipt_mismatches), 'receipt needs', 'receipts need')} a look — see Receipt totals below.")
    bits.append("Categories, dishes and dayparts were derived from the item names and times.")
    return " ".join(bits)


def _analyse_raw(conv: RawConversion) -> Report:
    if conv.df.empty:
        checks = [Check("fix", "Raw POS export",
                        _raw_summary_text(conv) + " No item lines could be read, so this may be a summary report "
                        "rather than a Sales Detail export.")]
        if conv.unparsed is not None and len(conv.unparsed):
            checks.append(Check("fix", "Unparsed rows",
                                f"{_n(len(conv.unparsed), 'row', 'rows')} could not be read.",
                                conv.unparsed, "rows that could not be read"))
        return Report(False, _sorted(checks), None, canonical=None, source="raw", conversion=conv.stats)

    report = analyse(conv.df)
    checks = list(report.checks)
    checks.append(Check("note", "Raw POS export", _raw_summary_text(conv)))

    if conv.receipt_mismatches is not None and len(conv.receipt_mismatches):
        n_bad = len(conv.receipt_mismatches)
        checks.append(Check("review", "Receipt totals",
                            f"On {_n(n_bad, 'receipt', 'receipts')}, the item lines differ from the printed receipt "
                            "total by more than 1%. Revenue still uses the item line totals; check the receipts.",
                            conv.receipt_mismatches,
                            "receipts where item lines do not match the receipt total"))
    elif not conv.df.empty:
        checks.append(Check("pass", "Receipt totals",
                            "Every receipt's item lines add up to its printed receipt total."))

    if conv.unparsed is not None and len(conv.unparsed):
        checks.append(Check("fix", "Unparsed rows",
                            f"{_n(len(conv.unparsed), 'row', 'rows')} in the raw export could not be read as a "
                            "receipt or item line. Nothing from those rows was included; fix the export and re-upload.",
                            conv.unparsed, "rows that could not be read"))

    checks = _sorted(checks)
    ok = all(c.status != "fix" for c in checks)
    return Report(ok, checks, report.summary, canonical=conv.df, source="raw", conversion=conv.stats)


def analyse_bytes(raw: bytes) -> Report:
    """Read and check an upload. Never raises: an unreadable file becomes a 'fix' check."""
    if not raw.strip():
        return Report(False, [Check("fix", "File",
                                    "This file is empty. Export the sales report again with the sales lines included.")],
                      None)
    if is_xlsx_bytes(raw):
        try:
            excel_conv = parse_excel_export(raw)
        except Exception:
            return Report(False, [Check("fix", "Excel file",
                                        "This Excel workbook could not be read. Open it in Excel and save it "
                                        "as a standard .xlsx workbook, then upload it again.")], None)
        if excel_conv is None:
            return Report(False, [Check("fix", "Excel format",
                                        "This workbook does not contain a QuickBooks Sales Detail layout. "
                                        "Upload the Sales Detail export (CSV or Excel) or the tidy 16-column CSV.")], None)
        return _analyse_raw(excel_conv)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return Report(False, [Check("fix", "Encoding",
                                    "This file is not UTF-8. Re-export it as UTF-8 (with or without BOM); "
                                    "Latin-1 is not accepted.")], None)
    raw_conv = parse_raw_export(text)
    if raw_conv is not None:
        return _analyse_raw(raw_conv)
    try:
        df = read_csv(raw)
    except Exception:  # empty file, binary file, broken quoting, bad encoding
        return Report(False, [Check("fix", "File",
                                    "This file could not be read as a CSV. Export it again as a comma-separated CSV file.")],
                      None)
    return analyse(df)


def add_blocking_checks(report: Report, messages: list[str], title: str = "Data rules") -> Report:
    """Attach ingest-level blocking messages to a UI report and keep it closed."""
    for message in messages:
        report.checks.append(Check("fix", title, message))
    report.checks = _sorted(report.checks)
    report.ok_to_continue = False
    return report


def parse_dates(s: pd.Series) -> tuple[pd.Series, bool]:
    """Return (dates, all_iso). Accepts 2024-01-04 and 1/4/2024 (month/day/year)."""
    s = s.astype(str).str.strip().str[:10]
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    us = pd.to_datetime(s, format="%m/%d/%Y", errors="coerce")
    return iso.fillna(us), bool(iso.notna().all())


def _n(n: int, one: str, many: str) -> str:
    """'1 line' / '5 lines' with thousands separators."""
    return f"{n:,} {one if n == 1 else many}"


def _sorted(checks: list[Check]) -> list[Check]:
    return sorted(checks, key=lambda c: SEVERITY[c.status])


def analyse(df: pd.DataFrame) -> Report:
    df = df.copy()
    checks: list[Check] = []

    if len(df) == 0:
        return Report(False, [Check("fix", "File",
                                    "The file has no sales lines. Check that you exported the right report.")], None)

    if "receipt_key" not in df.columns and {"date", "receipt"} <= set(df.columns):
        df["receipt_key"] = df["date"].astype(str).str.strip() + "-" + df["receipt"].astype(str).str.strip()

    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        checks.append(Check("fix", "Required columns",
                            "These columns are missing: " + ", ".join(missing) + ". Re-export the file with them included."))
        return Report(False, checks, None)
    checks.append(Check("pass", "Required columns", "Every column the analysis needs is present."))
    # Keep the parsed frame for the validation step. It may still be missing
    # optional canonical columns, which validate_frame reports as V1.
    canonical = df.copy()

    # ---- numbers
    for c in ("qty", "unit_price", "line_total"):
        values = df[c]
        if pd.api.types.is_numeric_dtype(values):
            df[c + "_n"] = pd.to_numeric(values, errors="coerce")
        else:
            df[c + "_n"] = pd.to_numeric(values.astype(str).str.replace(",", "", regex=False), errors="coerce")
    bad_num = df[["qty_n", "unit_price_n", "line_total_n"]].isna().any(axis=1)
    if bad_num.any():
        checks.append(Check("fix", "Quantities and prices",
                            f"{_n(int(bad_num.sum()), 'line has', 'lines have')} a quantity or price that is not a number.",
                            df.loc[bad_num, ["receipt_key", "item_name", "qty", "unit_price", "line_total"]],
                            "lines with a non-numeric value"))
        return Report(False, _sorted(checks), None)

    # ---- dates
    dates, all_iso = parse_dates(df["date"])
    if dates.isna().any():
        checks.append(Check("fix", "Dates",
                            f"{_n(int(dates.isna().sum()), 'line has', 'lines have')} a date that could not be read. "
                            "Use year-month-day, for example 2024-01-04.",
                            df.loc[dates.isna(), ["receipt_key", "date", "item_name"]],
                            "lines with an unreadable date"))
        return Report(False, _sorted(checks), None)
    if all_iso:
        checks.append(Check("pass", "Dates", "Every date is a valid year-month-day."))
    else:
        checks.append(Check("note", "Dates",
                            "Dates are written month/day/year, so 1/4/2024 is read as 4 January. "
                            "Exporting them as 2024-01-04 removes any doubt."))
    df["date_d"] = dates

    # ---- arithmetic
    diff = (df["qty_n"] * df["unit_price_n"] - df["line_total_n"]).abs() > 0.5
    n_lines = len(df)
    if diff.any():
        checks.append(Check("review", "Line totals",
                            f"On {_n(int(diff.sum()), 'line', 'lines')}, quantity \u00d7 price does not equal the line total.",
                            df.loc[diff, ["receipt_key", "item_name", "qty", "unit_price", "line_total"]],
                            "lines where the arithmetic differs"))
    else:
        checks.append(Check("pass", "Line totals",
                            f"Quantity \u00d7 price equals the line total on all {n_lines:,} lines."))

    # ---- returns / zero lines
    nonpos = (df["qty_n"] <= 0) | (df["line_total_n"] <= 0)
    if nonpos.any():
        checks.append(Check("review", "Returns and zero-value lines",
                            f"{_n(int(nonpos.sum()), 'line has', 'lines have')} a zero or negative quantity or amount. "
                            "They are counted in revenue as they appear in the file.",
                            df.loc[nonpos, ["receipt_key", "item_name", "qty", "unit_price", "line_total"]],
                            "zero or negative lines"))

    # ---- repeated lines (kept, never removed)
    key = [c for c in DUP_KEY if c in df.columns]
    extra = df.duplicated(subset=key, keep="first")
    if extra.any():
        every = df.duplicated(subset=key, keep=False)
        shown = df.loc[every, [c for c in ["receipt_key", "item_no", "item_name", "qty", "unit_price", "line_total"]
                               if c in df.columns]].sort_values(["receipt_key", "item_name"])
        n_rec = shown["receipt_key"].nunique()
        checks.append(Check("review", "Repeated lines",
                            f"{_n(int(extra.sum()), 'line is', 'lines are')} identical to another line on the same receipt "
                            f"({_n(n_rec, 'receipt', 'receipts')}). They are kept and counted. A receipt can legitimately "
                            "list the same item twice, so check the receipts before treating them as errors.",
                            shown, "the repeated lines with their matching originals"))
    else:
        checks.append(Check("pass", "Repeated lines", "No line repeats an identical line on the same receipt."))

    # ---- coverage of the date range
    first, last = dates.min(), dates.max()
    have = pd.DatetimeIndex(dates.dt.normalize().unique())
    span = pd.date_range(first, last, freq="D")
    gaps = span.difference(have)
    if len(gaps):
        gap_df = pd.DataFrame({"date": gaps.strftime("%Y-%m-%d"), "weekday": gaps.strftime("%A")})
        checks.append(Check("note", "Days with sales",
                            f"{len(have):,} of the {len(span):,} days in the range have sales. "
                            f"{len(gaps):,} {'day has' if len(gaps) == 1 else 'days have'} none. "
                            "Check whether the restaurant was closed or the export is missing days.",
                            gap_df, "the days with no sales"))
    else:
        checks.append(Check("pass", "Days with sales", f"All {len(span):,} days in the range have sales."))

    # ---- categories (only when the file carries them)
    if "category" in df.columns:
        cat = df["category"].astype(str).str.strip()
        unmapped = (cat == "") | (cat.str.lower() == "other (review)")
        if unmapped.any():
            items = (df.loc[unmapped].groupby("item_name", as_index=False)
                       .agg(lines=("item_name", "size"), revenue=("line_total_n", "sum"))
                       .sort_values("revenue", ascending=False))
            checks.append(Check("review", "Categories",
                                f"{_n(items.shape[0], 'item has', 'items have')} no real category yet "
                                f"({_n(int(unmapped.sum()), 'line', 'lines')}).", items, "the items without a category"))
        else:
            checks.append(Check("pass", "Categories", "Every item has a category."))

    summary = {
        "revenue": float(df["line_total_n"].sum()),
        "lines": n_lines,
        "receipts": int(df["receipt_key"].nunique()),
        "first": first.to_pydatetime(),
        "last": last.to_pydatetime(),
        "days_with_sales": int(len(have)),
        "days_in_range": int(len(span)),
        "totals_match": not bool(diff.any()),
    }
    checks = _sorted(checks)
    return Report(all(c.status != "fix" for c in checks), checks, summary, canonical=canonical, source="flat")
