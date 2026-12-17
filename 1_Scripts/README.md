# Scripts — pipeline, metrics and tests

Product logic lives here. Nothing in this folder imports Streamlit or renders anything.

## Planned modules

| Module | Responsibility | Milestone |
|---|---|---|
| `schema.py` | The 16-column contract, dtypes, required/optional columns | M0 |
| `ingest.py` | Read CSV, run V1–V12, derive month/weekday/hour columns | M0–M1 |
| `costs.py` | Cost-book operations, `unit_cost` lookup, coverage | M3 |
| `expenses.py` | Spread allocation (day/month/quarter/year) | M3 |
| `metrics.py` | All 39 measures as pure functions | M2 |
| `insights.py` | Deterministic observations from the filtered data | M4 |
| `export_pdf.py` | Six-page ReportLab report | M5 |
| `tests/` | pytest suite and fixtures | M0 onward |

## Rules

1. `metrics.py` takes `(group_df, universe_df, flags)` and returns a value or `None`. It does not know about the UI.
2. `None` means "not applicable / gated"; `0.0` means a real zero.
3. Every measure has a unit test and a parity assertion against `0_Inputs\golden_2024.json`.
4. Validation never drops rows silently. It returns kept rows plus a rejection report.
5. Expense allocation is one function with one behaviour: emit a daily ledger. No duplicated logic in the UI.

## Tests

```powershell
cd C:\Users\USER\Downloads\Sandwich
pytest 1_Scripts\tests -q
```

Fixtures for bad uploads belong in `1_Scripts\tests\fixtures\` and must cover the eight blocking cases in the PRD (M1).

## Baseline check

```powershell
python -c "import pandas as pd; s=pd.read_csv('0_Inputs/PowerBI_Sales.csv'); print(len(s), s.line_total.sum())"
```

Expected: `33222 99142030.0`
