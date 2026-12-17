# Report 45 — Weather, IoT & Sensor Handover

Date: 2026-12-17 · Status: COMPLETE — awaiting owner review, no deployment

## Delivered

**Weather** (`utils/weather.py` rewrite + `api/weather.py`):
current observations + daily-aggregated forecast via OpenWeather, metric
units, Redis/in-memory caching with `fetched_at` honesty, explicit
`available:false` + reason on any failure — **zero fabricated weather**.

**Sensor registry** (migration `c4e5f6a7b8c9`): `sensors` table + 7 new
`sensor_data` columns (sensor_id, soil_temperature, light_intensity, source,
validation_status, message_id UNIQUE, reading_ts). Full ownership-scoped CRUD
API under `/api/sensors/` incl. history, latest-per-sensor, online flag.

**MQTT** (`services/mqtt_service.py` rewrite): per-device topic auth
(`agro/sensors/<device_id>` + pbkdf2 token), farm binding from registry not
payload, full payload/range/timestamp validation, `message_id` dedupe,
last_seen tracking, structured logging.

**Frontend** (`dashboard.html`): sensors view now shows real sensor name/
device, online/offline badge, latest soil-moisture/pH, last-received
source+timestamp, "No data received" empty states, sensor counts summary;
weather card shows real observation for first farm's location with honest
unavailable messages. `Math.random()` simulation and all hardcoded sensor/
weather values removed. Manual refresh + refresh-on-view-open.

## Test results

**59/59 pass** — 19 new IoT/weather tests + 40 prior. Migration chain of 3
revisions verified on fresh SQLite.

## Files changed

`utils/weather.py` (rewrite), `api/weather.py` (new), `api/sensors.py`
(registry+ingestion), `services/mqtt_service.py` (rewrite), `models.py`
(Sensor + SensorData cols + unique message_id), `schemas.py` (+sensor_id),
`api/farms.py` (delete cascades sensors), `__init__.py` (weather_bp),
`dashboard.html` (real sensor/weather wiring), migration
`c4e5f6a7b8c9`, `tests/test_weather_iot.py` (new).

## Owner action items

1. `flask db upgrade` on the Postgres deployment (non-destructive).
2. Postgres-backed test pass recommended (docker-compose `db` available).
3. MQTT broker: keep localhost-only OR add TLS+ACLs before remote devices;
   devices need registration via `POST /api/sensors/` to get `device_id`+token.
4. `OPENWEATHER_API_KEY` must be set in deploy env (already in `.env`).
5. Optional: wire forecast into UI, per-sensor history charts, farm-scoped
   weather (currently first-farm location).

**STOPPED — awaiting owner review.**
