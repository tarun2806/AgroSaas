# 06 — Infrastructure, CI, Weather & Recommendations

## CI (`.github/workflows/ci.yml`) — NEW

Jobs: backend tests (SQLite, fresh `/tmp` DBs), ML artifact tests,
Alembic migrations (SQLite upgrade→downgrade→upgrade round-trip AND
PostgreSQL 15 service upgrade), Docker image build, secret scan.
No production secrets required. Slow disease inference test carries
`@pytest.mark.slow` (still runs in CI; can be deselected locally with
`-m "not slow"`).

## Infrastructure fixes

- nginx `/health` → proxies to Flask `/health` (was static `return 200`).
- prometheus scrape target `api:5000` → `api:8000` (matches gunicorn).
- `GET /ready` added (DB-gated; ML optional) — see 02.
- Dockerfile: 2 gunicorn workers (TF memory), 120s timeout for cold model
  loads, artifacts baked into image via `ML_ARTIFACTS_DIR`.

## Ops runbook (documentation added here; no infra provisioned)

**Migrations**: `cd backend && flask db upgrade` (Render startCommand runs
this automatically). Rollback: `flask db downgrade <revision>` — tested on
SQLite; test on staging PG before production use.

**Backup/restore (Render Postgres)**:
- Backup: Render managed backups (dashboard) or `pg_dump` via connection
  string: `pg_dump "$DATABASE_URL" > backup_$(date +%F).sql`
- Restore: `psql "$DATABASE_URL" < backup.sql` — practice on a scratch DB
  first; restoring over production is destructive.

**Logs**: Render dashboard logs; app logs to stdout (no file logging in
containers). Prometheus `/metrics` available when compose stack is used.

**TLS**: Render terminates TLS at the edge — no in-app TLS needed. The
compose nginx has no HTTPS config; do not expose compose nginx publicly
without adding certs.

## Weather persistence + recommendations (Stage 6)

- `WeatherSnapshot` model + migration `b9bff4e1e57c` (hand-written;
  autogenerate false-diff issue documented in 02).
- `GET /api/weather/current|forecast` accept `farm_id` (ownership-checked),
  `lat`, `lon`; farm coordinates take precedence; successful fetches
  persist a snapshot (failure never breaks the response).
- `GET /api/recommendations/?farm_id=` — rule-based engine combining
  latest sensor reading, live weather + 3-day forecast, recent disease
  detections, and crop records. Every item tagged `source`:
  sensor_data | weather_data | model_output | general_guidance |
  unavailable — matching the verified/model-derived/guidance/unavailable
  distinction required by the spec.
- Deliberately NO pesticide/fertilizer dosage or treatment prescriptions;
  disease advice routes to "consult a local agronomist".
- Dashboard Weather & Insights card renders recommendations with source
  labels.

## Tests

`test_weather_current_by_coordinates`, `test_weather_snapshot_persisted`,
`test_recommendations_requires_farm`, `test_recommendations_scoped_to_user`.
