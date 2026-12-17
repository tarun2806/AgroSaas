# 27 — Phase 4A Pre-Integration Audit

**Date:** 2026-12-17 · **Verdict: PROCEED — artifacts and inference contracts valid.**

## 1. Backend inspection

Flask app (`backend/app/`): JWT auth (`/api/auth/login|register`), marshmallow
schemas, SQLAlchemy models (`PredictionHistory` exists for both prediction types),
blueprints: yield, pest, sensors, history, home. SQLite fallback DB in
`backend/instance/agro_db.sqlite`. `MAX_CONTENT_LENGTH` = 16 MB already set.

**Fake paths found (to be bypassed, not reused):**
- `api/yield_bp.py` — `USE_MOCK` forced on RENDER/VERCEL; random-mock branch;
  hardcoded `3.14` fallback response; calls `.predict()` on raw dict (broken).
- `api/pest.py` — random-class mock; `index % 5` class guessing; random fallback.
- These legacy blueprints remain for compatibility but the frontend will use
  the new `/api/ml/*` endpoints only.

## 2. Frontend inspection

Single-page `templates/v2/dashboard.html` + `login.html` (Tailwind/Chart.js).
- `handlePredict()` = `setTimeout` → hardcoded "ESTIMATED: 5.4 T/Ha". FAKE.
- Pest upload posts to `/api/pest/detect` **without JWT**; has a fake
  "Stem Borer (Fallback)" error path.
- `login.html` submit = `setTimeout` redirect — **login never calls the API**,
  no token is ever stored. Real `/api/auth/login` exists and issues JWTs.

## 3. ML artifact verification (clean-process checks)

- `ml/artifacts/crop_yield/yield_with_lags_imputed_gradient_boosting.joblib`
  loads; bundle = {pipeline, features, strategy}. Feature order:
  Crop, State, Season, Crop_Year, yield_lag1, rainfall_lag1, fertilizer_lag1,
  pesticide_lag1 — matches Phase-3 approved set. Preprocessor exposes
  categories: 49 crops, 30 states, 6 seasons (Autumn/Kharif/Rabi/Summer/
  Whole Year/Winter) — used for server-side input validation.
- `ml/artifacts/plant_disease/disease_head.joblib` (StandardScaler+LogReg) +
  `features/class_index.json` (38 classes) + MobileNetV3Small ImageNet
  backbone via `tf.keras.applications` — full pipeline verified live in
  Phase 3 (`predict` returned correct class @ 80.8%).
- Registry: `ml/artifacts/registry/{crop_yield,plant_disease}.json` v1 each.

## 4. Special investigation — val RMSE 246 vs test MAE 8.7 / R² 0.985

**Explainable — three compounding factors, no metric bug:**

1. **Different models**: val metrics come from the train-only model used for
   selection; test metrics come from the same recipe **refit on train+val**
   (+25% data) — strictly better model on test.
2. **Heavy-tailed errors**: Yield std ≈ 875–1007 across ALL partitions
   (Coconut ~thousands, Whole-Year aggregates). RMSE is tail-dominated;
   median AE is 0.44–0.49 in both. A handful of Coconut/Whole-Year misses
   inflate val RMSE (val has 37 Coconut rows vs 25 in test, and unlucky
   tail draws).
3. **Selection asymmetry**: model was *chosen* to minimize val RMSE, so val
   is the harder comparison; test was never used for selection.

Partition target stats (verified): train mean 82.3/std 873.6 ·
val 95.0/1007.0 · test 79.3/875.2 — distributions comparable; the gap is
model refit + tail variance, not leakage or unit error.

## 5. Yield unit status

**UNRESOLVED (carried from report 09).** Kaggle column docs define Area=ha,
Production=metric tons, Yield="production per unit area" but the absolute
unit cannot be confirmed from the file. Phase-3 metadata's
"quintals per hectare" is a *source-dataset claim*, not independently
verified → API will return `unit: null` + explicit `unit_note` instead of
asserting a unit. (Report 23's phrasing is hereby corrected.)

## 6. Contract decisions

- New blueprint `api/ml.py`: `POST /api/ml/crop-yield/predict`,
  `POST /api/ml/plant-disease/predict`, `GET /api/ml/crop-yield/options`.
  All `jwt_required`. Same-season rainfall/fertilizer/pesticide inputs are
  **rejected** (they are post-planting totals, not features).
- Disease inference reuses exact Phase-3 preprocessing:
  RGB → resize 160 → [-1,1] → MobileNetV3Small GAP(576) → joblib head.
- No mock/random/hardcoded predictions anywhere in the new path; inference
  failures return HTTP 500 with logged error, never fabricated values.
