# Report 36 — Backend Security Audit

Date: 2026-12-17

## Findings & dispositions

| Area | Finding | Disposition |
|---|---|---|
| Secrets | `SECRET_KEY`/`JWT_SECRET_KEY` had 13/16-char defaults → rotated `.env` to 64-hex; config now **requires ≥32 chars**, refuses boot in production without env secrets, dev gets random per-process key | FIXED (Phase-4 rem.) |
| CORS | `CORS(app)` was fully open (`*`) | FIXED — now `CORS_ORIGINS` env, default `localhost:5001`/`127.0.0.1:5001`; foreign origins get no `Access-Control-Allow-Origin` (tested) |
| Security headers | None existed | FIXED — `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy` on every response (tested) |
| SQL injection | All DB access via SQLAlchemy ORM/parameterized queries — no raw SQL with interpolation found | PASS |
| XSS | Templates render server-side with no `|safe` on user data; API returns JSON only; frontend uses `innerText` (not `innerHTML`) for API values — except button labels which contain no user data | PASS (innerText usage verified) |
| CSRF | JWT-in-header auth (not cookies) → CSRF not applicable today; **would become required if moving to cookie auth** | Noted |
| File upload | Disease endpoint: ext allow-list, 8 MB cap, PIL verify+RGB, in-memory only, no disk writes/execution | PASS (Phase-4) |
| Path traversal | No file-serving endpoints; templates fixed names | PASS |
| Info exposure | `/health` exposes only status booleans; `/metrics` Prometheus counts; error handler returns `str(e)` **only in debug**; sensors now generic 500 | PASS |
| Rate limiting | ML API: 30 req/60 s/user in-memory; **login: 10/5 min/IP (NEW)**; farms/sensors/history unthrottled — low-risk read/write APIs behind JWT | Partial — acceptable; Redis-backed limiter recommended at scale |
| Password policy | min 6 chars only | Weak — noted; recommend ≥10 + breach check later |
| Secrets in VCS | `.env` is git-ignored? **Verify** — `.env` sits at repo root with live secrets | ACTION for owner: confirm `.env` in `.gitignore` |
| MQTT | Broker on `localhost:1883` plaintext, no auth; payload `farm_id` trusted | Documented residual — device-network concern |
| Dependency risk | `paho-mqtt`, `redis`, `requests` pinned? `requirements.txt` unpinned versions | Noted |

## `.env` gitignore check
