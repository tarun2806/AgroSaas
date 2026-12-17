# Report 34 — Database Integrity Audit

Date: 2026-12-17

## Schema (models.py ↔ migration `a5ae598ab972`)

| Table | PK | FKs | Constraints | Indexes |
|---|---|---|---|---|
| users | UUID | — | email UNIQUE NOT NULL; password_hash NOT NULL | email unique (implicit) |
| farms | UUID | user_id→users | user_id NOT NULL | **+user_id (new)** |
| crop_records | UUID | farm_id→farms | farm_id, crop_name NOT NULL | **+farm_id (new)** |
| sensor_data | Integer autoinc | farm_id→farms | farm_id NOT NULL | **+farm_id (new)** |
| prediction_history | UUID | user_id→users | user_id NOT NULL | **+user_id (new)** |

## Integrity observations

- **UUID handling:** models use `sqlalchemy.dialects.postgresql.UUID`. On SQLite it
  stores 32-char hex; the bind processor requires `uuid.UUID` objects — passing
  `str` raises `StatementError`. All write/read paths now coerce via
  `uuid.UUID(str(identity))` (ml.py, history.py, farms.py, sensors.py).
- **No cascade rules** at DB level. Farm deletion now explicitly removes
  `SensorData` + `CropRecord` children first (`farms.py`); `PredictionHistory`
  is user-scoped and intentionally survives farm deletion.
- **Orphan risk (pre-existing, documented):** `sensor_data`/`crop_records` rows
  for deleted farms would violate FK on Postgres; handled in code. SQLite has
  FK enforcement off by default — acceptable for dev, noted for production
  (`PRAGMA foreign_keys` / Postgres enforces natively).
- **Nullable audit fields:** `created_at`/`timestamp` rely on Python-side
  `datetime.utcnow` defaults — fine; rows inserted outside ORM (none currently)
  would be NULL. Acceptable.
- **`sensor_data.id` is Integer** while all other PKs are UUID — intentional
  (high-volume append table); fine.
- **`prediction_history.inputs` JSON** — stores request payloads; no PII beyond
  farm/crop names. `result` String(200) sufficient.
- **Transactions:** all writes use `db.session.commit()` with rollback on the
  generic error paths added in this phase; ml.py history writes are best-effort
  with rollback (never break predictions).

## Migrations

- `a5ae598ab972` (init) + `b7c1d2e3f4a5` (FK indexes) — **verified**:
  `flask db upgrade` on a fresh SQLite DB runs both cleanly.
- Model `index=True` flags match the migration's index names — `create_all` and
  Alembic produce the same schema.
- `.env` `DATABASE_URL` targets Postgres (`db:5432/agrosaas_db`, docker-compose
  style). The migration uses generic `op.create_index` — dialect-safe.
- **No destructive operations performed.** Existing `instance/agro_db.sqlite`
  (Feb 2026) and any Postgres data untouched. Owner should run
  `flask db upgrade` against each environment before deploying this revision.
