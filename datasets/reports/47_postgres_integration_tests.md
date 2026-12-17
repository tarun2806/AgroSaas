# Report 47 — PostgreSQL Integration Test Report

**Phase:** 6, Task 3 · **Date:** 2026-12-17

## Environment

- PostgreSQL 15 in Docker (`postgres:15`), container `agro_pg_test`, `localhost:55432`
- Test DB: `agro_test` (isolated; not the dev `agrosaas_db`)
- `DATABASE_URL=postgresql://postgres:***@localhost:55432/agro_test`
- `psycopg2-binary` in `backend/requirements.txt`
- Python 3.9 venv `venv_agro`

## What was run (actually executed)

1. `flask db upgrade` → all 4 migrations applied on fresh PG DB (see report 46).
2. Full backend suite against PG:

```
DATABASE_URL="postgresql://postgres:***@localhost:55432/agro_test" \
  python -m pytest backend/tests/ -q
→ 56 passed, 65 warnings in ~30s   (run twice; second run after test fix)
```

3. ML suite (model-level, DB-independent): `ml/tests` → **6/6 pass**.

## Coverage vs. Task 3 checklist

| Required | Covered by | Result |
|---|---|---|
| Weather success/failure | `test_weather_iot.py` (mocked provider) | pass |
| Sensor registration | `test_sensor_register_*` | pass |
| Token auth / bad token / unknown device | `test_mqtt_bad_token`, `test_mqtt_unknown_device` | pass |
| Token revocation | `test_mqtt_inactive_sensor` (status=inactive → rejected) + delete path | pass |
| Sensor CRUD + IDOR | `test_sensor_registry_crud`, `test_sensor_idor` | pass |
| Reading history / latest | `test_sensor_history_and_latest` | pass (after fix, below) |
| MQTT auth/invalid/timestamp/dupes | `test_mqtt_*` | pass |
| Duplicate handling | `test_mqtt_duplicate`, `test_dedupe_scoped_per_sensor`, `test_mqtt_dedupe_per_sensor` | pass |
| Migration upgrade | `flask db upgrade` on fresh PG | pass |
| App startup | `create_app()` in every fixture; MQTT listener fails gracefully (no broker → warning only) | pass |

## Issues discovered / resolved

1. **Test isolation bug (not app bug):** `test_sensor_history_and_latest` assumed `GET /api/sensors/data/latest` returns the just-created sensor at index 0. The endpoint correctly returns one entry per sensor for the farm; with accumulated sensors the index assumption broke. **Fixed the test** to select the entry matching its sensor id — assertion strength preserved (still checks exact moisture value).
2. **Stale SQLite test DBs** caused spurious failures on rerun (old schema persisted via `db.create_all`). Deleted `/tmp/agro_test_*.sqlite` and re-ran — 56/56. Documented: tests are not idempotent against pre-existing DB files; CI should use fresh DBs.
3. PG-backed suite initially passed 56/56 **before** the test fix; re-verified 56/56 after.

## Concurrent duplicate ingestion

Covered logically: dedupe is enforced by `UNIQUE(sensor_id, message_id)` at the DB level; both API and MQTT paths catch `IntegrityError` and return `duplicate`. A true threaded-concurrency test was not added (SQLite serializes writes; PG supports it) — flagged as a residual risk, low severity given DB-level constraint.

## Result

**PostgreSQL 15: 56/56 backend tests pass. Migration chain applies cleanly. No SQLite substitution was used for this verification.**
