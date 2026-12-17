# 23 — Crop Yield Prediction: Final Evaluation

**Date:** 2026-12-16 · **Model:** GradientBoostingRegressor on train+val, tested once on 2017–2020

## Test metrics (n=3,026, untouched)

| Metric | Value |
|---|---|
| MAE | **8.72** quintal/ha |
| RMSE | 107.11 |
| R² | **0.985** |
| Median AE | 0.44 |
| Mean error (bias) | +1.09 |

Diagnostics: `ml/artifacts/crop_yield/test_diagnostics.png`
(actual-vs-predicted, residual histogram, residuals-vs-actual).

## Error analysis (`error_analysis.csv`, `worst_crops.csv`)

**By year:** 2017 MAE 8.9 · 2018 MAE 10.3 · 2019 MAE 7.2 · 2020 MAE 0.6 (n=31 only).
Performance is stable across test years; no degradation trend.

**By season:** Kharif MAE 1.38 (n=1,274), Rabi 0.74 (n=943), Summer 0.67,
Autumn 0.46, Winter 0.63 — but **"Whole Year" MAE 53.5 (n=443)** dominates total
error. Whole-year aggregates mix seasons and are intrinsically harder; they
inflate aggregate RMSE while per-season errors are small.

**Worst crops (MAE, n≥25):**

| Crop | n | MAE | Bias |
|---|---|---|---|
| Coconut | 25 | **911.3** | +165.2 |
| Onion | 82 | 11.5 | −6.6 |
| Banana | 35 | 7.2 | −3.5 |
| Sugarcane | 79 | 6.0 | −2.4 |
| Tapioca | 33 | 2.8 | −2.5 |

**Worst states:** Goa (n=33, MAE 72.1), Puducherry (n=117, MAE 41.9, bias +26.9),
Assam (n=99, MAE 30.1, bias −29.4) — small-n regions with atypical yield scales.

## Honest limitations

1. **Coconut dominates error**: its yield is reported in nuts/ha (different unit
   semantics than quintal/ha) — a source-data unit inconsistency flagged in
   report 09, not a model defect. Excluding/transforming it is a documented
   future option; it was kept per freeze decisions.
2. **Heavy-tailed residuals**: median AE 0.44 vs MAE 8.7 → a small number of
   large misses (Whole Year season, coconut, small states) drive MAE/RMSE.
3. **State-level aggregation**: predictions are state×crop×season averages,
   not farm-level forecasts — fine for portfolio demo, not agronomic advice.
4. **Lag coverage 91.5%**: rows without history rely on median imputation +
   indicators; first-year predictions are necessarily weaker.
5. **Test years (2017–2020) may share regime with train+val** — temporal split
   is honest but real-world drift beyond 2020 is untested.

## Artifacts

- `ml/artifacts/crop_yield/yield_with_lags_imputed_gradient_boosting.joblib`
- `model_metadata.json`, `test_metrics.json`, `feature_names.json`,
  `error_analysis.csv`, `worst_crops.csv`, `test_diagnostics.png`
- Registry: `ml/artifacts/registry/crop_yield.json` (v1)
- Inference: `python -m ml.crop_yield.predict`
