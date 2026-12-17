# 01 — Dependency & Deployment Fixes

## Status: FIXED AND TESTED (clean-env verified)

## Root causes

1. `backend/requirements.txt` contained only web deps; all ML runtime deps
   (numpy, pandas, scipy, scikit-learn, joblib, pillow, tensorflow) lived in
   `requirements-local.txt`, which no production build installed.
   `ml_service.py` imports numpy at module load and `create_app()` imports the
   ml blueprint → **ImportError at startup** (crash-loop, not 503).
2. `ml_service.py` built `MobileNetV3Small(weights="imagenet")` at inference
   time → runtime download from keras CDN; the committed `.keras` artifact
   was not on the inference path.
3. Four conflicting deployment definitions: `render.yaml`, `vercel.json` +
   `api/index.py` (with `db.create_all()` at import — violates Alembic-only),
   `.github/workflows/deploy.yml` (AWS EC2 referencing nonexistent
   `./flask_api`), `docker-compose.yml`.

## Changes

| File | Change |
|---|---|
| `backend/requirements-inference.txt` | NEW — pinned inference deps: numpy 1.26.4, pandas 2.3.3, scipy 1.13.1, scikit-learn 1.6.1, joblib 1.5.3, pillow 11.3.0, tensorflow 2.16.2 (matches verified training env; py3.9/3.11 compatible) |
| `render.yaml` | buildCommand installs both requirements files; migrations moved to startCommand (`flask db upgrade && gunicorn`) because Render build-time env may lack DATABASE_URL |
| `backend/Dockerfile` | rewritten: py3.11-slim, repo-root build context, copies `ml/artifacts` → `/app/ml_artifacts`, sets `ML_ARTIFACTS_DIR`, gunicorn on :8000, 2 workers (TF memory) |
| `backend/app/services/ml_service.py` | backbone loads packaged weights `ml/artifacts/plant_disease/backbone/mobilenet_v3_small_imagenet.h5` via `weights=<path>`; `ModelUnavailable` if missing — no network fetch |
| `vercel.json`, `api/index.py`, `.github/workflows/deploy.yml` | DELETED (obsolete targets) |
| `docker-compose.yml` | api build context → repo root + `backend/Dockerfile`; prometheus target fixed `api:5000`→`api:8000`; optional mosquitto/mqtt-worker stack added (commented) |
| `prometheus.yml` | scrape target `api:8000` |
| `backend/nginx/nginx.conf` | `/health` now proxies to Flask `/health` instead of static `return 200 'OK'` |

## Verification evidence

- Clean venv (`python3.11 -m venv`, ONLY requirements.txt +
  requirements-inference.txt + pytest): install succeeded — flask 3.0.0,
  tensorflow 2.16.2, keras 3.16.0, numpy 1.26.4, pandas 2.3.3,
  scikit-learn 1.6.1, pillow 11.3.0, joblib 1.5.3.
- `create_app()` boots in 21.7s (first-call TF import); `/health` → 200
  `{"ai":"integrated","db":"connected"}`; `/ready` → 200.
- Yield inference: real prediction returned (Rice/Karnataka/Kharif/2021 →
  2.07 dataset units).
- Disease inference: real PlantVillage image → `Strawberry___healthy`
  conf 0.9999; backbone loaded from local `.h5`, zero network fetch.
- Missing-artifact path: `ModelUnavailable` → 503 (unit-tested in
  test_ml_api.py).

## Not done / notes

- Docker image build not executed locally (no Docker daemon verified);
  CI `docker-build` job covers it.
- Render free plan: single worker, cold starts load TF (~2 min first
  inference). Acceptable for controlled deployment; document cold-start
  behavior to users.
