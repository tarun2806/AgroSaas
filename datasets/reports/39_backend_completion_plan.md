# Report 39 — Backend Completion Plan & Handover

Date: 2026-12-17 · Status: audit + remediation COMPLETE — awaiting owner approval

## What was broken (now fixed)

1. **Registration was completely broken** — schema demanded `password_hash`
   AND werkzeug's `scrypt` default is unavailable on this Python build.
   → `pbkdf2:sha256` + schema `exclude`. Register→login now verified end-to-end.
2. **`GET /api/history` always 500'd** — str identity vs UUID column.
   → UUID coercion + `LIMIT 200` + slash-tolerant route.
3. **Sensor IDOR** — any user could write readings to any farm.
   → ownership check, 404 on foreign/missing farm, numeric range validation,
   generic 500 (no `str(e)` leak).
4. **No farm/crop APIs existed** — models were unreachable.
   → new `farms.py`: full ownership-scoped CRUD + nested crops.
5. **JWT hardening (prior phase)** — strong-secret enforcement already in place;
   added `/api/auth/me` + login throttling (10/5 min/IP).
6. **CORS `*` → env-restricted origins**; security headers added globally.
7. **MQTT service** — deduped imports, proper logging, farm_id UUID validation.
8. **DB indexes** on all ownership FKs + Alembic migration `b7c1d2e3f4a5`
   (verified on fresh SQLite).

## Prioritized remaining issues (owner decisions)

| Pri | Item | Effort | Notes |
|---|---|---|---|
| P1 | Run `flask db upgrade` on the Postgres deployment before release | trivial | new index migration is non-destructive |
| P1 | Confirm `.env` secrets are the rotated 64-hex values in every environment | trivial | done locally; verify deploy envs |
| P2 | Password policy min 6 → ≥10 | small | schema change only |
| P2 | Rate-limit farms/sensors/history or accept JWT-gated risk | small | in-memory pattern exists |
| P2 | Decide `app/ai/` legacy artifacts (148 MB h5 + trainers) — delete or archive | trivial | unreferenced since endpoint removal |
| P3 | `utils/weather.py` has no API route — wire `GET /api/weather?district=` or remove | small | module works; Redis optional |
| P3 | `utils/mlops.py` dead mock module — delete or implement real logging | trivial | unreferenced |
| P3 | MQTT: per-device auth / TLS if brokers are exposed beyond localhost | medium | currently trusted-localhost |
| P3 | Postgres test coverage (UUID/FK behaviour differs from SQLite) | medium | docker-compose `db` service exists |
| P4 | Token storage: localStorage → HttpOnly cookie + CSRF for production | medium | breaking change for frontend |
| P4 | Refresh tokens / logout revocation | medium | 24 h JWT currently irrevocable |
| P4 | Frontend pages for farms/sensors/history (APIs exist, UI doesn't) | large | dashboard IoT tab is still simulation |

## Verification summary

- 40/40 tests pass (20 ML + 14 backend + 6 model).
- Alembic upgrade verified on fresh DB (2 revisions).
- No mock/fabricated paths reachable; legacy endpoints return 404.
- Frozen datasets, models, and app architecture untouched.

## Files changed this audit

`api/auth.py` (rewrite: throttle, /me, pbkdf2), `api/history.py` (UUID fix),
`api/sensors.py` (ownership+ranges), `api/farms.py` (NEW), `schemas.py`
(UserSchema exclude), `models.py` (+4 indexes), `mqtt_service.py` (cleanup),
`__init__.py` (farms bp, CORS, security headers), `config.py` (prior phase),
`migrations/versions/b7c1d2e3f4a5_add_fk_indexes.py` (NEW),
`tests/test_backend_api.py` (NEW, 14 tests).

**STOPPED — no deployment. Awaiting owner approval.**
