import csv

import paths

MEAN = {
    "P": "Premium", "PM": "Premium", "R": "Regular",
    "S": "Small (inferred)", "M": "Medium (inferred)", "B": "Big (inferred)",
    "PR": "Premium tier (inferred)", "PRE": "Premium tier (inferred)",
    "BI": "Bigger than B (inferred)", "O": "Unknown - confirm",
    "RE": "Unknown - confirm", "MN": "Unknown - confirm (between Small and Medium)",
}

path = str(paths.CATEGORY_MAP)
with open(path, newline="", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

fields = ["item_name", "category", "dish", "size_code", "size_meaning", "confidence"]
for r in rows:
    r["size_meaning"] = MEAN.get(r.get("size_code", ""), "")

with open(path, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, "") for k in fields})

print("updated", len(rows), "rows in", path)
