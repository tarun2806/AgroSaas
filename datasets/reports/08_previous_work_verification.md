# 08 — Previous Work Verification

Independent re-verification of all Phase-1 data-prep outputs. Statistics recomputed from raw files; nothing trusted blindly.

## Result: 25/25 checks verified

| Area | Claim | Verified value | OK | Note |
|---|---|---|---|---|
| crop_yield raw | 19,689 rows | `True` | YES | actual=19689 |
| crop_yield raw | 10 columns | `True` | YES |  |
| crop_yield raw | 0 missing | `0` | YES |  |
| crop_yield raw | 0 exact dupes | `0` | YES |  |
| crop_yield raw | years 1997-2020 | `True` | YES |  |
| crop_yield raw | 30 states | `True` | YES |  |
| crop_yield raw | 55 crops | `True` | YES |  |
| crop_yield raw | checksum unchanged | `True` | YES | recorded=ab9bc356b1f8 now=ab9bc356b1f8 |
| crop_yield cleaned | 19,689 rows | `True` | YES |  |
| crop_yield cleaned | extra flag columns present | `True` | YES |  |
| metadata | profile rows match | `True` | YES |  |
| plant_disease | 54,305 inventoried | `True` | YES |  |
| plant_disease | 38 classes | `True` | YES |  |
| plant_disease | all valid | `True` | YES |  |
| plant_disease | metadata n_valid consistent | `True` | YES |  |
| plant_disease | class dist rows == classes | `True` | YES |  |
| plant_disease | dist pct sums ~100 | `True` | YES |  |
| plant_disease | 21 dup groups | `True` | YES |  |
| plant_disease | all dups 2 copies same class | `True` | YES |  |
| plant_disease | folder count spot-check (Apple___Apple_scab) | `True` | YES |  |
| reports | 00-07 reports exist | `True` | YES |  |
| notebooks | 7 valid .ipynb | `True` | YES |  |
| scripts | all scripts present | `all present` | YES | [] |
| git | no raw dataset files tracked | `none tracked` | YES |  |
| validation | 23/23 checks passed previously | `True` | YES |  |

## Discrepancies / notes

- None. All previously reported headline statistics reproduce exactly.

## Reproducibility

- Scripts are deterministic (fixed seeds, no randomness in cleaning/validation).
- `scripts/validate_datasets.py` can be re-run anytime; expects 23/23.
- Raw `dataset/` is git-ignored (verified via `git check-ignore`); processed CSVs and reports are derived artifacts safe to commit.
