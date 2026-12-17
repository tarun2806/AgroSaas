# Report 28 — Phase 4B/4C/4D: Backend Model Service & Inference APIs

Date: 2026-12-17 · Status: COMPLETE · Models: crop_yield v1, plant_disease v1 (Phase-3 artifacts, unchanged)

## Files added/changed

| File | Change |
|---|---|
| `backend/app/services/ml_service.py` | NEW — lazy singletons, inference only |
| `backend/app/api/ml.py` | NEW — blueprint `ml_bp`, 3 endpoints |
| `backend/app/__init__.py` | register `ml_bp` at `/api/ml` |
| `backend/app/templates/v2/dashboard.html` | real API calls (see report 29) |
| `backend/app/templates/v2/login.html` | real `/api/auth/login` (see report 29) |
| `backend/tests/test_ml_api.py` | NEW — 15 integration tests |

No model was retrained; no frozen dataset or manifest touched; no existing blueprint removed.

## Service layer (`ml_service.py`)

- **Lazy singletons** behind a `threading.Lock`: yield `joblib` bundle and disease
  (MobileNetV3Small backbone + LogisticRegression head) load once on first request,
  not per request.
- `ModelUnavailable` raised when artifacts are missing — the API maps it to HTTP 503.
  **There is no random/mock/hardcoded fallback anywhere in the path.**
- Disease pipeline replicates `ml/plant_disease/predict.py` exactly:
  bytes → PIL verify/convert RGB → JPEG q95 → `decode_jpeg` → float32 → resize 160×160
  → `[-1,1]` → frozen backbone (`training=False`) → GAP(576) → logreg head →
  class probabilities. One deliberate difference: input is re-encoded to JPEG via PIL
  first so PNG/WebP uploads work; JPEG inputs are effectively unchanged.
- Artifact locations come from `ML_ARTIFACTS_DIR` env var (defaults to
  `ml/artifacts/`); internal paths are never exposed in API responses.

## Endpoints (all `@jwt_required`)

### `GET /api/ml/crop-yield/options`
Returns `{"supported": {"crops": [...49], "states": [...30], "seasons": [...6]}, "model": ...}`
— categories read from the fitted sklearn `ColumnTransformer`, i.e. exactly what the
model accepts.

### `POST /api/ml/crop-yield/predict`
Body (JSON):
```json
{
  "crop": "Rice", "state": "Karnataka", "season": "Kharif",
  "crop_year": 2021,
  "yield_lag1": 2.1, "rainfall_lag1": 900, "fertilizer_lag1": 120, "pesticide_lag1": 3
}
```
- `crop_year` accepts `crop_year` or `year`.
- Lag fields are optional; missing/empty → NaN → the **training-fitted imputer +
  missingness indicators** inside the saved pipeline handle them (approved Phase-3
  strategy `with_lags_imputed`). Negative or non-numeric lags → 400.
- **Forbidden fields rejected (400):** `Annual_Rainfall`, `rainfall`, `Fertilizer`,
  `fertilizer`, `Pesticide`, `pesticide`, `Production`, `production`, `Area`, `area`,
  `yield_calc` — same-season totals and derived fields can never reach the model.
- Validation: crop/state/season must be in the supported lists; year 1990–2030.
- Response: `predicted_yield` (rounded 4dp), `unit: null` + `unit_note` (dataset unit
  unresolved per report 09 — **no invented unit**), crop/state/season/year echo,
  `model_name`, `model_version: "v1"`, `prediction_mode: "pre_season_forecast"`,
  UTC `timestamp`, `limitations[]`.
- Successful predictions are written to `PredictionHistory`
  (`prediction_type="yield"`, inputs + result; failures logged and rolled back,
  never break the response).

Verified live (Flask test client): Rice/Karnataka/Kharif/2021 → `predicted_yield 1.75`,
HTTP 200, with JWT; 401 without token; 400 on bad crop / forbidden field.

### `POST /api/ml/plant-disease/predict`
Multipart field `image` (required).
- Extension allow-list `.jpg .jpeg .png .webp`; ≤ 8 MB read cap (app cap 16 MB);
  empty/missing → 400; PIL `verify()` + `convert("RGB")` rejects corrupt files → 400
  **before** the model is loaded (fail-fast).
- Response: `predicted_class` (e.g. `Tomato___Late_blight`), `plant`, `disease`
  (`null` when healthy), `status` (`healthy`/`disease_detected`), `confidence`,
  `top_k` (5 classes), `model_name: plant_disease_mnv3small_logreg`,
  `model_version: "v1"`, `timestamp`, `confidence_note` (explicitly *not* a verified
  real-world probability), `limitations[]` (PlantVillage-domain caveat).
- History row `prediction_type="pest"` written best-effort.

Verified live: Tomato Late blight image → `Tomato___Late_blight`, confidence 0.815,
plant "Tomato", disease "Late blight", status `disease_detected`.

## Inference contracts (documented for consumers)

- Yield features, in order: `Crop, State, Season, Crop_Year, yield_lag1,
  rainfall_lag1, fertilizer_lag1, pesticide_lag1` — identical to training.
- Disease input: any RGB-decodable image; internally resized to 160×160, normalized
  `[-1,1]`; output class strings match `class_index.json` (38 classes).
- Both endpoints are synchronous; disease first-call latency includes one-time model
  load (~30–60 s on this CPU), subsequent calls are single-image inference.
