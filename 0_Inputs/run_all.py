#!/usr/bin/env python3
"""Rebuild every derived file from the raw POS exports, in order."""
import subprocess
import sys

import paths


def run(script, *args):
    cmd = [sys.executable, str(paths.SCRIPTS / script), *[str(a) for a in args]]
    print(">", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main():
    paths.INTERMEDIATE.mkdir(parents=True, exist_ok=True)
    paths.PROCESSED.mkdir(parents=True, exist_ok=True)
    paths.EXCEL_DIR.mkdir(parents=True, exist_ok=True)

    run("flatten_pos_sales.py", paths.RAW_POS, paths.FLAT_CSV)
    run("apply_categories.py", paths.FLAT_CSV, paths.CATEGORY_MAP, paths.CATEGORIZED_CSV)
    run("make_powerbi_table.py")
    run("build_excel.py")

    print("\nDone. Rebuilt:")
    print(" ", paths.FLAT_CSV)
    print(" ", paths.CATEGORIZED_CSV)
    print(" ", paths.SALES_CSV)
    print(" ", paths.CALENDAR_CSV)
    print(" ", paths.WORKBOOK)


if __name__ == "__main__":
    main()
