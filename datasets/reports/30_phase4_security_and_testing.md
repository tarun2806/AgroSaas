# Report 30 — Phase 4E/4G: Security Hardening & Testing

Date: 2026-12-17 · Status: COMPLETE

## Security review of the new ML surface

| Control | Implementation |
|---|---|
| Authentication | `@jwt_required()` on all 3 `/api/ml/*` endpoints; frontend sends Bearer token; 401 → re-login |
| Authorization | Endpoints are user-scoped; history rows keyed by JWT identity (UUID) |
| Input validation | Strict allow-list semantics: crop/state/season checked against model's fitted categories; year range 1990–2030; lags must be numeric ≥ 0; unknown-but-harmless extra JSON keys ignored, **leakage fields explicitly rejected** |
| Upload restrictions | Extension allow-list (jpg/jpeg/png/webp), 8 MB cap enforced *while reading* (`MAX_IMAGE_BYTES+1`), PIL `verify()` + RGB conversion — corrupt/polyglot files rejected before inference |
| Temp files | **None created** — image bytes stay in memory (`BytesIO`); nothing is written to disk or executed |
| Rate limiting | Per-user sliding window: 30 req / 60 s per endpoint family (`yield:` / `disease:` keys), in-memory `defaultdict(deque)` — returns 429 |
| Error handling | `ModelUnavailable` → 503; `ValueError` (bad image) → 400; unexpected → 500 with `logger.exception`; client gets generic message, internals stay in logs |
| Safe logging | Logs record exception text only — no image bytes, no tokens, no model paths in responses |
| Secrets | No secrets in code; JWT secret from env (`JWT_SECRET_KEY`); `.env` untouched |
| Model exposure | Artifacts served only via service layer; filesystem paths never appear in API responses |

### Notes / residual risks
- Rate limiter is per-process in-memory — fine for single-instance deployment;
  a multi-worker/multi-instance deploy would need Redis (the app already has a
  Redis cache path that falls back to in-memory).
- `JWT_SECRET_KEY` dev default is weak (`jwt-secret-key`, 16 bytes — PyJWT warns);
  must be set via env before any real deployment. Flagged in handover.
- Legacy endpoints `/api/yield/predict` and `/api/pest/detect` pre-date this phase
  and still contain heuristic/random logic (see report 31).
- First disease request loads MobileNetV3 weights (`weights="imagenet"`) — cached
  under `~/.keras` after first download; offline first-run would fail with 503.

## Testing — `backend/tests/test_ml_api.py` (15 tests, all pass, ~14 s)

Auth: 401 on all endpoints without token (3 tests).
Yield: options shape; valid predict; no-lag imputation path; unsupported crop,
state, bad year → 400; forbidden fields (`Annual_Rainfall`, `Fertilizer`,
`Production`, `yield_calc`) → 400; negative lag → 400 (9 tests).
Disease: missing image, bad extension, corrupt bytes → 400; **real end-to-end
inference** on a PlantVillage image → `Tomato___Late_blight`, conf 0.815,
correct plant/disease split (4 tests, incl. `slow`-marked live inference).

Existing suites: `ml/tests/test_models.py` — **6/6 pass** (no regression).

## HTTP verification (Flask test client, real artifacts)

```
POST /api/ml/crop-yield/predict  (no auth)      -> 401
GET  /api/ml/crop-yield/options  (auth)         -> 200, 49 crops / 30 states / 6 seasons
POST /api/ml/crop-yield/predict  Rice/Karnataka -> 200, predicted_yield=1.75, v1
POST .../predict crop=FakeCrop                     -> 400 validation failed
POST .../predict +Annual_Rainfall=500              -> 400 unsupported inputs
POST /api/ml/plant-disease/predict (no auth)     -> 401
POST .../predict leaf.jpg (Late blight)          -> 200, Tomato___Late_blight 0.815
POST .../predict corrupt bytes                   -> 400 invalid image
POST .../predict x.exe                            -> 400 unsupported type
```
