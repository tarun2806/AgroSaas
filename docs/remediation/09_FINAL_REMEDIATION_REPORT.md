# 09 — Final Remediation Report

Date: 2026-12-17. Branch: `main` (uncommitted working-tree changes —
NO commit/push performed per instructions).

## Issue register

| # | Issue | Severity | Root cause | Files changed | Fix | Verification | Status |
|---|---|---|---|---|---|---|---|
| 1 | App crashes on deploy (missing numpy) | P0 | ML deps only in requirements-local.txt | requirements-inference.txt (new), render.yaml, Dockerfile | Inference deps pinned & installed in prod builds | Clean py3.11 venv install + boot + both models infer | FIXED+TESTED |
| 2 | Conflicting deploy targets | P0 | Vercel/AWS leftovers vs Render decision | deleted vercel.json, api/index.py, deploy.yml | Render-only authoritative | render.yaml reviewed; compose = local dev | FIXED |
| 3 | Vercel db.create_all at import | P0 | serverless entrypoint | api/index.py deleted | Alembic-only schema | migrations tested fresh+incremental | FIXED |
| 4 | No CI | P0 | workflow missing | .github/workflows/ci.yml (new) | 5-job pipeline | yaml reviewed; sqlite mig round-trip run locally | FIXED (CI unrun until push) |
| 5 | NaN in history JSON → PG data loss | P1 | float('nan') stored in JSON col | app/api/ml.py | reject non-finite; store null; failure counter | new tests assert null-only JSON | FIXED+TESTED |
| 6 | Disease history = "pest" | P1 | wrong enum string | ml.py, history.py, models.py | "disease" + legacy normalization | tests pass | FIXED+TESTED |
| 7 | Farm area NaN/Inf accepted | P1 | `nan <= 0` is False | farms.py | isfinite checks create+update | test_farm_area_rejects_nonfinite | FIXED+TESTED |
| 8 | No crop update/delete | P1 | endpoints absent | farms.py | PATCH/DELETE w/ ownership | test_crop_update_delete | FIXED+TESTED |
| 9 | No /ready | P1 | endpoint absent | __init__.py | DB-gated readiness | test_ready_endpoint | FIXED+TESTED |
| 10 | No register page/logout/pw-change | P1 | UI/API gaps | register.html (new), home.py, auth.py, schemas.py | full flows | tests pass | FIXED+TESTED |
| 11 | Hardcoded dashboard data | P1 | static template values | dashboard.html | all widgets API-driven + empty states | node --check; manual UI pass pending | FIXED (visual unverified) |
| 12 | "Pest Analysis" label | P1 | stale naming | dashboard.html | "Plant Disease Detection" | grep-verified | FIXED |
| 13 | No farm/crop/history UI | P1 | views absent | dashboard.html | My Farms + History views | code-reviewed; UI unverified | FIXED (visual unverified) |
| 14 | No recommendations | P1 | feature absent | recommendations.py (new), weather.py/api, dashboard | rule-based, source-tagged | 2 tests pass | FIXED+TESTED |
| 15 | Weather not farm-linked/persisted | P2 | no farm_id/coords path | weather.py api+service, models.py, migration b9bff4e1e57c | farm_id/lat/lon + snapshots | tests pass | FIXED+TESTED |
| 16 | MQTT listener per worker | P1 | start at import | run.py, mqtt_worker.py (new) | MQTT_ENABLED=1 opt-in + dedicated worker | test_mqtt_not_started_on_import | FIXED+TESTED |
| 17 | Firmware/backend contract mismatch | P1 | wrong topic, no token | iot/esp32/main.ino | agro/sensors/<id> + token + message_id | code-reviewed (no hardware test) | FIXED (hw untested) |
| 18 | nginx static health / wrong prom port | P2 | config drift | nginx.conf, prometheus.yml | proxy /health; api:8000 | config reviewed | FIXED |
| 19 | Runtime backbone download | P1 | weights="imagenet" | ml_service.py | packaged .h5 via ML_ARTIFACTS_DIR | clean-venv inference verified | FIXED+TESTED |
| 20 | Mock mlops.py | P2 | fake drift detection | app/utils/mlops.py | DELETED | grep: no references | FIXED |
| 21 | No ML metrics | P2 | absent | ml.py | 3 prometheus metrics | /metrics endpoint exists | FIXED+TESTED |
| 22 | localStorage JWT / shared rate limits / JWT revocation | P2 | architecture limits | — | documented in 05/08 | n/a | DOCUMENTED (owner decision) |
| 23 | Admin dashboard, drift detection, feedback loop, field validation | P2 | out of remediation scope | users.role groundwork only | deferred | n/a | NOT IMPLEMENTED |

## Totals

- Backend tests: **70 passed** (baseline 56 → +14 new regression tests)
- ML tests: **6 passed**
- Migrations: 2 new (e5f6a7b8c9d1, b9bff4e1e57c), hand-written after
  autogenerate false-diff issue; round-trip verified on SQLite.

## Files changed (summary)

NEW: requirements-inference.txt, mqtt_worker.py, register.html,
recommendations.py, migrations e5f6a7b8c9d1 + b9bff4e1e57c, ci.yml,
docs/remediation/00–09.
MODIFIED: ml_service.py, ml.py, history.py, farms.py, auth.py, weather.py
(api+service), home.py, schemas.py, models.py, __init__.py, run.py,
Dockerfile, docker-compose.yml, prometheus.yml, nginx.conf, render.yaml,
dashboard.html, main.ino, test files.
DELETED: vercel.json, api/index.py, deploy.yml, mlops.py.

## Deployment readiness

READY FOR CONTROLLED DEPLOY to Render after: (a) owner reviews diff,
(b) OPENWEATHER_API_KEY + secrets configured, (c) `flask db upgrade` runs
via startCommand. Cold-start ~2min for first ML inference on free plan.

## Owner decisions required

See 08 — session architecture, admin scope, .keras artifact, password
policy, compose TLS, historical-doc labeling.

## Not done (explicit)

No commit, no push, no deploy, no retraining, no dataset changes, no fake
data. IoT remains optional. Visual UI verification and live broker test
pending hardware/environment.
