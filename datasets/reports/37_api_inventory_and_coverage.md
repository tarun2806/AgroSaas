# Report 37 — API Inventory & Coverage

Date: 2026-12-17 · All routes verified against `create_app` registrations.

## Page routes (home_bp, no prefix)

| Method | Path | Purpose | Auth | Validation | DB | Errors | Tests |
|---|---|---|---|---|---|---|---|
| GET | `/` | dashboard.html | client-side JWT guard | — | — | 404/500 handlers | headers test |
| GET | `/login` | login.html | — | — | — | — | — |

## Auth (`/api/auth`)

| Method | Path | Purpose | Auth | Validation | DB | Errors | Tests |
|---|---|---|---|---|---|---|---|
| POST | `/register` | create user | — | marshmallow (email, pw≥6) | INSERT users | 400 dup/validation, 500 generic | ✅ register+login |
| POST | `/login` | JWT issue | — | email+password | SELECT users | 401 invalid, 429 throttled | ✅ |
| GET | `/me` | current user | JWT | UUID coerce | SELECT users | 401/404 | ✅ |

## Farms (`/api/farms`) — NEW this audit

| Method | Path | Purpose | Auth | Ownership | DB | Tests |
|---|---|---|---|---|---|---|
| GET | `/` | list own farms | JWT | filter user_id | SELECT | ✅ isolation |
| POST | `/` | create farm | JWT | user_id=JWT | INSERT | ✅ + validation |
| GET | `/<id>` | farm + crops | JWT | `_get_owned_farm` | SELECT | ✅ IDOR 404 |
| PATCH | `/<id>` | update farm | JWT | same | UPDATE | ✅ |
| DELETE | `/<id>` | delete farm+crops+sensors | JWT | same | DELETE×3 | ✅ |
| GET | `/<id>/crops` | list crops | JWT | same | SELECT | ✅ |
| POST | `/<id>/crops` | add crop | JWT | same + ISO date | INSERT | ✅ |

## ML (`/api/ml`) — Phase 4

| Method | Path | Purpose | Auth | Validation | Tests |
|---|---|---|---|---|---|
| GET | `/crop-yield/options` | supported categories | JWT | — | ✅ |
| POST | `/crop-yield/predict` | yield forecast | JWT | categories, year, lags, forbidden fields, rate limit | ✅ 9 tests |
| POST | `/plant-disease/predict` | image diagnosis | JWT | ext/size/PIL/rate limit | ✅ 4 tests |

## Sensors (`/api/sensors`)

| Method | Path | Purpose | Auth | Validation | DB | Tests |
|---|---|---|---|---|---|---|
| POST | `/data` | record reading | JWT | farm ownership, numeric ranges | INSERT sensor_data | ✅ own/IDOR/range/auth |

## History (`/api/history`)

| Method | Path | Purpose | Auth | DB | Tests |
|---|---|---|---|---|---|
| GET | `/` (strict_slashes=False) | own predictions (latest 200) | JWT | SELECT filtered user_id | ✅ |

## Infra

| Method | Path | Purpose | Auth |
|---|---|---|---|
| GET | `/health` | status (db, ai artifacts, cache) | none — booleans only |
| GET | `/metrics` | Prometheus | none — counts only |

## Removed (verified 404)

- `POST /api/yield/predict` — was fake (random/3.14 fallback)
- `POST /api/pest/detect`, `GET /api/pest/recommendation` — were fake
  (random classes, placeholder phone numbers)

## Coverage gaps (documented, not fabricated)

- No weather API route exists (`weather_service` only feeds `/health` cache
  status) — weather module is currently dead code from the API surface.
- No notifications/recommendation module implemented.
- No user-facing farm→sensor→dashboard data APIs beyond what's listed; the
  dashboard's IoT tab is a labelled simulation, not backed by these APIs.
- No pagination on history beyond `LIMIT 200`; farms/crops lists unpaginated
  (small-N acceptable).
