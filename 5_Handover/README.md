# Handover — evidence and pilot package

## Evidence folders

Create one folder per milestone. A milestone is complete only when this folder contains proof.

```
5_Handover\evidence\
├── M0\  baseline.txt, loader output
├── M1\  eight rejected-file transcripts, happy-path summary
├── M2\  parity.md with all 39 measures
├── M3\  gate scenarios at 0/40/94.9/95/100%, allocation reconciliation
├── M4\  six screenshots at 1280×720, filter matrix results
├── M5\  exported PDF, CSV row-count check
├── M6\  run logs for 2024/2025/2026, diff.md (no raw client files)
└── M7\  pilot notes, owner feedback, usage dates
```

## M6 privacy rule

`5_Handover\evidence\M6\raw\` is git-ignored. Do not place client exports or full screenshots with identifiable figures in this repository. Summarise, anonymise, or reference the file path only.

## Pilot package (after M6 approval)

| Item | Purpose |
|---|---|
| `Sandwich` app (zipped, with `requirements.txt`) | What the owner runs |
| `How_to_Export_Guide.pdf` | How to produce the CSV |
| `README_Pilot.md` | Ten-minute setup and first-run steps |
| Anonymised demo dataset | Safe screenshots and training |
| Feedback form | Five questions, two weeks after first use |

## Definition of done

A milestone is done when:

1. Every KPI in the PRD section for that milestone passes.
2. Evidence is saved above.
3. No client data entered the repository.
4. The next agent can reproduce the result from a clean checkout.
