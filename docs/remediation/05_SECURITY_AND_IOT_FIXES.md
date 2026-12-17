# 05 — Security & IoT Fixes

## Security — verified state

| Control | Status |
|---|---|
| Password hashing | pbkdf2:sha256 (werkzeug) — unchanged, verified |
| JWT | 24h access tokens, strong-secret enforcement in production (`config.py` fail-fast; tested by `test_weak_secret_rejected`) |
| Password policy | register min 8 (was 6); change-password requires current pw + min 8 + different |
| Rate limiting | per-IP login (10/5min) + register (5/hr); per-user ML (30/min sliding window) — **in-memory, per-worker** (limitation documented) |
| CORS | explicit origin list only (tested `test_cors_restricted`) |
| Security headers | nosniff, DENY frame, referrer/permissions policy on all responses (tested) |
| Upload validation | disease endpoint: extension allowlist, 8MB cap, PIL verify before inference |
| Ownership | farms/crops/sensors/history all user-scoped; IDOR tests exist |
| SQL injection | SQLAlchemy ORM throughout; raw SQL only in tests/migrations |
| Secrets | no hardcoded secrets; env-driven; `.env` gitignored |

## Known limitations (documented, not fixed)

- **localStorage JWT**: vulnerable to XSS token theft. HttpOnly-cookie +
  CSRF migration deferred — requires frontend session redesign; flagged as
  owner decision. Bearer-token API calls are not CSRF-able, so the current
  exposure is XSS-only.
- **In-memory rate limits** don't share state across Gunicorn workers —
  effective limit is N× configured. Redis-backed limiter is future work
  (Redis already optional in stack).
- Stateless JWT cannot be revoked before expiry (24h). `/logout` is a
  client-side discard + future denylist hook.

## IoT / MQTT

### Fixed

- **Lifecycle**: `run.py` no longer starts the listener at import. Listener
  requires explicit `MQTT_ENABLED=1`; dedicated `backend/mqtt_worker.py`
  provided for a separate optional process. Gunicorn workers and `flask`
  CLI commands can no longer spawn duplicate subscribers.
  Test: `test_mqtt_not_started_on_import`.
- **Firmware contract** (`iot/esp32/main.ino` rewritten): publishes to
  `agro/sensors/<DEVICE_ID>` (was `farm/sensors/data`), payload now includes
  `token` + unique `message_id`; farm_id removed (server derives farm from
  registered sensor); provisioning flow documented.
- Contract consistency verified: backend `handle_message` enforces topic
  shape, token (pbkdf2), active status, ranges, timestamp sanity, per-device
  message dedupe — all covered by existing tests.

### Documented, not deployed

- docker-compose includes a commented mosquitto + mqtt-worker stack.
  Plaintext 1883 acceptable only on trusted LAN; TLS + ACLs required remote.
- No broker is provisioned — IoT remains strictly optional; core app works
  without it (verified: tests run with no broker).
