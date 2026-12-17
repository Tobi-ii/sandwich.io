# App — Streamlit front end

Rendering only. All business calculations come from `1_Scripts\`.

## Expected layout

```
3_App\
├── app.py               entry point; upload gate; navigation
├── pages\
│   ├── 1_Overview.py
│   ├── 2_Sales.py
│   ├── 3_Menu.py
│   ├── 4_Customers.py
│   ├── 5_Operations.py
│   └── 6_Profitability.py
├── components\
│   ├── filters.py       shared filter bar and state
│   ├── kpi.py           KPI card
│   ├── gate.py          cost-coverage banner and cost status
│   └── charts.py        Plotly theme: one colour, peak highlighted
└── theme\
    └── config.toml      warm palette, no default Streamlit chrome
```

## Rules

- No formula in a page file. If a number is needed, import it from `1_Scripts\metrics.py`.
- Filters live in one place and apply to every page. Do not re-implement filter logic per page.
- Every chart handles the empty case with an explanation.
- Gated values render as `—`, never `0`.
- No internal chart scrollbars at 1280×720.
- Desktop-first. Mobile is out of scope.

## Run

```powershell
cd C:\Users\USER\Downloads\Sandwich
streamlit run 3_App\app.py
```

The app is not scaffolded yet; building it is Milestone 4. Upload and validation (Milestone 1) come first.
