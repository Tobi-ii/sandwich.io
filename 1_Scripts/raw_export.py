"""Convert raw QuickBooks POS "Sales Detail" exports to the Sandwich schema.

A raw export has report preamble rows, a title header, then alternating
receipt rows and item rows, and a final report-total row::

    ,12/4/2026,...,FRAICHE RESTAURANT,...
    ,10:19 AM,...,Sales Detail,...
    ...
    ,Date,,Receipt #,,Receipt Type,,...,
    ,1/4/2024,,3,,Sales,...,"15,600.00",,Debit Card,,6:15:09 PM,,3,...
    ,,,61,,System,,OFADA RICE M,,OFADA RICE M,,,,1,,,,"7,500.00",...
    ...
    ,,,,,,,,,"46,617",,"99,140,180.00",...

The converter returns the 16-column sales contract used everywhere else in
Sandwich. It never drops a row silently: preamble, blank, total and unreadable
rows are counted, and unreadable rows are returned with their line numbers so
the upload screen can refuse the file and explain why.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
import io
import math
import re
from typing import Any

import pandas as pd

from item_rules import classify, size_meaning
from schema import SALES_COLUMNS

DATE_RE = re.compile(r"^(?:\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})(?:\s|$)")
TIME_RE = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?\s*(?:[AP]M)?$", re.I)
CLOCK_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AP]M)?$", re.I)


@dataclass
class RawConversion:
    """Result of reading one raw POS export."""

    df: pd.DataFrame
    stats: dict[str, Any] = field(default_factory=dict)
    receipt_mismatches: pd.DataFrame | None = None
    unparsed: pd.DataFrame | None = None


def _compact(row: list[str] | tuple[str, ...]) -> list[str]:
    """Drop empty cells the way the QuickBooks report layout requires."""
    return [value for cell in row if cell and (value := cell.strip())]


def _is_raw_header(row: list[str] | tuple[str, ...]) -> bool:
    cells = {c.lower() for c in _compact(row)}
    return (
        "date" in cells
        and "time" in cells
        and any(k in cells for k in ("receipt #", "receipt no", "receipt no.", "receipt number"))
        and any(k in cells for k in ("qty sold", "qty"))
        and any(k in cells for k in ("total", "amount"))
    )


def _detect_delimiter(text: str) -> str:
    lines = text.splitlines()
    sample = lines[:200]
    for delim in ("\t", ";", ","):
        for line in sample:
            if not line.strip():
                continue
            try:
                row = next(csv.reader([line], delimiter=delim))
            except csv.Error:
                continue
            if _is_raw_header(row):
                return delim
    return "\t" if "\t" in text[:5000] else ","


def _quick_header_index(text: str, delimiter: str) -> int | None:
    for i, line in enumerate(text.splitlines()[:200]):
        if not line.strip():
            continue
        try:
            row = next(csv.reader([line], delimiter=delimiter))
        except csv.Error:
            continue
        if _is_raw_header(row):
            return i
    return None


def is_raw_export(text: str) -> bool:
    """True when *text* looks like a QuickBooks POS Sales Detail export."""
    return _quick_header_index(text, _detect_delimiter(text)) is not None


def is_xlsx_bytes(raw: bytes) -> bool:
    """True when *raw* starts like a ZIP container (.xlsx workbooks are ZIP files)."""
    return raw.startswith(b"PK")


def _excel_cell_text(value: Any) -> str:
    """Turn an openpyxl cell value into the text-ish tokens the parser expects."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        if value.hour == value.minute == value.second == value.microsecond == 0:
            return value.strftime("%Y-%m-%d")
        if value.year <= 1900:
            return value.strftime("%H:%M:%S")
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, time):
        return value.strftime("%H:%M:%S")
    if isinstance(value, timedelta):
        total = int(value.total_seconds())
        sign = "-" if total < 0 else ""
        total = abs(total)
        hours, rem = divmod(total, 3600)
        minutes, seconds = divmod(rem, 60)
        return f"{sign}{hours:02d}:{minutes:02d}:{seconds:02d}"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return ""
        if value.is_integer():
            return str(int(value))
        return format(value, ".15g")
    return str(value)


def _excel_rows(raw: bytes) -> list[list[str]]:
    """Read the Sales Detail sheet (or first sheet) of an .xlsx workbook."""
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        names = list(wb.sheetnames)
        target_name = next(
            (name for name in names if name.strip().lower() == "sales detail"),
            names[0] if names else None,
        )
        if target_name is None:
            return []
        ws = wb[target_name]
        return [
            [_excel_cell_text(value) for value in row]
            for row in ws.iter_rows(values_only=True)
        ]
    finally:
        wb.close()


def _parse_number(value: Any) -> float | None:
    if isinstance(value, str):
        s = value
        if "," in s or "₦" in s or s[:3].upper() == "NGN":
            s = s.replace(",", "").replace("₦", "").strip()
            if s[:3].upper() == "NGN":
                s = s[3:].strip()
        try:
            return float(s)
        except ValueError:
            return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _is_num(value: Any) -> bool:
    return _parse_number(value) is not None


def _to_num(value: Any) -> float:
    parsed = _parse_number(value)
    if parsed is None:
        raise ValueError(f"not a number: {value!r}")
    return parsed


def _parse_date(token: str) -> str | None:
    token = str(token).strip().split()[0]
    try:
        if "/" in token:
            month, day, year = (int(part) for part in token.split("/"))
            return datetime(year, month, day).strftime("%Y-%m-%d")
        if "-" in token:
            year, month, day = (int(part) for part in token.split("-"))
            return datetime(year, month, day).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return None
    return None


def _parse_time(value: str) -> tuple[str, int] | None:
    match = CLOCK_RE.match(str(value).strip())
    if not match:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2))
    second = int(match.group(3) or 0)
    ampm = (match.group(4) or "").upper()
    if minute > 59 or second > 59 or hour > 23:
        return None
    if ampm:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if ampm == "PM" else 0)
    return f"{hour:02d}:{minute:02d}:{second:02d}", hour


def _daypart(hour: int) -> str:
    if hour <= 10:
        return "Morning"
    if hour <= 14:
        return "Lunch"
    if hour <= 17:
        return "Afternoon"
    return "Evening"


def _parse_receipt(cells: list[str]) -> dict[str, Any] | None:
    time_index = next((i for i, cell in enumerate(cells) if TIME_RE.match(cell)), None)
    if time_index is None or time_index < 6:
        return None
    date_iso = _parse_date(cells[0])
    clock = _parse_time(cells[time_index])
    if date_iso is None or clock is None:
        return None
    time_iso, _ = clock
    receipt_text = cells[1].strip()
    if not receipt_text:
        return None
    receipt_number = _parse_number(receipt_text)
    receipt: int | str = int(receipt_number) if receipt_number is not None else receipt_text
    receipt_qty = _parse_number(cells[time_index - 3])
    receipt_total = _parse_number(cells[time_index - 2])
    return {
        "date": date_iso,
        "time": time_iso,
        "receipt": receipt,
        "receipt_key": f"{date_iso}-{receipt}",
        "payment": cells[time_index - 1],
        "receipt_qty": receipt_qty,
        "receipt_total": receipt_total,
    }


def _parse_item(cells: list[str], receipt: dict[str, Any]) -> dict[str, Any] | None:
    if len(cells) < 3:
        return None
    unit_price = _parse_number(cells[-1])
    qty = _parse_number(cells[-2])
    if qty is None or unit_price is None:
        return None
    item_no_text = cells[0]
    if item_no_text.isdigit():
        item_no: int | str = int(item_no_text)
    else:
        item_number = _parse_number(item_no_text)
        item_no = int(item_number) if item_number is not None else item_no_text
    middle = [c for c in cells[1:-2] if c.lower() != "system"]
    item_name = middle[0] if middle else ""
    if not item_name:
        return None
    line_total = qty * unit_price
    return {
        "date": receipt["date"],
        "time": receipt["time"],
        "receipt": receipt["receipt"],
        "receipt_key": receipt["receipt_key"],
        "payment": receipt["payment"],
        "item_no": item_no,
        "item_name": item_name,
        "qty": qty,
        "unit_price": unit_price,
        "line_total": line_total,
    }


def _is_footer(cells: list[str]) -> bool:
    if any("total" in c.lower() for c in cells):
        return True
    return len(cells) == 2 and _parse_number(cells[0]) is not None and _parse_number(cells[1]) is not None


def _empty_sales() -> pd.DataFrame:
    return pd.DataFrame({col: pd.Series(dtype="object") for col in SALES_COLUMNS})


def parse_raw_export_rows(rows: list[list[str]] | list[tuple[str, ...]]) -> RawConversion | None:
    """Parse already-split rows from a raw Sales Detail export."""
    header_idx = next(
        (i for i, row in enumerate(rows[:200]) if _is_raw_header(row)),
        None,
    )
    if header_idx is None:
        return None

    items: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    unparsed: list[dict[str, Any]] = []
    classify_cache: dict[str, tuple[str, str, str, str]] = {}
    current: dict[str, Any] | None = None
    footer_rows = 0
    footer_values: tuple[float, float] | None = None
    blank_rows = 0

    for line_no, row in enumerate(rows[header_idx + 1:], start=header_idx + 2):
        cells = _compact(row)
        if not cells:
            blank_rows += 1
            continue

        if DATE_RE.match(cells[0]):
            receipt = _parse_receipt(cells)
            if receipt is None:
                current = None
                unparsed.append({
                    "line": line_no,
                    "problem": "Receipt row could not be read",
                    "values": " | ".join(cells)[:200],
                })
            else:
                current = receipt
                receipts.append(receipt)
            continue

        if current is not None:
            item = _parse_item(cells, current)
            if item is not None:
                cached = classify_cache.get(item["item_name"])
                if cached is None:
                    category, dish, size_code, _ = classify(item["item_name"])
                    cached = (category, dish, size_code, size_meaning(size_code))
                    classify_cache[item["item_name"]] = cached
                category, dish, size_code, meaning = cached
                hour = int(current["time"][:2])
                item.update({
                    "category": category,
                    "dish": dish,
                    "size_code": size_code,
                    "size_meaning": meaning,
                    "hour": hour,
                    "daypart": _daypart(hour),
                })
                items.append(item)
                continue

        if _is_footer(cells):
            footer_rows += 1
            if len(cells) == 2 and _is_num(cells[0]) and _is_num(cells[1]):
                footer_values = (_to_num(cells[0]), _to_num(cells[1]))
            continue

        unparsed.append({
            "line": line_no,
            "problem": "Row is not a receipt, item or total line",
            "values": " | ".join(cells)[:200],
        })

    if items:
        df = pd.DataFrame(items)[SALES_COLUMNS].copy()
        df["qty"] = pd.to_numeric(df["qty"], errors="coerce").astype(float)
        df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce").astype(float)
        df["line_total"] = pd.to_numeric(df["line_total"], errors="coerce").astype(float)
        df["hour"] = pd.to_numeric(df["hour"], errors="coerce").astype(int)
    else:
        df = _empty_sales()

    mismatches = None
    if receipts and items:
        rec = pd.DataFrame(receipts)
        rec = rec[["receipt_key", "date", "receipt", "payment", "receipt_total", "receipt_qty"]]
        agg = (
            df.groupby("receipt_key", as_index=False)
            .agg(items_total=("line_total", "sum"), items_qty=("qty", "sum"))
        )
        merged = rec.merge(agg, on="receipt_key", how="left")
        merged["items_total"] = merged["items_total"].fillna(0.0)
        merged["items_qty"] = merged["items_qty"].fillna(0.0)
        merged["receipt_total"] = pd.to_numeric(merged["receipt_total"], errors="coerce")
        diff = (merged["items_total"] - merged["receipt_total"]).abs()
        allowed = merged["receipt_total"].abs() * 0.01
        bad = merged[merged["receipt_total"].notna() & (diff > allowed)].copy()
        if len(bad):
            bad["difference"] = bad["items_total"] - bad["receipt_total"]
            mismatches = bad[[
                "date", "receipt", "payment", "receipt_total", "items_total",
                "difference", "receipt_qty", "items_qty",
            ]].reset_index(drop=True)

    unparsed_df = pd.DataFrame(unparsed, columns=["line", "problem", "values"]) if unparsed else None

    keys_with_items = set(df["receipt_key"]) if items else set()
    empty_receipt_rows = sum(1 for rec in receipts if rec["receipt_key"] not in keys_with_items)
    stats = {
        "file_rows": len(rows),
        "rows_before_header": header_idx + 1,
        "header_line": header_idx + 1,
        "blank_rows": blank_rows,
        "receipt_rows": len(receipts),
        "receipts_with_items": len(keys_with_items),
        "empty_receipt_rows": empty_receipt_rows,
        "item_rows": len(items),
        "footer_rows": footer_rows,
        "unparsed_rows": len(unparsed),
        "footer_qty": footer_values[0] if footer_values else None,
        "footer_total": footer_values[1] if footer_values else None,
        "footer_qty_matches": (
            bool(abs(footer_values[0] - df["qty"].sum()) <= 0.5) if footer_values and items else None
        ),
        "footer_total_matches": (
            bool(abs(footer_values[1] - df["line_total"].sum()) <= 0.5) if footer_values and items else None
        ),
    }
    return RawConversion(df=df, stats=stats, receipt_mismatches=mismatches, unparsed=unparsed_df)


def parse_raw_export(text: str) -> RawConversion | None:
    """Parse a raw Sales Detail CSV/text export, or return ``None`` for any other CSV."""
    delimiter = _detect_delimiter(text)
    if _quick_header_index(text, delimiter) is None:
        return None
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    return parse_raw_export_rows(rows)


def parse_excel_export(raw: bytes) -> RawConversion | None:
    """Parse a QuickBooks Sales Detail .xlsx workbook.

    Uses the sheet named ``Sales Detail`` when present, otherwise the first
    sheet. Returns ``None`` when the chosen sheet has no Sales Detail header.
    Malformed workbook bytes raise and are handled by the caller.
    """
    return parse_raw_export_rows(_excel_rows(raw))
