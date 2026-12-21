# Project Structure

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
│   │   ├── models.py                # SQLAlchemy models
│   │   └── schemas.py               # Marshmallow schemas
│   ├── migrations/                  # Alembic migrations
│   ├── nginx/nginx.conf             # Reverse-proxy config
│   ├── tests/                       # Backend, DB config & ML API tests
│   ├── Dockerfile                   # Python 3.11 + Gunicorn container
│   ├── requirements.txt             # Backend runtime deps
│   ├── requirements-inference.txt   # Pinned ML inference deps
│   ├── requirements-local.txt       # Local dev + plotting deps
│   └── run.py                       # Flask entry point
├── ml/
│   ├── common/                      # Metrics, registry & reproducibility helpers
│   ├── crop_yield/                  # Yield pipeline (config, dataset, prep, train, eval, predict)
│   ├── plant_disease/               # Disease pipeline (config, dataset, feature_model, eval, predict)
│   ├── artifacts/                   # Production artifacts, backbone .h5 & evaluation metrics
│   ├── tests/                       # ML unit & artifact tests
│   └── requirements-ml.txt          # Training dependencies
├── datasets/                        # Frozen metadata, split manifests & audit reports
├── notebooks/                       # EDA & preparation notebooks
├── scripts/                         # Dataset cleaning & validation scripts
├── .github/workflows/ci.yml         # CI workflow
├── .env.example                     # Environment template
├── docker-compose.yml               # Local multi-container stack
├── prometheus.yml                   # Prometheus config
└── render.yaml                      # Render deployment config
```
