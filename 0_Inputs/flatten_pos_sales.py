#!/usr/bin/env python3
"""
Flatten a QuickBooks POS "Sales Detail" export (receipt row followed by its
item rows) into one tidy row per item per receipt.

Usage:
    python flatten_pos_sales.py SalesDetail.xlsx            # or .csv / .txt (tab or comma)
    python flatten_pos_sales.py SalesDetail.xlsx out.csv

Output columns:
    date, time, receipt, receipt_type, payment, customer,
    item_no, item_name, qty, unit_price, line_total,
    receipt_qty, receipt_total
Anything where the item lines do not add up to the receipt total is printed
at the end so you can inspect it (discounts, returns, etc.).
"""
import csv
import datetime as dt
import re
import sys
from pathlib import Path

import pandas as pd

DATE_RE = re.compile(r"^\d{1,2}/\d{1,2}/\d{4}")
TIME_RE = re.compile(r"^\d{1,2}:\d{2}:\d{2}\s*[AP]M$", re.I)


def num(x):
    return float(str(x).replace(",", "").strip())


def is_num(x):
    try:
        num(x)
        return True
    except ValueError:
        return False


def _clock(t):
    h12 = t.hour % 12 or 12
    return f"{h12}:{t.minute:02d}:{t.second:02d} {'AM' if t.hour < 12 else 'PM'}"


def cell_text(c):
    """Turn an Excel cell (text, number, real date or real time) into plain text."""
    if c is None or (isinstance(c, float) and pd.isna(c)):
        return ""
    if isinstance(c, dt.datetime):          # also covers pandas Timestamp
        if c.year < 1910:                   # a time-only cell stored as a datetime
            return _clock(c)
        if (c.hour, c.minute, c.second) == (0, 0, 0):
            return f"{c.month}/{c.day}/{c.year}"
        return f"{c.month}/{c.day}/{c.year} {_clock(c)}"
    if isinstance(c, dt.time):
        return _clock(c)
    if isinstance(c, float) and c.is_integer():
        return str(int(c))
    return str(c).strip()


def load_rows(path):
    """Return each row as a list of its non-empty cell values (as text)."""
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        raw = pd.read_excel(p, header=None, dtype=object).values.tolist()
    else:
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        delim = "\t" if "\t" in text[:5000] else ","
        raw = list(csv.reader(text.splitlines(), delimiter=delim))
    return [[x for x in (cell_text(c) for c in r) if x not in ("", "nan")] for r in raw]


def parse(rows):
    out, cur = [], None
    for t in rows:
        if not t:
            continue
        if DATE_RE.match(t[0]):
            ti = next((i for i, x in enumerate(t) if TIME_RE.match(x)), None)
            if ti is None or ti < 6:
                cur = None
                continue
            cur = {
                "date": t[0].split()[0],
                "time": t[ti],
                "receipt": t[1],
                "receipt_type": t[2],
                "payment": t[ti - 1],
                "customer": " ".join(t[3:ti - 3]),
                "receipt_qty": num(t[ti - 3]),
                "receipt_total": num(t[ti - 2]),
            }
        elif cur and len(t) >= 3 and is_num(t[-1]) and is_num(t[-2]):
            middle = [x for x in t[1:-2] if x.lower() != "system"]
            qty, price = num(t[-2]), num(t[-1])
            out.append({
                **cur,
                "item_no": t[0],
                "item_name": middle[0] if middle else "",
                "qty": qty,
                "unit_price": price,
                "line_total": qty * price,
            })
    return pd.DataFrame(out)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_name(src.stem + "_items.csv")

    df = parse(load_rows(src))
    if df.empty:
        sys.exit("No receipts found. Check that the export includes item lines.")

    cols = ["date", "time", "receipt", "receipt_type", "payment", "customer",
            "item_no", "item_name", "qty", "unit_price", "line_total",
            "receipt_qty", "receipt_total"]
    df = df[cols]
    df.to_csv(dst, index=False, encoding="utf-8-sig")

    chk = df.groupby(["date", "receipt"], as_index=False).agg(
        items_total=("line_total", "sum"), receipt_total=("receipt_total", "first"),
        items_qty=("qty", "sum"), receipt_qty=("receipt_qty", "first"))
    bad = chk[(chk.items_total - chk.receipt_total).abs() > 0.5]
    print(f"{len(df)} item rows from {len(chk)} receipts -> {dst}")
    print(f"Receipts where item lines do not match the receipt total: {len(bad)}")
    if len(bad):
        print(bad.head(30).to_string(index=False))


if __name__ == "__main__":
    main()
