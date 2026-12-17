# 08 — Remaining Issues & Owner Decisions

## Partially implemented

| Item | State |
|---|---|
| HttpOnly-cookie session + CSRF | Deferred — localStorage JWT still used; requires frontend session redesign. Owner decision needed. |
| Shared (Redis) rate limiting | In-memory per-worker limiters remain; Redis optional in compose. Multi-worker deployments have N× effective limits. |
| JWT revocation | Stateless 24h tokens; no denylist. `/logout` discards client-side only. |
| Admin dashboard | `users.role` column added; no admin UI/endpoints yet (was out of remediation scope — vision item remains open). |
| Real drift detection / feedback loop | Mock mlops.py deleted; no replacement yet. Needs outcome collection design. |
| Yield uncertainty intervals | Point estimates only. |
| Field validation of models | PlantVillage ≠ field accuracy; disclosed in API responses, not resolved. |

## Blocked by external configuration

- OpenWeather API key required for live weather (honest `available:false`
  otherwise — verified).
- MQTT broker not provisioned (optional by design).
- Render deployment itself not performed (per instructions).

## Requires owner decision

1. **Session architecture**: keep localStorage JWT vs migrate to
   HttpOnly cookies + CSRF tokens.
2. **Admin role**: `role` column exists; define admin capabilities/UI.
3. **Disease `.keras` artifact**: unused on inference path — keep or remove.
4. **Password policy**: min 8 now enforced; consider breach-list checks.
5. **Compose nginx TLS**: add certs if compose is ever exposed publicly.
6. **Old audit doc claims**: `docs/audit/*` and `ULTIMATE_PROJECT_REPORT.md`
   contain aspirational/over-claimed content; recommend marking them
   historical rather than rewriting (audit trail preserved).

## Known test-infra debt

- Test modules share `/tmp/agro_test_*.sqlite` paths via
  `os.environ.setdefault` — first importer wins, so modules can share one
  DB file. Works today (tests are order-tolerant after fixes) but proper
  per-module isolation (tmp_path fixtures) is recommended future work.
- `@pytest.mark.slow` is unregistered (warning only) — register in
  pytest.ini when convenient.
