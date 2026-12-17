import ast, io, json, sys
sys.path.insert(0, "1_Scripts")

# syntax all modified files
for f in ["3_App/app.py", "3_App/shared.py", "3_App/ui_components.py", "3_App/theme.py"]:
    ast.parse(io.open(f, encoding="utf-8").read())
print("syntax ok")

# golden parity
import pandas as pd
from schema import load_sales, add_derived
from costs import apply_costs
from metrics import all_measures

df = add_derived(load_sales("0_Inputs/PowerBI_Sales.csv"))
cb = pd.read_excel("0_Inputs/Fraiche_Cost_Tracker_2024.xlsx", sheet_name="Item Costs")
ex = pd.read_excel("0_Inputs/Fraiche_Cost_Tracker_2024.xlsx", sheet_name="Expenses")
df = apply_costs(df, cb)
m = all_measures(df, ex)
g = json.load(io.open("0_Inputs/golden_2024.json", encoding="utf-8"))
assert m["Revenue"] == g["revenue"], (m["Revenue"], g["revenue"])
assert m["Receipts"] == g["receipts"]
assert m["Trading Days"] == g["trading_days"]
print("parity ok")

# AppTest checks
from streamlit.testing.v1 import AppTest

at = AppTest.from_file("3_App/app.py", default_timeout=60)
at.run()
print("exception:", at.exception)
print("radio options:", [r.options for r in at.sidebar.radio])
print("menu:", at.sidebar.radio[0].value if at.sidebar.radio else None)
print("sidebar widget types:", [w.type for w in at.sidebar])
print("main widget labels:", [getattr(w, "label", "") for w in at.main])
