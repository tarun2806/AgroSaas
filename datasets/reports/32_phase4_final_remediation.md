# Report 32 — Phase 4 Final Remediation

Date: 2026-12-17 · Status: COMPLETE — no fabricated predictions remain reachable

## 1–3. Legacy endpoint audit & migration

Searched the entire repo for `/api/yield/predict`, `/api/pest/detect`,
`yield_bp`, `pest_bp`, and related symbols.

**Callers found:** none. Phase-4F already migrated the only consumers —
`dashboard.html` now calls `/api/ml/crop-yield/predict` and
`/api/ml/plant-disease/predict`; `login.html` calls `/api/auth/login`.
No scheduled jobs, services, or other blueprints referenced the legacy routes.

## 4–5. Obsolete implementations removed

Both blueprints were pure fabrication paths and were **deleted**, not just
unregistered:

- `backend/app/api/yield_bp.py` — deleted. It had **no `@jwt_required`** yet read
  the JWT identity, forced `USE_MOCK` on Render/Vercel, called `.predict()` on a
  joblib dict (guaranteed `AttributeError`), injected `random.uniform` noise, and
  returned **hardcoded `3.14` with HTTP 200** on any failure.
- `backend/app/api/pest.py` — deleted. `/detect` returned `random.choice` pest +
  `random.uniform(0.88–0.98)` confidence, mapped logits via `CLASSES[idx % 5]`,
  and degraded to a random pest + fake 0.85 confidence on error.
  `/recommendation` returned hardcoded advice with **placeholder phone numbers**
  (`1800-XXX-XXXX`) and had no callers.
- `app/__init__.py` — blueprint imports/registration removed;
  `/api/yield/*` and `/api/pest/*` now return **404** (verified by test).
- `app/schemas.py` — removed `YieldPredictionSchema` (only consumer was
  `yield_bp`; its fields didn't match any real model anyway).
- `/health` — `ai` field changed from the meaningless `mock`/`active`
  env-flag heuristic to `"integrated"`/`"unavailable"` based on actual artifact
  presence (`YIELD_BUNDLE`, `DISEASE_HEAD`).

**Result: every accessible prediction endpoint now runs genuine model inference
or returns an explicit error. No endpoint can return a fabricated prediction.**

## 6. JWT / secret audit

`backend/app/config.py` rewritten:

- `_secret()` helper: env value **must be ≥32 chars** or boot fails with
  `RuntimeError` — weak secrets can no longer be configured silently.
- **Production** (`FLASK_ENV=production`, `RENDER=1`, `VERCEL=1`): missing secret
  → app refuses to start. No defaults at all.
- **Development**: falls back to a random per-process `secrets.token_hex(32)` —
  never a publicly known key; JWTs simply invalidate on restart.
- Expiry: `JWT_ACCESS_TOKEN_EXPIRES = 24h` (unchanged); expired/invalid tokens
  already mapped to 401 via `expired_token_loader`/`invalid_token_loader`.
- Signature verification: enforced by `flask_jwt_extended` on every
  `@jwt_required()` route — verified by new tests (expired token → 401,
  tampered signature → 401, missing token → 401).
- **Root `.env` rotated**: `SECRET_KEY` (was 13 chars) and `JWT_SECRET_KEY`
  (was 16 chars — below PyJWT's recommended 32) replaced with fresh
  `secrets.token_hex(32)` values. Other secrets untouched.
- **Token storage**: JWT lives in `localStorage` — readable by any XSS payload.
  Acceptable for portfolio scope; flagged for production hardening (httpOnly
  cookie + CSRF would be the upgrade path). No tokens are logged or exposed.

## 7. Yield unit investigation

- Official Kaggle column definitions (report 16, verified): Area = hectares,
  Production = metric tons, **Yield = production per unit area → metric
  tons/hectare**.
- Empirical audit (report 09): `Yield` ≈ `Production/Area` for ~80% of rows;
  ~20% deviate >20% with **no clean unit-conversion factor** — source-data noise,
  not a unit bug. Coconut (~5000) suggests possible per-crop convention quirks.
- **Decision:** `unit` stays `null` in the API (not verified *per-row*), and
  `unit_note` now cites the official t/ha definition alongside the mixed-
  convention caveat. No fabricated unit is asserted.

## 8–9. Verification

- `backend/tests/test_ml_api.py`: **20/20 pass** (was 15; +5 new:
  expired token, tampered token, legacy endpoints 404 ×3-in-1, health `ai`,
  weak-secret rejection).
- `ml/tests`: **6/6 pass** — no regression.
- Real inference re-verified through the suite (yield 200 + disease
  `Tomato___Late_blight` @ 0.815).
- Frontend references checked: only `/api/ml/*` and `/api/auth/login` remain.

## Files changed

| File | Change |
|---|---|
| `backend/app/api/yield_bp.py` | DELETED (fake predictions) |
| `backend/app/api/pest.py` | DELETED (fake predictions + placeholder contacts) |
| `backend/app/__init__.py` | unregistered legacy blueprints; `/health` ai status |
| `backend/app/schemas.py` | removed dead `YieldPredictionSchema` |
| `backend/app/config.py` | strong-secret enforcement, no weak defaults |
| `backend/app/api/ml.py` | enriched `unit_note` (unit still null) |
| `backend/tests/test_ml_api.py` | +5 security/remediation tests |
| `.env` (repo root) | rotated weak SECRET_KEY / JWT_SECRET_KEY |

## Remaining notes for owner

- `CORS(app)` is fully open (pre-existing) — restrict origins before deployment.
- `localStorage` JWT — see §6.
- In-memory rate limiter — revisit at multi-instance scale.
- No deployment performed; awaiting review.
