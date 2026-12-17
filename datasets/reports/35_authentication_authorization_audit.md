# Report 35 — Authentication & Authorization Audit

Date: 2026-12-17

## Authentication flows

| Flow | Status | Notes |
|---|---|---|
| Register `POST /api/auth/register` | **Was broken → FIXED** | Schema required `password_hash` (always 400) AND `generate_password_hash` default `scrypt` is unavailable on this Python/OpenSSL build (always 500). Now: `pbkdf2:sha256`, email normalized lowercase, duplicate → 400. |
| Login `POST /api/auth/login` | Working | Generic "Invalid credentials" (no user enumeration). Now throttled: 10 attempts / 5 min / IP → 429. |
| JWT issue | Working | `create_access_token(identity=str(user.id))`, 24 h expiry. |
| JWT verify | Working | `flask_jwt_extended` validates signature + expiry; expired → 401 "token has expired", invalid → 401 "signature verification failed" (tested). |
| `/api/auth/me` | **NEW** | Returns id/email/full_name for the token user. |
| Logout | N/A by design | Stateless JWT — no server-side revocation. Documented limitation; 24 h expiry bounds exposure. |
| Password storage | `werkzeug` hash (pbkdf2:sha256) — salted, appropriate. Min length 6 (schema) — weak-ish; noted. |

## Authorization / tenant isolation

| Resource | Check | Result |
|---|---|---|
| Farms | `_get_owned_farm()` compares `farm.user_id` to JWT identity on EVERY farm/crop route | IDOR blocked — verified by tests (read/patch/delete/crops all 404 cross-user) |
| Sensor writes | `_owned_farm()` same check → 404 for foreign/missing farms | IDOR blocked (was fully open before) |
| Prediction history | `filter_by(user_id=uuid)` — users see only own rows | Isolated (was 500-broken, now fixed + tested) |
| ML predictions | JWT required; history rows keyed to caller | Isolated |
| MQTT ingestion | **No user context possible** — broker is trusted infrastructure; writes whatever `farm_id` the payload claims. Documented residual risk: anyone with broker access can write to any farm. Mitigation would need per-device credentials — out of scope. |

## IDOR test results (all verified)

- User1 → User2's farm GET/PATCH/DELETE/crops: **404** ✅
- User1 → User2's farm sensor POST: **404** ✅
- Cross-user farm list isolation: ✅
- No role system exists — single user role; admin functions absent (acceptable
  for portfolio scope; `/metrics` is Prometheus-standard and unauthenticated —
  noted: it exposes request counts only, no user data).

## Token storage & XSS

- JWT in `localStorage["agro_token"]` — readable by any XSS. No `HttpOnly`
  cookie flow exists. **Recommendation for production:** move to `HttpOnly;
  Secure; SameSite=Strict` cookie + CSRF token, or short-lived access token +
  refresh token. Acceptable for local/portfolio deployment; documented in
  report 36.
- No tokens/passwords in logs (verified: log lines contain method/URL/IP only).
