# 01 — Crop Yield Cleaning Report

**Input:** `datasets/raw/crop_yield/crop_yield.csv`
**Output:** `datasets/processed/crop_yield/crop_yield_cleaned.csv`
**Script:** `scripts/clean_crop_yield.py` (re-runnable, deterministic)

## Counts

- Original records: **19,689**
- Final records: **19,689**
- Rows removed: **0**

## Missing values

- Raw file: **0 missing values in every column** (verified). Nothing imputed.

## Duplicates

- Exact duplicate rows: 0; business-key (`Crop,Crop_Year,Season,State`) duplicates: 0 — none removed.

## Invalid values

- Negative quantities: {'Area': 0, 'Production': 0, 'Annual_Rainfall': 0, 'Fertilizer': 0, 'Pesticide': 0, 'Yield': 0}
- Zero Production: 112; Zero Yield: 112; Area<=0: 0; out-of-range years: 0
- No impossible records found → nothing removed on validity grounds.

## Outliers

- Yield outliers flagged (per-crop IQR, 3× fence): **241** rows retained and marked `is_yield_outlier` — agricultural extremes (e.g., coconut, sugarcane) may be legitimate; domain review deferred to modeling phase.

## Transformations applied

- Stripped whitespace in ['Crop', 'Season', 'State']: 19689 rows (no rows removed).
- No exact or business-key duplicates found — nothing removed.
- No impossible values found (all quantities >= 0, Area > 0).
- Kept 116 rows with Production==0/Yield==0 as legitimate crop-failure observations; flagged via is_zero_yield for modeling review.
- Flagged 241 Yield outliers (per-crop IQR, 3x fence) via is_yield_outlier — retained pending domain review; not deleted.
- Added yield_calc = Production/Area and yield_rel_diff for unit-consistency analysis. NOTE: Production and Area are mechanically related to Yield and must NOT be used as predictors of Yield (leakage).

## Whitespace variants found (raw)

- `Crop`: ["'Coconut '"]
- `Season`: ["'Autumn     '", "'Kharif     '", "'Rabi       '", "'Summer     '", "'Whole Year '", "'Winter     '"]
- `State`: none

## Rows excluded and reasons

- None excluded for invalidity (dataset had no negative/impossible values).
- Zero-production rows kept deliberately (documented above).

*End of cleaning report.*