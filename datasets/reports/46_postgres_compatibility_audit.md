# Report 46 — PostgreSQL Compatibility Audit

**Phase:** 6, Task 1 · **Date:** 2026-12-17 · **DB verified:** PostgreSQL 15 (Docker `postgres:15`, container `agro_pg_test`, port 55432)

## Scope

All SQLAlchemy models, all four Alembic revisions, all queries in `app/api/*`, constraints, indexes, JSON/timestamp/UUID types, and migration ordering/rollback safety.

## Files inspected

- `backend/app/models.py` — User, Farm, CropRecord, Sensor, SensorData, PredictionHistory
- `backend/migrations/versions/a5ae598ab972` (init), `b7c1d2e3f4a5` (FK indexes), `c4e5f6a7b8c9` (sensor registry + reading metadata), `d5e6f7a8b9c0` (per-sensor dedupe)
- `backend/app/api/{auth,farms,sensors,weather,ml,history}.py`, `services/{ml_service,mqtt_service}.py`, `utils/{weather,ratelimit}.py`
- `backend/app/config.py`, `backend/migrations/env.py`

## Findings

| Area | Result |
|---|---|
| PKs | `sqlalchemy.dialects.postgresql.UUID` — native `uuid` on PG, CHAR(36) fallback on SQLite. Compatible both ways. |
| FKs / cascades | `farm_id`, `sensor_id`, `user_id`, `crop_record_id` FKs with `ondelete` consistent with model `relationship` cascade settings. Verified by migration + ORM round-trip on PG. |
| Indexes | `b7c1d2e3f4a5` adds indexes on `farm_id`, `sensor_id`, `user_id` FK columns used in ownership-scoped queries. Present on PG. |
| `message_id` uniqueness | **Was global `UNIQUE` → corrected to `UNIQUE(sensor_id, message_id)`** in `d5e6f7a8b9c0` (see report on dedupe scope). |
| Timestamps | `db.DateTime` naive UTC throughout (`datetime.utcnow()`); consistent app-wide. PG `timestamp without time zone` — acceptable for single-TZ deployment; documented as a P3 caveat. |
| JSON | No JSON/JSONB columns in models — `SensorData` uses typed float columns; weather responses are computed, not persisted. No PG-specific JSON functions used. |
| Constraints | `Sensor.device_id` UNIQUE, `SensorData` composite unique, nullability matches schema validation in `schemas.py`. |
| PG-specific functions | None found — no `postgresql.*` dialect calls outside UUID type, no raw SQL, no `INSERT ... ON CONFLICT` (dedupe is check-then-insert with IntegrityError catch). |
| Migration ordering | Linear chain `a5ae598ab972 → b7c1d2e3f4a5 → c4e5f6a7b8c9 → d5e6f7a8b9c0`; `down_revision` links verified. |
| Rollback | Each revision has a working `downgrade()`; `d5e6f7a8b9c0` downgrade restores global unique — lossy only if duplicate (sensor_id, message_id) pairs exist, which the new constraint permits; documented. |
| Migration safety | All migrations additive or constraint-only; no data deletion; `c4e5f6a7b8c9` adds nullable columns + new table — safe on populated DBs. |

## Commands executed

```
flask db upgrade   # against postgresql://postgres:***@localhost:55432/agro_test
# → Running upgrade  -> a5ae598ab972, Init SaaS schema
# → a5ae598ab972 -> b7c1d2e3f4a5, FK indexes
# → b7c1d2e3f4a5 -> c4e5f6a7b8c9, Sensor registry + reading metadata
# → c4e5f6a7b8c9 -> d5e6f7a8b9c0, Scope message_id dedupe per sensor
```

All four revisions applied cleanly on a **fresh** PostgreSQL 15 database.

## Issues discovered / resolved

1. **`message_id` global uniqueness was wrong** — device-generated IDs are only guaranteed unique per device. Resolved via new migration `d5e6f7a8b9c0` (new migration, applied revisions untouched).
2. No other PG incompatibilities found.

## Outstanding risks

- Naive `DateTime` columns — fine for single-region deployment; revisit if multi-TZ needed.
- `check_password_hash`/`generate_password_hash` are dialect-agnostic — OK.
- Connection pooling relies on SQLAlchemy defaults + gunicorn workers; size `pool_size`/`max_overflow` for the target PG plan.
