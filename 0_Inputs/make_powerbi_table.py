#!/usr/bin/env python3
"""
Build clean, Power BI-ready tables from the categorized POS export.

Outputs:
    PowerBI_Sales.csv     - one row per item per receipt (fact table)
    PowerBI_Calendar.csv  - date dimension
    PowerBI_README.md     - import steps + DAX measures

Cleaning rules applied:
  * dates -> ISO (YYYY-MM-DD) so no locale guessing
  * time  -> 24h (HH:MM:SS) so no AM/PM ambiguity
  * drop customer (100% null), receipt_type (all "Sales"),
    receipt_qty / receipt_total (repeat on every item row), category_source
  * add receipt_key, hour, daypart
"""
import pandas as pd

import paths

SRC = paths.CATEGORIZED_CSV
OUT_SALES = paths.SALES_CSV
OUT_CAL = paths.CALENDAR_CSV

df = pd.read_csv(SRC)

# --- types ---------------------------------------------------------------
df["date"] = pd.to_datetime(df["date"], format="%m/%d/%Y", errors="raise")
t = pd.to_datetime(df["time"], format="%I:%M:%S %p", errors="coerce")
bad_time = t.isna().sum()
df["time"] = t.dt.strftime("%H:%M:%S")

# --- derived columns -----------------------------------------------------
df["receipt_key"] = df["date"].dt.strftime("%Y-%m-%d") + "-" + df["receipt"].astype(str)
df["hour"] = t.dt.hour.astype("Int64")
df["daypart"] = pd.cut(
    df["hour"].astype("float"),
    bins=[-1, 10, 14, 17, 23],
    labels=["Morning", "Lunch", "Afternoon", "Evening"],
)

# --- select / order ------------------------------------------------------
df["date"] = df["date"].dt.strftime("%Y-%m-%d")
df["receipt"] = df["receipt"].astype(int)
df["item_no"] = df["item_no"].astype(int)
df["qty"] = df["qty"].astype(float)
df["unit_price"] = df["unit_price"].astype(float)
df["line_total"] = df["line_total"].astype(float)

cols = [
    "date", "time", "receipt", "receipt_key", "payment",
    "item_no", "item_name", "category", "dish", "size_code", "size_meaning",
    "qty", "unit_price", "line_total", "hour", "daypart",
]
df = df[cols]
df.to_csv(OUT_SALES, index=False, encoding="utf-8-sig")

# --- calendar ------------------------------------------------------------
dmin, dmax = pd.to_datetime(df["date"]).min(), pd.to_datetime(df["date"]).max()
cal = pd.DataFrame({"date": pd.date_range(dmin, dmax, freq="D")})
cal["year"] = cal["date"].dt.year
cal["month"] = cal["date"].dt.strftime("%b %Y")
cal["month_no"] = cal["year"] * 100 + cal["date"].dt.month
cal["weekday"] = cal["date"].dt.strftime("%a")
cal["weekday_no"] = cal["date"].dt.weekday + 1  # Mon=1 .. Sun=7
cal["date"] = cal["date"].dt.strftime("%Y-%m-%d")
cal.to_csv(OUT_CAL, index=False, encoding="utf-8-sig")

# --- checks --------------------------------------------------------------
print("rows:", len(df))
print("receipts:", df.groupby(["date", "receipt"]).ngroups)
print("qty:", f"{df.qty.sum():,.0f}", "| line_total:", f"{df.line_total.sum():,.0f}")
print("bad time parses:", bad_time)
print("nulls in key cols:", df[["date", "time", "receipt", "category", "dish", "qty"]].isna().sum().to_dict())
print("date range:", df.date.min(), "->", df.date.max())
print("calendar rows:", len(cal))
print("wrote:", OUT_SALES, "and", OUT_CAL)
