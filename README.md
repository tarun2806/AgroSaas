# AgroSaaS — AI/ML Agricultural Intelligence

AgroSaaS is an AI/ML-focused agricultural intelligence project that brings together crop-yield estimation, plant-disease classification, weather context, and optional IoT field monitoring.

The project is designed to make agricultural machine-learning workflows understandable and inspectable: users can provide inputs, receive model-backed predictions, review model performance, and understand the limitations behind each result.

> **Project status:** Actively developed. Model metrics below are from the committed evaluation artifacts described by the latest repository audit. They are dataset-specific evaluation results, not guarantees of field performance.

## What it does

- **Crop-yield prediction** — estimates yield using crop, state, season, year, and available lagged historical features.
- **Plant-disease classification** — classifies an uploaded plant image using a MobileNetV3Small feature backbone and a logistic-regression classification head.
- **Model transparency** — exposes model metadata, evaluation metrics, feature information, and documented limitations.
- **Weather intelligence** — integrates weather observations and forecasts when the configured weather provider is available.
- **Agricultural recommendations** — provides contextual, source-labelled recommendations where supported by the application.
- **Optional IoT monitoring** — supports farm/sensor workflows through the backend and MQTT-based ingestion; physical hardware is not required to run the core ML application.

## AI/ML models

| Model | Approach | Evaluation snapshot | Important limitation |
|---|---|---|---|
| Crop yield | Gradient-boosting regression with leakage-reviewed lag features | **All test rows (`n=3,026`):** MAE 8.72, RMSE 107.11, R² 0.985 · **Excl. 25 Coconut rows (`n=3,001`):** MAE 1.21, RMSE 8.37, R² 0.684 | State-level estimates with mixed source-dataset units (`model_metadata.json` notes quintals/ha; `api/ml.py` notes metric tons/ha caveat). High overall R² is driven by 25 Coconut outlier rows (`max=16,935.1`, Coconut MAE `911.28`). |
| Plant disease | MobileNetV3Small image features + logistic-regression head | Accuracy 84.8%, macro-F1 0.806, weighted-F1 0.847, `n=8,131` | Reproduced from committed `test_pred.npy` / `test_true.npy`. Evaluated on a PlantVillage-domain dataset; real-world field performance may be lower. |

Metrics are only meaningful with their dataset, split, target definition, and evaluation method. Review the model artifacts and reports before comparing these values with other experiments. Do not interpret a model's confidence score as its real-world probability of being correct.

### Model artifacts and reproducibility

- `ml/artifacts/crop_yield/` — trained estimator, feature metadata, test metrics, and diagnostics.
- `ml/artifacts/plant_disease/` — disease classifier, packaged backbone weights, class mapping, test metrics, and diagnostics.
- `ml/artifacts/registry/` — model registry metadata.
- `ml/common/` — shared metrics, reproducibility helpers, and registry utilities.
- `ml/crop_yield/` and `ml/plant_disease/` — dataset, preprocessing, training, evaluation, and inference modules.

The production disease-inference path uses packaged backbone weights so prediction does not depend on downloading ImageNet weights at runtime. Training and fine-tuning scripts are separate from the production inference path.

## Architecture

The repository is organized around a Flask API, focused application services, isolated ML pipelines, and optional IoT integrations.

```text
AgroSaas/
├── backend/
│   ├── app/
│   │   ├── api/          # HTTP endpoints and request handling
│   │   ├── services/     # ML inference, weather, and MQTT services
│   │   ├── models.py     # SQLAlchemy data models
│   │   ├── schemas.py    # Serialization and validation
│   │   └── templates/    # Server-rendered application interface
│   ├── migrations/       # Database migrations
│   ├── tests/            # Backend and API tests
│   ├── requirements.txt  # Backend runtime dependencies
│   └── run.py             # Flask application entry point
├── ml/
│   ├── common/            # Shared ML utilities
│   ├── crop_yield/        # Yield training, evaluation, inference
│   ├── plant_disease/     # Disease training, evaluation, inference
│   ├── artifacts/         # Model artifacts and evaluation outputs
│   ├── tests/
│   └── requirements-ml.txt
├── datasets/              # Dataset inputs, processed data, reports
├── iot/                   # Optional sensor firmware and IoT resources
├── .github/workflows/     # CI workflows
└── docker-compose.yml
```

The intended dependency direction is API → application services → data/ML integrations. ML training and evaluation code remains separate from request handling and production inference.

## Technology stack

| Area | Technologies |
|---|---|
| Backend/API | Python, Flask, Flask-SQLAlchemy, Flask-JWT-Extended |
| Database | SQLAlchemy, SQLite for local/test use, PostgreSQL for deployed environments |
| ML/data | NumPy, Pandas, scikit-learn, TensorFlow/Keras for the image feature backbone |
| Model serving | Packaged model artifacts and application-level inference services |
| Weather/IoT | Weather API integration, MQTT/Paho, optional ESP32 firmware |
| Monitoring | Prometheus client metrics and application health/readiness endpoints |
| Deployment | Docker, Docker Compose, Gunicorn, Render/Vercel configurations |
| Quality | pytest and GitHub Actions |

The exact installed versions are defined by the dependency files and CI configuration. Install the ML dependencies separately from the backend runtime dependencies when running training or evaluation workflows.

## Getting started

### Requirements

- Python version supported by the repository's CI configuration (Python 3.11 is used by the backend CI workflow).
- Git.
- Optional: PostgreSQL for a local PostgreSQL environment.
- Optional: Docker and Docker Compose for containerized services.
- Optional: ML dependencies and sufficient disk/RAM for model inference or training.

### 1. Clone the repository

```bash
git clone https://github.com/tarun2806/AgroSaas.git
cd AgroSaas
```

### 2. Create a virtual environment

```bash
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .venv\\Scripts\\Activate.ps1
```

### 3. Install backend dependencies

```bash
python -m pip install --upgrade pip
pip install -r backend/requirements.txt -r backend/requirements-inference.txt
```

(`backend/requirements-local.txt` adds plotting dependencies `matplotlib` and `seaborn` for local development.)

### 4. Configure environment

Copy `.env.example` to `.env` and fill in the values you need:

```bash
cp .env.example .env
```

The application reads configuration from environment variables (and a local `.env` file when present).

For local development, the database defaults to a SQLite file if `DATABASE_URL` is not set. For PostgreSQL, set `DATABASE_URL` to a valid SQLAlchemy PostgreSQL URL.

Configure strong, random values for:

- `SECRET_KEY`
- `JWT_SECRET_KEY`

For external integrations, configure only the values you intend to use, such as:

- `OPENWEATHER_API_KEY` for weather-provider access.
- `CORS_ORIGINS` for explicitly allowed browser origins.
- Database credentials and `DATABASE_URL` for PostgreSQL.
- MQTT broker settings when running the optional IoT worker.

Never commit real credentials or production environment files. Production startup requires strong secret values to be supplied through the deployment environment.

### 5. Run the backend

```bash
cd backend
python run.py
```

The development entry point defaults to port **5001** (or the port specified by `PORT`). Open:

- Application: http://localhost:5001/
- Health: http://localhost:5001/health
- Readiness: http://localhost:5001/ready
- Prometheus metrics: http://localhost:5001/metrics

Database migrations are managed with Flask-Migrate. From the `backend/` directory, use the repository's migration workflow (for example, `flask db upgrade`) after setting the correct environment and Flask application configuration. Do not run destructive schema operations against a database containing data.

## ML development

Install the ML dependencies in the same virtual environment or a separate environment as appropriate:

```bash
pip install -r ml/requirements-ml.txt
```

### Crop-yield model

```bash
python -m ml.crop_yield.train
python -m ml.crop_yield.evaluate
python -m ml.crop_yield.predict
```

### Plant-disease model

```bash
python -m ml.plant_disease.train
python -m ml.plant_disease.evaluate val
python -m ml.plant_disease.predict /path/to/plant-image.jpg
```

Run the final test evaluation only when intentionally producing a final evaluation result; do not repeatedly tune against the test set. Training can be resource-intensive, particularly for image models.

### ML tests

```bash
python -m pytest ml/tests
```

## API overview

The backend exposes route groups for authentication, ML predictions, farms, sensors, history, weather, and recommendations.

The ML API includes the following capabilities (subject to the configured model artifacts and application version):

| Endpoint | Purpose |
|---|---|
| `GET /api/ml/models` | Model cards and available evaluation metadata |
| `GET /api/ml/crop-yield/options` | Supported crop, state, and season options |
| `POST /api/ml/crop-yield/predict` | Crop-yield prediction |
| `POST /api/ml/plant-disease/predict` | Plant-disease image prediction |

Protected API requests require a valid JWT in the `Authorization: Bearer <token>` header. The browser experience may provide a demo entry point, but that does not make protected API routes public or remove the need for endpoint-level authorization.

The demo session (`GET /`) receives a server-minted JWT for a built-in `demo@agrosaas.local` identity. The account is exclusively system-owned: registration refuses the reserved email, login rejects the `demo` role, and token issuance fails closed unless the account carries the system marker. The token carries a signed `demo` claim and is **read-only**: every non-GET request under `/api/` is rejected with `403` for demo tokens — except the two ML inference endpoints (`POST /api/ml/crop-yield/predict`, `POST /api/ml/plant-disease/predict`), which run full input validation but persist no `PredictionHistory` or any other record for demo identities. Login-issued tokens never carry the claim and are unaffected.

For exact request and response schemas, inspect the API route implementations and schema definitions in `backend/app/api/` and `backend/app/schemas.py`.

## Testing and quality checks

Run the backend and ML suites independently:

```bash
# Backend tests
cd backend
python -m pytest

# ML tests (from repository root)
cd ..
python -m pytest ml/tests
```

The GitHub Actions workflow in `.github/workflows/` is the source of truth for CI commands and supported runtime versions. Run the same checks locally before opening a pull request. Do not interpret a successful import or application startup as proof of model quality.

## Docker

A Docker Compose configuration is provided for the API, PostgreSQL, Redis, Prometheus, and Nginx. Review the compose file and supply its required environment variables before starting the stack:

```bash
docker compose config
docker compose up --build
```

The compose stack is optional. The core application and ML workflows do not require physical IoT hardware. Review ports, persistent volumes, secrets, TLS certificates, and service dependencies before using the compose configuration outside local development.

## Security and operational notes

- Keep production secrets in the hosting provider's secret/environment manager.
- Use HTTPS in deployed environments.
- Restrict CORS to known frontend origins.
- Keep JWT-protected endpoints and ownership checks enabled.
- Validate uploaded image type, size, and content before inference.
- Treat model outputs as decision support, not a substitute for agronomic expertise.
- Monitor health/readiness endpoints and application logs.
- Back up the database and model artifacts before migrations or deployment changes.
- Do not expose training, model-management, or device-administration operations without appropriate authorization.

## Known limitations

- Crop-yield overall test R² (`0.985`) is heavily influenced by 25 Coconut outlier rows (possible mixed unit convention in the source dataset); excluding Coconut, test R² is `0.684` (`n=3,001`). Dataset-level performance does not establish farm-level accuracy.
- Plant-disease evaluation is based on a PlantVillage-domain dataset. Images captured in real field conditions can differ substantially.
- Weather city-name lookups currently append `,IN` (use `lat`/`lon` for non-India coordinates).
- Weather and IoT functionality depends on external services, credentials, broker availability, and configured hardware. Sample ESP32 firmware (`iot/esp32/main.ino`) includes placeholder values for `humidity` and `ph_level`.
- Render free-tier memory constraints (512 MB RAM) with TensorFlow 2.16 + MobileNetV3Small have not been live-verified.
- Some model training/fine-tuning workflows are intended for experimentation and are not part of the production inference path.
- A frontend build or passing API tests does not replace browser-based usability, accessibility, and responsive testing.

## Contributing

1. Create a focused feature or fix branch from `main`.
2. Keep changes scoped and avoid committing datasets, generated caches, secrets, or temporary model files.
3. Add or update tests for behavioral changes.
4. Run the relevant backend, frontend, and ML checks.
5. Document model/data changes, including evaluation split and metrics.
6. Open a pull request with a clear summary, test evidence, and known limitations.

## License

No license is currently declared in this repository. Unless and until a license is added, all rights remain with the copyright holder; do not assume the code is available for reuse or redistribution.
