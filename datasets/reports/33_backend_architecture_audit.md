# Report 33 — Backend Architecture Audit

Date: 2026-12-17 · Scope: `backend/` Flask application

## Structure

```
backend/
├── run.py                  # entrypoint; starts MQTT listener (side effect on import)
├── app/
│   ├── __init__.py         # create_app(): config, db, ma, JWT, CORS, blueprints,
│   │                       #   error handlers, JWT callbacks, security headers,
│   │                       #   request logging, /health, /metrics
│   ├── config.py           # env-driven; strong-secret enforcement (Phase-4 rem.)
│   ├── models.py           # SQLAlchemy: User, Farm, CropRecord, SensorData,
│   │                       #   PredictionHistory (PG UUID type, sqlite-compatible)
│   ├── schemas.py          # marshmallow: UserSchema, FarmSchema, SensorDataSchema
│   ├── api/
│   │   ├── auth.py         # register, login (throttled), /me
│   │   ├── farms.py        # NEW — ownership-scoped farm + crop CRUD
│   │   ├── ml.py           # Phase-4 ML inference (yield, disease)
│   │   ├── sensors.py      # sensor ingestion (ownership-checked)
│   │   ├── history.py      # prediction history (UUID-fixed, limited)
│   │   └── home.py         # / and /login page routes
│   ├── services/
│   │   ├── ml_service.py   # lazy model singletons (Phase 3 artifacts)
│   │   └── mqtt_service.py # MQTT -> SensorData ingestion
│   └── utils/
│       ├── weather.py      # OpenWeather + Redis/in-memory cache (module unused by API)
│       └── mlops.py        # UNUSED mock/stub module
├── app/ai/                 # LEGACY: old synthetic-data trainers + 148MB h5 model
├── migrations/             # alembic: init schema + FK indexes (verified)
└── tests/                  # test_ml_api.py (20), test_backend_api.py (14)
```

## Findings

| # | Finding | Severity | Status |
|---|---|---|---|
| 1 | `register` always 500'd: `UserSchema` (SQLAlchemyAutoSchema) auto-required `password_hash`; plus `hashlib.scrypt` missing on this Python build broke `generate_password_hash` default | **Critical — auth never worked** | FIXED (schema exclude + `pbkdf2:sha256`) |
| 2 | `GET /api/history` always 500'd: `filter_by(user_id=<str>)` vs PG-UUID column (`'str' has no 'hex'`) | High | FIXED (`uuid.UUID()` coercion) |
| 3 | `POST /api/sensors/data` accepted any `farm_id` — cross-tenant write (IDOR) | High | FIXED (ownership check → 404) |
| 4 | No farm/crop CRUD APIs existed — Farm/CropRecord models unreachable; sensor ownership unfixable without them | High (missing functionality) | FIXED (new `farms.py`) |
| 5 | `run.py` starts MQTT listener at import time — side effect fires even for `flask db`/tests importing the module | Medium | Documented; left (deployment choice) |
| 6 | `utils/mlops.py` is dead mock code, unreferenced | Low | Documented (left in place) |
| 7 | `utils/weather.py` instantiated at import (Redis connect attempt, ~2 s timeout) but **no API route uses it** — only `/health` reads `.redis` | Low | Documented |
| 8 | `app/ai/` legacy trainers + `pest_detection_model.h5` (148 MB) orphaned by endpoint deletion | Low | Documented; not deleted (owner artifacts) |
| 9 | `mqtt_service.py` had duplicated imports; `print()` logging; unvalidated `farm_id` | Medium | FIXED |
| 10 | No DB indexes on FK columns used by every ownership query | Medium | FIXED (models + migration `b7c1d2e3f4a5`) |
| 11 | `schemas.py` `SensorDataSchema(load_instance=True)` builds a transient ORM object whose only used field is `farm_id` — works but convoluted | Low | Left (functional) |
| 12 | `handle_exception` leaks `str(e)` only when `app.debug` — OK; `sensors.py` previously leaked `str(e)` always — FIXED to generic message | — | FIXED |

No circular dependencies found. Blueprint registration is linear and clean.
Configuration is env-driven with no hardcoded secrets post-remediation.
