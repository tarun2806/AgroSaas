# 05 — Testing & Quality Assessment

**Audit date:** 2026-12-17 · **Executed this audit:** `cd backend && ../venv_agro/bin/python -m pytest tests -x -q` → **56 passed, 65 warnings, 34.5s** (venv_agro, Python 3.9). Prior reports also document 56/56 on PostgreSQL 15 and 6/6 `ml/tests`.

## What exists

| Suite | File(s) | Count | Coverage |
|---|---|---|---|
| Backend API | `backend/tests/test_backend_api.py` | ~14 | register/login/me, farm CRUD + IDOR, crop CRUD, sensor ingest IDOR/ranges, history scoping, security headers, CORS |
| ML API | `backend/tests/test_ml_api.py` | ~16 | JWT required, expired/tampered token, legacy endpoints 404, health, weak-secret fail-fast, yield options/validation/leakage-fields/negative-lag, disease upload validation + **real inference** on PlantVillage image |
| Weather/IoT | `backend/tests/test_weather_iot.py` | ~26 | weather success/failure/no-fabrication (mocked provider), sensor registry CRUD/IDOR, ingest dedupe per sensor, inactive rejection, history/latest, MQTT stored/duplicate/bad-token/unknown-device/bad-topic/bad-JSON/range/timestamp |
| ML unit | `ml/tests/test_models.py` | 6 | frozen schema, preprocessor fit/transform + unseen categories, real predict, split manifest (54,305 imgs/38 classes), group constraint, artifact presence |

## Quality observations

**Strengths**
- Tests verify *contracts*, not mocks of themselves: real model inference runs in `test_disease_real_inference`; real HTTP client used throughout.
- IDOR/tenant isolation explicitly tested on farms, sensors, history.
- Weather tests assert **no fabricated values** (`temperature_c` absent on failure) — matches the honesty rule.
- Dedupe tested per-sensor scope (API + MQTT paths).
- PG15 compatibility verified by actually running migrations + full suite on Postgres (reports 46–47).

**Weaknesses / gaps**
- **No frontend/e2e tests** — dashboard JS, login flow, form wiring untested (no Playwright/selenium).
- **No CI pipeline** — `.github/workflows/deploy.yml` is a broken AWS deploy; there is no lint/test workflow. Tests only run if someone runs them locally.
- Test DBs are fixed paths (`/tmp/agro_test_*.sqlite`) — report 47 notes stale DBs cause spurious failures; not hermetic per-run (module-scoped fixtures + `db.create_all()`, not Alembic).
- `db.create_all()` in test fixtures diverges from "Alembic is sole schema authority" — acceptable for tests but masks migration drift.
- In-memory rate limiters make 429 paths effectively untested at scale.
- No tests for: register page (doesn't exist), farm→prediction linkage (doesn't exist), weather→recommendation (doesn't exist), MQTT broker integration (handler unit-tested only), firmware (out of scope, and firmware is stale anyway).
- `pytest.mark.slow` unregistered (warning only).
- SQLAlchemy 2.0 `Query.get()` legacy warnings throughout — cosmetic but indicates version drift.

## Verdict

Backend + ML test coverage is **genuinely good for the API layer** (56 passing, executed). The product layer (UI journeys, e2e, deploy) has **zero automated coverage**.
