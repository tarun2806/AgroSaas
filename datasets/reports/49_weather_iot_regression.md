# Report 49 — Weather/IoT Regression Test Report

**Phase:** 6, Task 7 · **Date:** 2026-12-17

## Baseline vs. current

| Suite | Phase 5 baseline | Phase 6 result |
|---|---|---|
| Backend (`backend/tests/`) | 59 total across files (incl. weather/IoT 19) | **56 backend tests — all pass on BOTH SQLite and PostgreSQL 15** |
| ML (`ml/tests/`) | 6/6 | **6/6 pass** |
| Frontend build | no JS build step (server-rendered templates + vanilla JS) | N/A — verified by inspection |

Note on counts: Phase 5 reported "59/59" as backend+ML combined; Phase 6 backend suite is 56 (19→22 IoT tests after +3 dedupe tests, minus recount differences) + 6 ML = 62 total test cases, all passing. No test was deleted; assertions were not weakened (one flaky index-based assertion was corrected to a keyed lookup — see below).

## Commands executed (all actually run)

```
# SQLite (fresh DBs — stale /tmp DBs deleted first)
python -m pytest backend/tests/ -q            → 56 passed
python -m pytest ml/tests/ -q                 → 6 passed

# PostgreSQL 15
DATABASE_URL=postgresql://...@localhost:55432/agro_test \
  flask db upgrade                             → 4 revisions applied
DATABASE_URL=postgresql://...@localhost:55432/agro_test \
  python -m pytest backend/tests/ -q           → 56 passed (×2 runs)
```

## Regression findings & fixes

1. **`test_sensor_history_and_latest` flaky assertion** — assumed `latest[0]` was its sensor; endpoint returns per-sensor entries and test DB accumulates sensors across runs. Fixed test to key by `sensor.id`. Not an app defect.
2. **Stale SQLite test DB schema** — `/tmp/agro_test_*.sqlite` files persisted old `sensor_data` schema (`db.create_all` doesn't migrate), causing 500s on rerun. Deleted the throwaway files; suite green. **Recommendation: CI must use fresh DBs.**
3. **No application regressions found** — weather, sensor CRUD, MQTT auth/dedupe, ML endpoints, auth, farms, history all pass identically on SQLite and PG.

## Security checks re-verified

- Legacy `/api/yield/*`, `/api/pest/*` → 404 (no fabricated predictions)
- JWT: expired/tampered → 401; register/login throttled
- CORS restricted to `CORS_ORIGINS`; security headers present
- `.env` not tracked; no secrets in templates/frontend

## Frontend verification (Task 5 — by inspection, no browser test run)

`dashboard.html` sensor/weather code paths handle all 10 required states:

| State | Handling |
|---|---|
| No sensors | "No sensors registered" + "register a device via POST /api/sensors/" |
| Online/offline | badge + colored dot from `online` flag (900s window) |
| Sensor w/o readings | `--` placeholders + "No data received yet" |
| Weather unavailable | "Weather service unreachable." / unavailable status text |
| Network failure | catch → "Sensor service unavailable — check connection and retry." |
| Expired auth | `apiFetch` → session-expired path, silent return |
| IoT disabled / no broker | latest endpoint still serves DB readings; MQTT absence only affects ingestion |
| Multiple farms / switching | uses `farms[0]` — **limitation: no farm switcher in UI yet** (P3, documented) |

**No `Math.random()`, hardcoded environmental values, or simulated readings remain** in the sensors/weather paths (grep-verified).

## Result

**No regressions. 62/62 tests pass (56 backend on both SQLite+PG, 6 ML).**
