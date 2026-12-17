# Report 50 — Production Deployment Readiness Report

**Phase:** 6, Task 6+8 · **Date:** 2026-12-17 · **Status: READY FOR OWNER-APPROVED DEPLOYMENT — not deployed**

## Environment / config audit

| Item | Status | Notes |
|---|---|---|
| `DATABASE_URL` | ✅ | `postgresql://` via env; `psycopg2-binary` in requirements; migrations run via `flask db upgrade` |
| Secret management | ✅ | `SECRET_KEY`/`JWT_SECRET_KEY` ≥32 chars required; prod refuses weak/missing; `.env` git-ignored; `render.yaml` uses `generateValue` |
| Migration procedure | ✅ | `render.yaml` buildCommand runs `flask db upgrade`; verified on fresh PG 15 |
| Weather API key | ✅ | `OPENWEATHER_API_KEY` env; real data only, honest unavailable status |
| MQTT broker | ⚠️ | plaintext localhost only — remote devices blocked pending TLS+ACLs (report 48) |
| TLS certs | ❌ missing | `backend/nginx/certs/` empty; nginx listens :80 only, HTTPS redirect commented out |
| Broker ACLs | ❌ not configured | required before remote MQTT (report 48) |
| App logs | ✅ | request logging in `__init__.py`; sensor/MQTT events logged without secrets |
| Health checks | ⚠️ partial | Flask `/api/health` exists; **nginx `location /health` returns static 'OK' without hitting Flask** — fix before relying on it for LB health checks |
| Error handling | ✅ | consistent JSON errors; no stack traces leaked; 503 for model/service unavailable |
| Backup/recovery | ❌ undocumented | **no backup procedure exists** — must be defined before real user data |

## Deployment config defects found (fix before deploy)

1. **nginx health check is fake** — `location /health { return 200 'OK'; }` never reaches Flask. Change to `proxy_pass http://flask_app/api/health;` or remove and rely on platform health check.
2. **Prometheus target wrong port** — `prometheus.yml` scrapes `api:5000` but gunicorn binds `:8000`. Fix target to `api:8000`.
3. **No HTTPS** — nginx :80 only; enable TLS certs + `return 301 https://...` when domain is ready. JWT in `localStorage` over HTTP is interceptable — **HTTPS is mandatory before real users**.
4. **CORS** — restricted via `CORS_ORIGINS` env; set it to the real frontend origin(s) in deploy env.
5. **Rate limiter is in-memory per-process** — gunicorn `--workers 4` multiplies limits ×4 and loses state on restart. Acceptable at current scale; revisit if abused.
6. **MQTT** — keep localhost-only until TLS+ACLs done (report 48).

## Pre-deploy checklist for owner

- [ ] Set `DATABASE_URL`, `SECRET_KEY`, `JWT_SECRET_KEY`, `OPENWEATHER_API_KEY`, `CORS_ORIGINS` in deploy env
- [ ] Run `flask db upgrade` against production PG (already proven on PG 15)
- [ ] Fix nginx health-check proxy + Prometheus port (items 1–2 above)
- [ ] Provision TLS cert, enable HTTPS redirect (item 3)
- [ ] Define DB backup procedure (item: currently none)
- [ ] Keep MQTT localhost-only; do remote devices only after TLS+ACLs
- [ ] Rotate any secrets that ever appeared in chat/logs

## Git working tree (documented, uncommitted)

29 changed/untracked entries — all Phase 3–6 work: backend API/service/model/migration/test files, `ml/`, `datasets/` (incl. reports 10–50), `docs/MASTER_AIML_REBUILD_PLAN.md`, `scripts/`, `notebooks/`. `.env` correctly absent. **No commit made — awaiting owner instruction.**

## Outstanding blockers

| Priority | Item |
|---|---|
| P1 | HTTPS/TLS not configured — required before real users (JWT in localStorage) |
| P1 | DB backup/recovery procedure undefined |
| P1 | nginx health check + Prometheus port defects (easy fixes, listed above) |
| P2 | Remote MQTT requires TLS+ACLs+per-device creds (report 48) |
| P2 | localStorage JWT → consider HttpOnly cookie+CSRF for production hardening |
| P3 | No farm-switcher UI (dashboard uses first farm); naive DateTime columns; in-memory rate limiter |

## Verdict

Application code, database layer, migrations, security posture, and test coverage are **production-ready for a single-region Flask+Postgres deployment behind HTTPS**. Deployment itself was **not performed** per instructions.
