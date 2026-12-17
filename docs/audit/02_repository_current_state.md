# 02 — Repository Current State

**Audit date:** 2026-12-17 · **Branch:** `main` · **HEAD:** `c719e29` · **Working tree:** heavily modified + untracked (preserved, not committed)

## Git state

- **Modified (tracked):** `backend/app/__init__.py`, `api/auth.py`, `api/history.py`, `api/sensors.py`, `config.py`, `models.py`, `schemas.py`, `services/mqtt_service.py`, `templates/v2/{dashboard,login}.html`, `utils/weather.py`, `.gitignore`.
- **Deleted (tracked):** `backend/app/api/pest.py`, `backend/app/api/yield_bp.py` — the fake/mock prediction endpoints are gone (verified by test `test_legacy_fake_endpoints_removed`).
- **Untracked (new, substantial):** `backend/app/api/{farms,ml,weather}.py`, `backend/app/services/ml_service.py`, `backend/app/utils/ratelimit.py`, `backend/tests/` (3 files, 56 tests), 4 new Alembic migrations, `ml/` (full training pipeline + artifacts), `datasets/` (processed data, manifests, 50 reports), `notebooks/` (7), `scripts/` (12), `docs/MASTER_AIML_REBUILD_PLAN.md`, `requirements-data.txt`.
- **Everything from the rebuild is uncommitted.** A deploy built from `origin/main` would contain none of the working ML/backend code.

## Module inventory (verified against code)

### Backend (`backend/`)
| Module | Files | State |
|---|---|---|
| App factory | `app/__init__.py` | 7 blueprints; `/health` (truthful `ai: integrated|unavailable`, db, cache); `/metrics` (prometheus default only); security headers; request logging; global exception handler leaks `str(e)` when `app.debug` |
| Config | `app/config.py` | Secrets fail-fast ≥32 chars in prod; random dev secrets; SQLite default `/tmp/agro_db.sqlite` (≠ `instance/agro_db.sqlite` actually present — two DBs possible) |
| Models | `app/models.py` | User, Farm, CropRecord, Sensor (registry+token hash), SensorData (dedupe constraint), PredictionHistory. **No** role/admin field, no weather tables, no model-version tables, no disease-result table |
| Auth API | `api/auth.py` | register/login/me; pbkdf2:sha256; in-memory per-IP throttles (10 login/5min, 5 reg/hr); **no logout, no password change, no refresh, no roles** |
| Farms API | `api/farms.py` (new) | Full ownership-scoped CRUD + nested crop create/list; delete cascades manually |
| ML API | `api/ml.py` (new) | `GET /api/ml/crop-yield/options`, `POST /crop-yield/predict`, `POST /plant-disease/predict`; JWT + per-user rate limit; leakage-field rejection; history writes |
| Weather API | `api/weather.py` (new) | `/current`, `/forecast` — real OpenWeather only, honest 503, `available` flag |
| Sensors API | `api/sensors.py` | Registry CRUD + token-once registration; ingest with range validation, message_id dedupe, latest/history reads; ownership enforced |
| History API | `api/history.py` | User-scoped, limit 200, no pagination/type filter |
| ML service | `services/ml_service.py` | Lazy singletons; yield = joblib sklearn pipeline; disease = MobileNetV3Small backbone (ImageNet weights downloaded at runtime) + joblib logreg head; `ModelUnavailable` → 503, no mocks |
| MQTT service | `services/mqtt_service.py` | Topic `agro/sensors/<device_id>`; per-device pbkdf2 token auth; range/timestamp validation; per-sensor dedupe; anomaly logging only |
| Weather service | `utils/weather.py` | OWM current+forecast, Redis→memory cache, never fabricates (503/unavailable) |
| MLOps util | `utils/mlops.py` | **Dead mock code** — `log_prediction`/`detect_drift` are stubs; not imported anywhere |
| Legacy AI dir | `app/ai/` | `crop_yield_pipeline.pkl` (synthetic-data model), `pest_detection_model.h5` (148 MB, unknown provenance), old training scripts — quarantined legacy, unreferenced by live code |
| Migrations | `migrations/versions/` ×4 | Linear chain verified on PG15 (report 46/47); `db.create_all()` used only in tests and `api/index.py` |

### Frontend
- `templates/v2/login.html` — **real** `/api/auth/login` POST, stores JWT in `localStorage`, error states. `/register` link → **404 (no route exists)**.
- `templates/v2/dashboard.html` — single-page app, 4 views (Overview, Yield, "Pest Analysis" [actually disease], Sensors). Real API calls for: yield options/predict, disease predict, farms list, weather current, sensors latest. **Still hardcoded:** user "Tarun S", weather badge "Bengaluru: 28°C" (header), stat cards (4.8 T/Ha, 12% increase, LOW pest risk), main chart series, "Regional Insights" text. **Dead UI:** district select + "Total Area (Acres)" input are collected but never sent to the API; `pestInited` dead variable; nav label still "Pest Analysis" though the module is disease detection.
- **No** farm management UI, crop management UI, history UI, register page, admin UI, sensor-registration UI, weather forecast UI, recommendations UI, logout.

### ML (`ml/`)
- `crop_yield/`: frozen CSV (`datasets/processed/crop_yield/crop_yield_frozen.csv`), temporal split train 1997–2012 / val 2013–2016 / test 2017–2020, leakage-safe features (Crop, State, Season, Crop_Year + lag1 features), OneHot+impute+scale pipeline, 5 models × 2 strategies experiment, GradientBoosting selected. Test R²=0.985, MAE=8.72 — with documented caveats (unit ambiguity, Coconut outlier, state-level not farm-level).
- `plant_disease/`: PlantVillage-derived 54,305 images / 38 classes, group-constrained 70/15/15 split, MobileNetV3Small frozen backbone + GAP + LogisticRegression head (end-to-end fine-tune plateaued ~32%, documented). Test acc 0.848, macro-F1 0.806, evaluated once. `features/*.npy` cached.
- `common/`: metrics, reproducibility env capture, **JSON-file model registry** (not the DB registry the plan specified).
- `artifacts/`: models + metrics + registry JSONs. All untracked.

### Datasets (`datasets/`, `dataset/`)
- `dataset/` (2.3 GB, gitignored): raw PlantVillage images + `crop_yield.csv` (19,689 rows).
- `datasets/raw|extracted/` gitignored; `datasets/processed/` + `datasets/metadata/` + `datasets/reports/` untracked but present. 50 numbered reports covering inventory→cleaning→EDA→mining→duplicate/near-dup audits→licence audit→split freeze→experiments→eval→backend/PG/weather-IoT audits→readiness.
- Split manifests frozen (`metadata/splits/*.csv`). No `dataset_card.md` files per se; licence audit is report 16.

### IoT (`iot/esp32/main.ino`)
- **Stale relative to the new contract**: publishes to `farm/sensors/data` (old topic), no `token`/`device_id`/`message_id`, hardcoded `humidity=65.0`, `ph_level=6.5`, `farm_id="FARM-001"`. Would be **rejected** by current `mqtt_service.handle_message` (bad topic, missing token).

### Infra / deploy
- `render.yaml` — Render web + free PG; `flask db upgrade` in build; **but `requirements.txt` lacks joblib/pandas/sklearn/tensorflow → every `/api/ml/*` endpoint returns 503 on Render**, and `ml/` artifacts aren't in git anyway.
- `docker-compose.yml` — api (no port mapping), redis, prometheus (**scrapes `api:5000`, app is on 8000 — wrong**), nginx (certs dir missing → fails; `/health` returns static OK bypassing Flask), postgres. No MQTT broker service.
- `api/index.py` + `vercel.json` — **still present** despite owner decision #1 to remove Vercel; `db.create_all()` at import remains a hazard.
- `.github/workflows/deploy.yml` — still broken (`./flask_api` doesn't exist, fake ECR URI `1234567890...`, SSH to EC2). No CI test/lint workflow exists.
- `backend/Dockerfile` — python:3.11-slim + gunicorn :8000; installs `requirements.txt` only (no ML deps → ML endpoints dead in image too).
- `prometheus.yml` — default process metrics only; no `agro_*`/`ml_*` custom metrics anywhere.
- `backend/instance/agro_db.sqlite`, `backend/logs/` — local artifacts present.

## Dead / duplicate / inconsistent findings

1. `utils/mlops.py` — mock MLOps, unimported, contradicts "no mock" rule; should be deleted.
2. `backend/app/ai/` — legacy synthetic-data model + unknown-provenance h5; unreferenced but still shipped in repo.
3. `api/` + `vercel.json` — contradicts owner decision; `db.create_all()` import side-effect.
4. `.github/workflows/deploy.yml` — builds nonexistent path; no test CI.
5. Root `requirements.txt` = exact duplicate of `backend/requirements.txt`.
6. Yield form's district & area inputs unused; `pestInited` dead code; "Pest Analysis" label stale.
7. Docs drift persists: README claims port 5000 (actual 5001), "Bi-Lingual" (no i18n code found), Project_Report describes RandomForest pest model (replaced), SaaS_Architecture describes FastAPI/K8s (never existed), MLOps guide claims `ml_*` metrics (don't exist — only default prometheus_client metrics).
8. Two SQLite DB paths (`/tmp/agro_db.sqlite` default vs `instance/agro_db.sqlite` present).
9. In-memory rate limiters ×2 implementations (`auth.py` deque, `ratelimit.py` class, `ml.py` dict) — triplicated.
