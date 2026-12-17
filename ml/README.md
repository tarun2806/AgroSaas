# ml/ — Model Training Modules

Two independent modules trained on the frozen Phase-2 datasets.

## Layout

- `common/` — metrics, seeding/env capture, local JSON model registry.
- `crop_yield/` — pre-season yield regression (scikit-learn pipeline).
  - `config.py` approved feature set; `dataset.py` frozen CSV loader;
    `preprocessing.py` train-only ColumnTransformer;
    `train.py` experiments + final fit; `evaluate.py` test diagnostics;
    `predict.py` inference helper.
- `plant_disease/` — PlantVillage 38-class classifier (TF 2.16).
  - `dataset.py` manifest-driven `tf.data` pipelines (lazy decode);
    `models.py` MobileNetV3Small transfer learning; `train.py` head-then-
    fine-tune with early stopping; `evaluate.py` metrics/confusion matrix;
    `predict.py` inference helper.
- `artifacts/` — saved models, metrics, plots, registry, training logs.
- `tests/` — pytest suite (`python -m pytest ml/tests`).

## Reproduce

```bash
# yield (minutes)
python -m ml.crop_yield.train      # experiments + final fit + test eval
python -m ml.crop_yield.evaluate   # diagnostics + error analysis
python -m ml.crop_yield.predict    # example inference

# disease (hours on CPU)
python -m ml.plant_disease.train   # head-only then fine-tune
python -m ml.plant_disease.evaluate val   # validation metrics
python -m ml.plant_disease.evaluate test  # final test eval (run ONCE)
python -m ml.plant_disease.predict /path/to/image.jpg
```

Environment: Python 3.9 venv (`venv_agro`), sklearn 1.6.1, TF 2.16.2 CPU.
Seed 42 everywhere. See `ml/requirements-ml.txt`.

## Backend inference API (Phase 4)

The trained artifacts are served by the Flask backend via
`backend/app/services/ml_service.py` (lazy singletons, no mock fallbacks) and
`backend/app/api/ml.py`. All endpoints require a JWT (`Authorization: Bearer`).

- `GET  /api/ml/crop-yield/options` — supported crops/states/seasons from the
  fitted preprocessor.
- `POST /api/ml/crop-yield/predict` — pre-season forecast. Body:
  `{crop, state, season, crop_year, yield_lag1?, rainfall_lag1?, fertilizer_lag1?, pesticide_lag1?}`.
  Same-season rainfall/fertilizer/pesticide totals and derived fields are
  rejected. Missing lags are handled by the training-fitted imputation.
  Response includes `predicted_yield`, `model_name`, `model_version`,
  `prediction_mode`, `timestamp`, `limitations`, and `unit_note`
  (dataset unit unresolved — treat values as relative).
- `POST /api/ml/plant-disease/predict` — multipart `image` field
  (jpg/jpeg/png/webp, <=8 MB, corruption-checked). Runs the full Phase-3
  pipeline: RGB -> 160x160 -> [-1,1] -> MobileNetV3Small GAP(576) ->
  LogisticRegression head. Response: `predicted_class`, `plant`, `disease`,
  `status`, `confidence`, `top_k`, `model_version`, `limitations`.

Rate limit: 30 requests/minute per user per endpoint family (in-memory).
Tests: `backend/tests/test_ml_api.py` (15 tests) and `ml/tests` (6 tests).
