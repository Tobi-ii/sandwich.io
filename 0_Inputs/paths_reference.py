"""Central file paths for the Fraiche Restaurant 2024 sales pipeline.

Every script imports from here so the folder can be reorganised without
editing each script. Paths are resolved relative to this file, so scripts
can be run from any working directory.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

RAW = ROOT / "1_Raw_Data"
PROCESSED = ROOT / "2_Processed_Data"
INTERMEDIATE = PROCESSED / "intermediate"
EXCEL_DIR = ROOT / "3_Excel"
DOCS = ROOT / "4_Docs"
SCRIPTS = ROOT / "5_Scripts"
BRAND = ROOT / "6_Brand"
ARCHIVE = ROOT / "_Archive"

# --- raw exports ---------------------------------------------------------
RAW_POS = RAW / "Books 2024 Full Breakdown.xlsx"
RAW_ITEM_SUMMARY = RAW / "Book1 2024 new.xlsx"
RAW_ITEM_SUMMARY_OLD = RAW / "Book1 2024.xlsx"

# --- processed data ------------------------------------------------------
FLAT_CSV = INTERMEDIATE / "Books 2024 Full Breakdown_items.csv"
CATEGORIZED_CSV = INTERMEDIATE / "Books 2024 Full Breakdown_items_categorized.csv"
ENRICHED_CSV = ARCHIVE / "Books 2024 Full Breakdown_items_enriched.csv"

CATEGORY_MAP = PROCESSED / "category_map.csv"
SALES_CSV = PROCESSED / "PowerBI_Sales.csv"
CALENDAR_CSV = PROCESSED / "PowerBI_Calendar.csv"
# Hand-maintained cost + expense workbook that Power BI reads on refresh.
COST_TRACKER = EXCEL_DIR / "Fraiche_Cost_Tracker_2024.xlsx"

# --- deliverables --------------------------------------------------------
WORKBOOK = EXCEL_DIR / "Fraiche_Sales_2024.xlsx"
CATEGORY_WORKBOOK = EXCEL_DIR / "Category_Map_2024.xlsx"
MANAGER_DOC = DOCS / "Manager Reference - Size Codes and Categories.docx"

# --- brand ---------------------------------------------------------------
LOGO_WEBP = BRAND / "logo.webp"
LOGO_PNG = BRAND / "logo.png"
