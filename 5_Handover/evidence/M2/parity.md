# M2 Parity — 39 measures

All 39 measures implemented in `1_Scripts/metrics.py`. Headline comparison vs `0_Inputs/golden_2024.json`:

| Measure | Computed | Golden | Match |
|---|---|---|---|
| Revenue | 99142030.0 | 99142030.0 | yes |
| Receipts | 9267 | 9267 | yes |
| Trading Days | 353 | 353 | yes |
| Units Sold | 46617.0 | 46617.0 | yes |
| Menu Income | 95398050.0 | 95398050.0 | yes |
| Menu Units | 36631.0 | 36631.0 | yes |
| Menu Dishes | 181 | 181 | yes |
| OPEX | 12440000.0 | 12440000.0 | yes |
| Cost Coverage % | 0.0 | 0.0 | yes |
| Gross Profit | None (gated) | blank | yes |
| Net Profit | None (gated) | blank | yes |
| Top Dish | Fisherman Soup | Fisherman Soup | yes |
| Best Weekday | Saturday | Saturday | yes |
| Peak Hour | 8pm | 20:00 | yes (same hour) |

Gate parity (KPI 2.4): with zero costs, coverage 0%, Gross and Net return None. ✓
OPEX parity (KPI 2.5): ₦12,440,000 exactly. ✓
