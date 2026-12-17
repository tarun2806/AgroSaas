# Report 40 — Weather, IoT & Sensor Audit

Date: 2026-12-17

## weather.py
- `WeatherService` singleton; `get_weather(district)` → OpenWeather **current**
  weather only (`/data/2.5/weather`), metric units, Redis→in-memory cache (30 min).
- **No forecast endpoint used.** No API route exposes it (only `/health` reads
  `.redis` for cache status) — effectively dead from the API surface.
- **Fabricated fallback:** on any error returns `{temperature:25, humidity:60,
  rainfall:0, status:'fallback'}` — fake data, violates requirements.
- `rainfall` = `rain.1h * 24` — dubious extrapolation.
- Redis connect attempted at import (2 s timeout), `print()` logging.
- API key from `OPENWEATHER_API_KEY` env — present in `.env`.

## mqtt_service.py (post-cleanup)
- Subscribes `farm/sensors/data`; parses JSON; validates `farm_id` is UUID;
  anomaly thresholds on moisture; writes `SensorData`; logger-based.
- **No device authentication** — trusts payload `farm_id` (any broker client can
  write to any farm). No sensor registry, no dedupe, no timestamp validation,
  no payload size cap, plaintext localhost broker assumption.

## Models / APIs
- `SensorData`: id, farm_id, temperature, humidity, soil_moisture, ph_level,
  timestamp. **No sensor_id, source, unit, validation status, dedupe key.**
- `POST /api/sensors/data` — JWT + farm ownership + range validation (fixed
  last audit). Only ingestion path; no read APIs for sensor data.
- No `Sensor`/device registry model — cannot satisfy registration/status/
  last-seen requirements.

## Frontend (`dashboard.html`)
- Sensors view: hardcoded "Node #BLR-MASTER", "Bengaluru Urban - Site Alpha",
  "Live" badge; `sim-moist`/`sim-ph` fed by `setInterval`+`Math.random()` behind
  "Run IoT Demo Simulation"; cloud card has hardcoded "42% humidity" text.
- Weather: hardcoded text, no API calls.
- No farms/sensors/history UI despite APIs existing.

## Env / infra
- `.env`: OPENWEATHER_API_KEY, REDIS_HOST/PORT, MQTT_BROKER/PORT(set? — only
  BROKER/PORT defaults localhost:1883; not in .env), DB_*, DATABASE_URL→Postgres.
- docker-compose: api+redis+prometheus+nginx+postgres; MQTT broker NOT in
  compose (runs on host/localhost).
- Postgres available via compose `db` service — usable for PG-backed tests if
  docker is running (check at test time; SQLite fallback documented).

## Verdict
Weather: partially implemented, fabricated fallback, no route, no forecast.
Sensors: ingestion API OK; no registry/read APIs; MQTT unauthenticated;
schema lacks device linkage. Frontend: 100% simulated, honestly labelled demo
but not connected. → Completion plan in reports 41–45.
