# Report 44 — Weather & IoT Testing

Date: 2026-12-17

## Suites

| Suite | Tests | Result |
|---|---|---|
| `backend/tests/test_weather_iot.py` (NEW) | 19 | **19/19 PASS** |
| `backend/tests/test_ml_api.py` | 20 | 20/20 PASS |
| `backend/tests/test_backend_api.py` | 14 | 14/14 PASS |
| `ml/tests/test_models.py` | 6 | 6/6 PASS |
| **Total** | **59** | **59/59 PASS** |

## Coverage added

**Weather:** success current (mocked provider), forecast daily aggregation,
provider-down → 503 with zero fabricated fields, invalid location, auth.
**Sensors:** register (token-once, 409 dup device_id), CRUD, IDOR with foreign
token, bad farm 404; data post with sensor linkage, inactive → 409,
`message_id` duplicate → 200 duplicate; history; latest+online flag.
**MQTT:** valid store, duplicate, bad token, unknown device, bad topic,
invalid JSON, range rejection, future timestamp, inactive sensor — all via
direct `handle_message` calls inside app context.

## Migration verification

`flask db upgrade` on fresh SQLite: all 3 revisions apply cleanly
(`a5ae598ab972` → `b7c1d2e3f4a5` → `c4e5f6a7b8c9`).

## PostgreSQL-backed tests

**Not run** — docker-compose `db` service exists but no live Postgres was
available in this environment; all tests ran on SQLite. The schema uses
dialect-safe types (`sa.Uuid()` in migration; `postgresql.UUID` model columns
already proven compatible). PG-specific behaviours to re-verify on deploy:
native UUID round-trip, FK enforcement on farm delete, unique `message_id`
under concurrent inserts. Flagged as P2 in handover.

## Frontend communication

Verified by code inspection + API contract tests: dashboard now calls
`/api/farms/`, `/api/sensors/data/latest`, `/api/weather/current` with Bearer
token; loading/error/empty states implemented; the `Math.random()` IoT
simulation and hardcoded "42% humidity"/"28.4%"/"6.8" values are removed.
No browser E2E test exists (no frontend test infra in repo).
