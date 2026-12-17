# Report 48 — Sensor Authentication & MQTT Security Audit

**Phase:** 6, Task 4 · **Date:** 2026-12-17

## Checklist verification (code-inspected + test-backed)

| Requirement | Status | Evidence |
|---|---|---|
| Sensor tokens hashed before storage | ✅ | `generate_password_hash(token, method="pbkdf2:sha256")` — `app/api/sensors.py:130`; `Sensor.token_hash` column, plaintext never stored |
| Token shown only once | ✅ | Registration response includes `token` once; list/get responses exclude it (`_sensor_dict` has no token field) — `test_sensor_register_returns_token_once` |
| Constant-time comparison | ✅ | `werkzeug.security.check_password_hash` uses `hmac.compare_digest` internally — `mqtt_service.py:101` |
| Sensor tokens can't auth user endpoints | ✅ | Sensor tokens are only verified inside `mqtt_service.handle_message`; all user APIs require JWT (`@jwt_required`) — a sensor token is not a JWT and fails signature verification → 401 |
| Disabled/deleted sensors can't publish | ✅ | `sensor.status != 'active'` → rejected; delete removes row → "unknown device". Tested: `test_mqtt_inactive_sensor` |
| Topic device_id matches registered sensor | ✅ | Topic must match `agro/sensors/<device_id>`; device_id is looked up in registry — payload cannot choose device |
| Farm ID from registry, never payload | ✅ | `farm_id` taken from `sensor.farm_id` row; payload `farm_id` ignored/rejected. Test asserts stored `farm_id` == registered farm |
| Payload size restricted | ✅ | 16 KB cap in `handle_message` before JSON parse |
| Registration/ingestion rate limits | ✅ | `_register_limiter` 10/min/user, `_ingest_limiter` 120/min/user (`utils/ratelimit.py`, shared sliding-window); auth register/login also limited |
| Secrets not committed / not in frontend | ✅ | `.env` git-ignored (verified); tokens/secrets never rendered into templates; `git status` shows no `.env` |

## MQTT transport security — DOCUMENTED REQUIREMENTS (not yet enabled)

Current state: broker connection is plaintext localhost (`mqtt_service.py` connects to `MQTT_BROKER_HOST`, default localhost). This is acceptable **only** for devices on the same trusted LAN.

**Before any remote/external device is enabled, ALL of the following are required:**

1. **TLS**: broker must serve TLS (`ssl://`, port 8883) with a CA-signed or pinned certificate; client certs optional but recommended.
2. **ACLs**: broker ACL restricting each device credential to publish **only** on `agro/sensors/<its-own-device_id>` — prevents device A injecting readings as device B even with a stolen token.
3. **Per-device broker credentials**: unique username/password per device (or per-farm), not a shared credential.
4. **Network**: broker not exposed to public internet without TLS + firewall; prefer VPN/private network.
5. **App-side**: `MQTT_BROKER_HOST/PORT/TLS` env config wired into `mqtt_service` (currently host/port only — TLS flags need adding when broker supports it).

**Status: remote MQTT access remains DISABLED pending the above. Do not expose port 1883 to untrusted networks.**

## Additional observations

- `check_password_hash` on every MQTT message is CPU-cheap (pbkdf2 ~ms) — fine at 120/min/user limit.
- Token entropy: `secrets.token_urlsafe(24)` ≈ 192 bits — adequate.
- Sensor `device_id` is `dev-` + 12 hex chars (48 bits) — unguessable enough given token also required; collision handled by UNIQUE constraint + retry not implemented (acceptable, 48-bit space).
- No sensor token appears in logs — `logger.warning` logs device_id and reason only.

## Issues resolved this phase

- Added missing rate limits on sensor register/ingest and auth endpoints (`utils/ratelimit.py`).
- Confirmed farm binding cannot be spoofed via payload.

## Outstanding risks

- **P1:** MQTT is plaintext localhost — remote devices blocked until TLS+ACLs (documented above).
- **P2:** In-memory rate limiter resets on restart and is per-process — multi-worker gunicorn deployment multiplies effective limits; acceptable for resume-project scale, noted for production.
