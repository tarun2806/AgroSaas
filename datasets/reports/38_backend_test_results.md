# Report 38 — Backend Test Results

Date: 2026-12-17 · Runner: `venv_agro/bin/python -m pytest`

## Suites

| Suite | File | Tests | Result |
|---|---|---|---|
| ML integration | `backend/tests/test_ml_api.py` | 20 | **20/20 PASS** (~16 s) |
| Backend API | `backend/tests/test_backend_api.py` | 14 | **14/14 PASS** |
| ML models | `ml/tests/test_models.py` | 6 | **6/6 PASS** |
| **Total** | | **40** | **40/40 PASS** |

## New coverage added this audit (`test_backend_api.py`)

- Auth: register→login round-trip, duplicate email 400, wrong password 401,
  `/me` 200/401.
- Farms: full CRUD lifecycle, list isolation between users, **IDOR** on
  GET/PATCH/DELETE/crops (all 404), input validation (empty name, negative area).
- Crops: create/list, cross-user 404.
- Sensors: own-farm 201, **cross-user farm 404**, range validation
  (temp/humidity/moisture/pH), malformed UUID 400, unauthenticated 401.
- History: returns own rows, 401 without token, no-slash URL works.
- Security: `X-Content-Type-Options`/`X-Frame-Options` headers present;
  foreign `Origin` gets no CORS allow header.

## Pre-existing coverage re-verified (`test_ml_api.py`)

- ML auth (401s), yield validation incl. forbidden leakage fields, lag
  imputation, disease upload validation, real end-to-end disease inference,
  expired/tampered token rejection, legacy endpoints 404, `/health` ai field,
  weak-secret rejection.

## Bugs the new tests caught (all fixed before final run)

1. `UserSchema` required `password_hash` → register impossible.
2. `hashlib.scrypt` missing → `generate_password_hash` default crashed.
3. `GET /api/history` str-vs-UUID `StatementError` → 500.
4. `/api/history` (no trailing slash) 308 redirect → `strict_slashes=False`.
5. Sensor IDOR (found by code audit, covered by new tests).

## Not covered (honest gaps)

- MQTT path (`on_message`) — requires broker; logic reviewed, not unit-tested.
- Weather service — no route exists to test; Redis fallback exercised only via
  `/health` cache field.
- Alembic upgrade tested manually on fresh SQLite (both revisions apply);
  no automated migration test yet.
- No frontend/E2E browser tests.
- Postgres-specific behaviour (real UUID type, FK enforcement) untested —
  tests run on SQLite.
