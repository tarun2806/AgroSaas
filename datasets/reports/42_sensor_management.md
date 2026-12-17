# Report 42 — Sensor Management

Date: 2026-12-17 · Status: COMPLETE

## Schema (migration `c4e5f6a7b8c9`, non-destructive)

New `sensors` table: `id` UUID PK, `farm_id` FK (indexed), `device_id`
unique+indexed, `name`, `token_hash` (pbkdf2), `status`
(active/inactive), `last_seen_at`, `metadata` JSON, `created_at`.

`sensor_data` extended (all nullable — existing rows untouched):
`sensor_id` FK+index, `soil_temperature` °C, `light_intensity` lux,
`source` (api|mqtt), `validation_status`, `message_id` (UNIQUE — dedupe),
`reading_ts` (device timestamp). Units are a fixed column contract documented
in `models.py`.

## API — `backend/app/api/sensors.py` (all JWT, ownership via farm→user)

| Route | Purpose |
|---|---|
| `POST /api/sensors/` | register: `{farm_id, name?, device_id?, metadata?}` → returns `device_id` + **`token` shown once** (only pbkdf2 hash stored); duplicate device_id → 409 |
| `GET /api/sensors/` | list own sensors (join Farm.user_id) |
| `GET /api/sensors/<id>` | detail incl. `last_seen_at`, `status` |
| `PATCH /api/sensors/<id>` | rename, activate/deactivate, metadata |
| `DELETE /api/sensors/<id>` | delete sensor + its readings |
| `GET /api/sensors/<id>/history?limit=` | readings desc, ≤500 |
| `POST /api/sensors/data` | ingestion (see report 43); now accepts optional `sensor_id` (must belong to same farm & be active → else 404/409), `message_id` dedupe → `{"status":"duplicate"}`, `reading_ts` ISO validation (±30 days), requires ≥1 measurement, all six fields range-validated |
| `GET /api/sensors/data/latest?farm_id=` | per-sensor latest reading + `online` flag (last_seen < 15 min) |

Ownership enforcement: `_owned_farm()` / `_owned_sensor()` compare the JWT
identity to `farm.user_id` on every route — cross-tenant access returns 404
(verified by tests, including a foreign-user token).

## Measurement coverage

Columns support: air temperature, soil temperature, humidity, soil moisture,
pH, light intensity — all optional per reading; nothing is invented. Units
are fixed per column (°C, %, lux, pH unitless) and documented.
