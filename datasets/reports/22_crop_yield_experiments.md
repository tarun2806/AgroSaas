# 22 — Crop Yield Prediction: Experiments

**Date:** 2026-12-16 · **Module:** `ml/crop_yield/` · **Data:** frozen Mode-A pre-season forecast

## Setup

- Target: `Yield` (quintals/hectare per source dataset documentation).
- Approved features: `Crop`, `State`, `Season`, `Crop_Year`, `yield_lag1`,
  `rainfall_lag1`, `fertilizer_lag1`, `pesticide_lag1`.
- Forbidden (leakage/post-planting): `Production`, `Area`, `yield_calc`,
  same-season `Annual_Rainfall`, `Fertilizer`, `Pesticide` — never used.
- Split (frozen): train 1997–2012 (11,839) · val 2013–2016 (3,776) · test 2017–2020 (3,026).
- Preprocessing: `ColumnTransformer` — OneHotEncoder(handle_unknown=ignore) for
  categoricals; `SimpleImputer(median, add_indicator=True)` + `StandardScaler` for
  numerics. **Fit on train only** for experiments; final model refit on train+val.
- Seed 42. Hardware: Intel i9-9880H CPU, 16 GB RAM.

## Missing lagged features — strategy comparison

Lag coverage is 91.5% (first season per State×Crop×Season has no history).
Two strategies compared on validation:

| Strategy | Description |
|---|---|
| `with_lags_imputed` | All 8 features; median imputation + missingness indicators (fit on train) |
| `no_lags_baseline` | Only Crop/State/Season/Crop_Year — no lag features at all |

Row deletion was rejected: it would remove ~8.5% of data concentrated in
first-observed years and bias the temporal split.

## Results (validation, 2013–2016)

| Strategy | Model | Val RMSE | Val MAE | Val R² |
|---|---|---|---|---|
| with_lags | **GradientBoosting** | **245.6** | **13.87** | **0.941** |
| with_lags | Linear | 287.7 | 30.76 | 0.918 |
| with_lags | RandomForest | 292.2 | 17.21 | 0.916 |
| no_lags | GradientBoosting | 297.0 | 18.68 | 0.913 |
| with_lags | DecisionTree | 303.2 | 19.54 | 0.909 |
| no_lags | RandomForest | 370.4 | 21.42 | 0.865 |
| no_lags | DecisionTree | 383.8 | 27.19 | 0.855 |
| no_lags | Linear | 440.2 | 68.61 | 0.809 |
| both | Dummy(mean) | 1006.9 | 166.65 | ~0.000 |

**Conclusion:** lagged features improve every model (GBR RMSE 297→246, R² 0.913→0.941).
Median-impute + indicator strategy retained — no evidence row deletion is needed.

## Selected model

`with_lags_imputed` + **GradientBoostingRegressor** (n_estimators=300, lr=0.05,
max_depth=4, subsample=0.8) — best validation RMSE/MAE/R². Refit on train+val
(15,615 rows), evaluated once on untouched test.

Artifacts: `ml/artifacts/crop_yield/` · Experiments: `ml/crop_yield/experiments/`
