import shutil
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font

import paths

SRC = str(paths.CATEGORY_WORKBOOK)
BAK = str(paths.ARCHIVE / "Category_Map_2024.xlsx.bak")
paths.ARCHIVE.mkdir(parents=True, exist_ok=True)
shutil.copyfile(SRC, BAK)

MEAN = {
    "P": ("Premium", "confirmed"),
    "PM": ("Premium", "confirmed"),
    "R": ("Regular", "confirmed"),
    "M": ("Medium", "inferred"),
    "B": ("Big", "inferred"),
    "S": ("Small", "inferred"),
    "PR": ("Premium tier", "inferred"),
    "PRE": ("Premium top tier", "inferred"),
    "BI": ("Bigger than B", "inferred"),
    "O": ("Unknown - confirm", "unknown"),
    "RE": ("Unknown - confirm", "unknown"),
    "MN": ("Unknown - confirm (between Small and Medium)", "unknown"),
}
FILL = {
    "confirmed": PatternFill("solid", fgColor="C6EFCE"),  # green
    "inferred": PatternFill("solid", fgColor="FFEB9C"),   # yellow
    "unknown": PatternFill("solid", fgColor="F8CBAD"),    # orange
}
TEXT = {
    "confirmed": "Premium / Regular - confirmed by owner",
    "inferred": "Inferred from prices - confirm with manager",
    "unknown": "Unknown - ask manager",
}

wb = load_workbook(SRC)
ws = wb["Size Codes"]
ws["A2"] = ("Some meanings confirmed by the owner: P and PM = Premium, R = Regular. "
            "Green = confirmed, yellow = inferred from prices, orange = unknown.")

for r in range(5, ws.max_row + 1):
    code = ws.cell(r, 1).value
    if code in MEAN:
        meaning, status = MEAN[code]
        cell = ws.cell(r, 6)
        cell.value = meaning
        cell.fill = FILL[status]
        if status == "confirmed":
            cell.font = Font(bold=True)

wb.save(SRC)
print("updated", SRC, "(backup at", BAK + ")")
