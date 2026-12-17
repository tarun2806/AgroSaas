# 03 — Crop Yield Data Mining Report

**Dataset:** `datasets/processed/crop_yield/crop_yield_cleaned.csv` (19,689 rows)

## Data mining findings (on cleaned data)

### Top/bottom crops by total production

| Crop | Total Production | Records | Mean Yield |
|---|---|---|---|
| Coconut | 308,751,970,278 | 172 | 1795069594.64 |
| Sugarcane | 7,236,536,755 | 605 | 11961217.78 |
| Rice | 2,229,301,180 | 1197 | 1862407.00 |
| Wheat | 1,810,754,504 | 545 | 3322485.33 |
| Potato | 629,688,035 | 628 | 1002687.95 |
| Cotton(lint) | 457,831,414 | 476 | 961830.70 |
| Maize | 410,911,181 | 975 | 421447.37 |
| Jute | 230,423,821 | 181 | 1273059.78 |
| Banana | 226,471,979 | 245 | 924375.42 |
| Soyabean | 191,659,664 | 349 | 549168.09 |

Bottom 5:

- Other Summer Pulses: 8,394
- Cardamom: 255,497
- Sannhamp: 419,887
- Cowpea(Lobia): 732,573
- Moth: 913,750

### State production ranking (top 10)

Kerala (129,700,649,853), Tamil Nadu (78,051,759,253), Karnataka (63,772,797,366), Andhra Pradesh (26,076,218,605), West Bengal (8,941,179,120), Uttar Pradesh (4,442,585,302), Assam (3,637,714,928), Goa (2,193,998,349), Maharashtra (1,878,564,915), Madhya Pradesh (834,490,323)

### Production by season

| Season | Total | Mean | Records |
|---|---|---|---|
| Autumn | 84,406,651 | 203881 | 414 |
| Kharif | 5,402,484,780 | 656279 | 8232 |
| Rabi | 2,837,368,229 | 494143 | 5742 |
| Summer | 243,731,156 | 203959 | 1195 |
| Whole Year | 314,452,748,974 | 84598533 | 3717 |
| Winter | 586,507,936 | 1507732 | 389 |

Annual production trend figure saved.

Rainfall-vs-yield scatter (state-year aggregates) saved.

Fertilizer/pesticide intensity vs yield saved.

## Feature engineering & selection assessment

| Candidate feature | Verdict | Reason |
|---|---|---|
| `Crop` | KEEP (categorical) | Primary driver of yield; encode with unknown-category handling. |
| `Season` | KEEP (categorical) | Real agronomic factor; standardized whitespace. |
| `State` | KEEP w/ caution | Proxy for climate/soil; high cardinality — target-encode inside CV folds only, or group by agro-climatic zone. |
| `Crop_Year` | KEEP as derived | Use as `year_index` + optional lag features; raw year leaks nothing but linear trend may dominate — evaluate both. |
| `Annual_Rainfall` | KEEP | Genuine weather predictor available at prediction time (or via weather service). |
| `Fertilizer`, `Pesticide` | REVIEW | Totals per state-crop-season, not per-hectare; confounded with `Area`. Normalize per hectare AND verify availability at prediction time — if a farmer can't know season-total fertilizer at sowing, it leaks future info. Recommend per-hectare versions + temporal availability check. |
| `Area` | EXCLUDE as yield predictor | Farm-scale variable; including it invites leakage and is not known to determine per-ha yield. May be used for a separate total-production model. |
| `Production` | EXCLUDE — LEAKAGE | Mechanically determines `Yield` (Yield ≈ Production/Area). Never a predictor of Yield. |
| `Yield` (target) | TARGET | ≈ Production/Area (median ratio 0.997); 20%+ mismatches flagged via `yield_rel_diff` — investigate unit inconsistencies before finalizing. |
| `yield_calc` | ANALYSIS ONLY | Derived check column; do not ship as feature (duplicates target info). |

### Leakage checklist

- `Production`, `Area`, `yield_calc` excluded from features — they construct the target.
- `Fertilizer`/`Pesticide` are *season totals* — using them to predict a season's yield may encode end-of-season information; decision deferred to temporal-availability review in Phase 3.
- State-level aggregates mean observations within a state-year are correlated — splits must be geographic/temporal, not random (see split strategy report).

### Yield unit consistency

- Rows where |Yield − Production/Area| > 20% of computed value: **2806** of 19,689 (14.3%).
- Median |relative difference|: 0.0505.
- Interpretation: `Yield` is essentially Production/Area for ~80% of rows; discrepancies likely reflect rounding or slightly different area bases. Recommend treating `Yield` as target but auditing the >20%-off rows before training.
