# AgroSaaS — AI/ML Agricultural Intelligence Platform

AgroSaaS is an open-source, AI/ML-focused agricultural intelligence web application built around two real, offline-packaged machine learning pipelines: **crop-yield prediction** and **plant-disease image classification**.

The application provides an interactive, responsive web interface (including mobile rear-camera capture), a Flask REST API, and a dedicated **Model Transparency** view exposing verified evaluation metrics, dataset splits, feature contracts, and known limitations.

---

## Features

- **Overview** — Project summary, dataset split snapshots, and live model availability cards backed by `/api/ml/models`.
- **Crop Yield Prediction** — Pre-season regression estimating yield for a state × crop × season × year using strictly lagged historical features (optional lags are median-imputed with indicators). Results are displayed in **dataset units** (not unverified physical conversions).
- **Plant Disease Classification** — Leaf image classification across **38** plant-disease classes using an offline MobileNetV3Small feature extractor + `E8` MLP head (`v2`), with smartphone EXIF orientation correction, mobile rear-camera capture (`capture="environment"`), gallery/drag-and-drop fallback, preview/retake, real upload progress (`XMLHttpRequest`), and cautious non-diagnostic result wording.
- **Model Transparency** — Live model cards read from committed evaluation artifacts, temporal split breakdown, audited Coconut outlier R² sensitivity chart, and toggleable Top-15 / Lowest-15 per-class F1 chart.

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Backend / API** | Python 3.11 (CI/Docker), Flask 3.0, Flask-SQLAlchemy, Flask-Migrate, Flask-JWT-Extended, Flask-CORS, Marshmallow, Gunicorn |
| **Database** | SQLAlchemy, SQLite (local/test), PostgreSQL (`psycopg[binary]` v3 in deployed environments) |
| **Machine Learning** | TensorFlow / Keras 2.16 (offline MobileNetV3Small backbone), scikit-learn 1.6, NumPy, Pandas, SciPy, joblib, Pillow |
| **Frontend** | Server-rendered Jinja2 template, Tailwind CSS, Chart.js 4, Font Awesome 6, vanilla JavaScript (zero build step) |
| **Monitoring & Deploy** | Prometheus client (`/metrics`), `/health`, `/ready`, Docker, Docker Compose, Nginx, Render, GitHub Actions CI |
| **Testing** | pytest (backend API, EXIF regression, contract checks, ML artifact & split integrity tests) |

---

## Machine Learning Models & Verified Metrics

### Active Production Models (`v2`)

| Model | Architecture & Features | Evaluation Metrics (Held-Out Test Split) | Key Limitations |
|---|---|---|---|
| **Crop Yield** (`v2`) | `ColumnTransformer` (`OneHotEncoder` + `SimpleImputer(median, add_indicator)` + `StandardScaler`) + `ExtraTreesRegressor(n_estimators=200, min_samples_leaf=3)` (8 inputs: `Crop`, `State`, `Season`, `Crop_Year`, `yield_lag1`, `rainfall_lag1`, `fertilizer_lag1`, `pesticide_lag1`) | **All (`n=3,026`, 2017–2020):** MAE `8.75`, RMSE `116.71`, R² `0.9822`, MedAE `0.169` · **Excl. 25 Coconut rows (`n=3,001`):** MAE **`0.947`**, RMSE `7.98`, R² **`0.7126`**, MedAE `0.166` | State-level historical estimates only. Approximately `14.3%` of source rows deviate `>20%` from `Production/Area`; physical units are not verified for every crop (especially Coconut). |
| **Plant Disease** (`v2`) | Frozen `MobileNetV3Small` (offline ImageNet `.h5`, `160×160`, `[-1, 1]`, GAP 576-d) + `StandardScaler` + `MLPClassifier((512, 256), alpha=1e-2, early_stopping=True)` across 38 classes | **Test (`n=8,131`, group-constrained):** Accuracy **`87.17%`**, Macro-F1 **`0.8307`**, Weighted-F1 **`0.8706`**, Macro Precision `0.8397`, Macro Recall `0.8256`, Top-3 **`97.12%`**, ECE `0.0577` | Trained on controlled PlantVillage images (`36.2:1` class imbalance); **no** independent real-world smartphone field dataset validated yet. Probabilities are uncalibrated and no OOD/non-plant rejection is implemented. |

*(Previous `v1` backups are preserved in `ml/artifacts/` and `ml/artifacts/registry/`: Crop Yield `GradientBoosting` — all test MAE `8.72`, RMSE `107.11`, R² `0.9850`, excl. Coconut MAE `1.20`, R² `0.6844`; Plant Disease `LogisticRegression(C=4.0)` — acc `84.80%`, macro-F1 `0.8058`, Top-3 `96.11%`.)*

### Dataset Provenance & Splits

- **Crop Yield**: *Agricultural Crop Yield in Indian States Dataset* (Kaggle, `akshatgupta7/crop-yield-in-indian-states-dataset`, **CC BY-SA 4.0**) — `18,641` cleaned rows (`49` crops, `30` states, `6` seasons). Temporal split: train `1997–2012` (`11,839`), val `2013–2016` (`3,776`), test `2017–2020` (`3,026`). Leakage checks verified `17,068/17,068` lag matches and `0` future/same-year lags.
- **Plant Disease**: *PlantVillage Dataset* (Mohanty et al., 2016) — `54,305` images across `38` classes (`train: 38,037`, `val: 8,137`, `test: 8,131`). Group-constrained split across `530` near-duplicate groups (`0` cross-partition groups). Raw datasets remain local and gitignored.

### Human-in-the-Loop Feedback Architecture

`POST /api/ml/feedback` provides an authenticated, **opt-in** feedback queue (`status="pending"`) for future offline review via `python -m ml.common.review_feedback`. It is disabled for anonymous public sessions, requires explicit `consent: true`, validates yield units and disease class labels, drops free-text notes (PII protection), enforces concurrency-safe database-level deduplication via a unique SHA-256 `dedupe_key` (`h9c0d1e2f3g4`), and **never** auto-retrains live models.

---

## Repository Structure

```text
AgroSaas/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── auth.py              # JWT authentication routes
│   │   │   ├── home.py              # Serves dashboard & session token
│   │   │   └── ml.py                # Crop-yield, plant-disease & model-card APIs
│   │   ├── services/
│   │   │   └── ml_service.py        # Offline ML loading, EXIF fix & inference
│   │   ├── templates/v2/
│   │   │   └── dashboard.html       # Responsive 4-section web & mobile UI
│   │   ├── config.py                # Environment & secret validation
│   │   ├── models.py                # SQLAlchemy models (User, ModelFeedback)
│   │   └── schemas.py               # Marshmallow validation schemas
│   ├── migrations/                  # Alembic database migrations (through h9c0d1e2f3g4)
│   ├── nginx/nginx.conf             # Reverse-proxy config (/metrics blocked)
│   ├── tests/                       # Backend, DB config & ML API tests
│   ├── Dockerfile                   # Python 3.11 + Gunicorn container
│   ├── requirements.txt             # Backend runtime dependencies
│   ├── requirements-inference.txt   # Pinned ML inference dependencies
│   ├── requirements-local.txt       # Local dev + plotting dependencies
│   └── run.py                       # Flask entry point
├── ml/
│   ├── common/                      # Metrics, registry, review_feedback & reproducibility helpers
│   ├── crop_yield/                  # Yield config, dataset, prep, train, eval, predict
│   ├── plant_disease/               # Disease config, dataset, feature model, eval, predict
│   ├── artifacts/                   # Production model bundles, backbone .h5 & metrics
│   ├── tests/                       # ML schema, split & artifact tests
│   └── requirements-ml.txt          # ML training dependencies
├── datasets/                        # Metadata, split manifests & audit reports
├── notebooks/                       # EDA & data preparation notebooks
├── scripts/                         # Dataset inspection, cleaning & validation scripts
├── .github/workflows/ci.yml         # CI: tests, migrations, Docker build, secret scan
├── .env.example                     # Environment variable template
├── docker-compose.yml               # API, PostgreSQL, Prometheus & Nginx stack
├── prometheus.yml                   # Prometheus scrape config
└── render.yaml                      # Render deployment blueprint
```

---

## Getting Started

### Prerequisites

- **Python 3.11** (recommended; matches Docker & CI)
- **Git**
- Optional: **Docker & Docker Compose**, **PostgreSQL 15**

### 1. Clone the repository

```bash
git clone https://github.com/tarun2806/AgroSaas.git
cd AgroSaas
```

### 2. Create a virtual environment & install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\Activate.ps1     # Windows PowerShell

python -m pip install --upgrade pip
pip install -r backend/requirements.txt -r backend/requirements-inference.txt
```

### 3. Configure environment

```bash
cp .env.example .env
```

Key variables (see `.env.example`):

- `SECRET_KEY` and `JWT_SECRET_KEY` — required in production (`>= 32` characters each; safe ephemeral random fallback in development).
- `DATABASE_URL` — defaults to SQLite (`sqlite:////tmp/agro_db.sqlite`); `postgres://` URLs are normalized to `postgresql://` automatically.
- `CORS_ORIGINS` — comma-separated list of allowed origins.
- `ML_ARTIFACTS_DIR` — optional override (defaults to `<repo>/ml/artifacts`).

### 4. Run database migrations & start the server

```bash
cd backend
export DATABASE_URL=sqlite:////tmp/agro_dev.sqlite
export FLASK_APP=run.py
python -m flask db upgrade
FLASK_ENV=development PORT=5001 python run.py
```

Open **http://127.0.0.1:5001**.

| URL | Purpose |
|---|---|
| `http://127.0.0.1:5001/` | Web application (Overview, Crop Yield, Plant Disease, Model Transparency) |
| `http://127.0.0.1:5001/health` | Process & DB health probe |
| `http://127.0.0.1:5001/ready` | Readiness probe |
| `http://127.0.0.1:5001/metrics` | Prometheus metrics |

---

## API Overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/ml/models` | Model cards, test metrics, per-class F1 & limitations |
| `GET` | `/api/ml/crop-yield/options` | Supported crops, states & seasons |
| `POST` | `/api/ml/crop-yield/predict` | Pre-season crop-yield prediction |
| `POST` | `/api/ml/plant-disease/predict` | Multipart leaf image upload (`image`, JPG/PNG/WebP, max 8 MB) |
| `POST` | `/api/ml/feedback` | Authenticated, opt-in feedback queue (disabled for public demo sessions) |
| `GET` | `/api/ml/feedback/summary` | Feedback queue summary counts by status and task |
| `POST` | `/api/auth/register` / `/login` / `/logout` | User auth endpoints |
| `POST` | `/api/auth/change-password` | Change password for authenticated user |
| `GET` | `/api/auth/me` | Current authenticated profile |

All `/api/ml/*` endpoints require `Authorization: Bearer <token>`.

---

## ML Commands (Training, Evaluation & Inference)

Install training dependencies first if running experiments:

```bash
pip install -r ml/requirements-ml.txt
```

```bash
# Crop yield
python -m ml.crop_yield.evaluate --min-n 1 --no-write   # include low-sample crops (e.g. Coconut)
python -m ml.crop_yield.predict

# Plant disease (evaluates production MobileNetV3Small + MLP v2 head)
python -m ml.plant_disease.evaluate test                # read-only (does not overwrite artifacts)
python -m ml.plant_disease.predict /path/to/leaf.jpg
```

---

## Testing

```bash
# Backend tests (from backend/)
cd backend
DATABASE_URL=sqlite:////tmp/agro_test.sqlite \
JWT_SECRET_KEY=ci-test-secret-key-0123456789abcdef \
SECRET_KEY=ci-test-secret-key-0123456789abcdef \
python -m pytest tests -q

# ML tests (from repo root)
cd ..
python -m pytest ml/tests -q
```

---

## Docker

```bash
docker compose config
docker compose up --build
```

The Docker image (`backend/Dockerfile`) copies `ml/artifacts/` directly into `/app/ml_artifacts` and runs Gunicorn with `--workers 1 --threads 2 --timeout 120` to bound TensorFlow memory usage.

---

## Security & Known Limitations

- **Security**: Strong production secret enforcement (`>= 32` chars), `pbkdf2:sha256` password hashing, strict image extension/size/`PIL.Image.verify()` validation, EXIF transposition, in-memory image processing (no uploaded images saved to disk), security headers (`nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`), and `/metrics` denied at Nginx.
- **Crop yield**: Overall test R² (`0.9822`) is driven by 25 Coconut outlier rows (excluding Coconut: R² `0.7126`, MAE `0.947`). Physical units are not verified for every crop; treat values as relative state-level historical estimates.
- **Plant disease**: Evaluated on PlantVillage lab images only; no independent smartphone field dataset or OOD/non-plant rejection is implemented. Always confirm important decisions with an agricultural expert.
- **Mobile camera**: Rear-camera capture (`capture="environment"`) requires **HTTPS** on real Android/iOS browsers; gallery/file upload works everywhere.
- **Deployment**: Render free tier (`512 MB` RAM) with TensorFlow 2.16 + MobileNetV3Small has not been live-profiled.
