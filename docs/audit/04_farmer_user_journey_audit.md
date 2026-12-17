# 04 — Farmer User Journey Audit

**Audit date:** 2026-12-17 · Each step verified against code; "works" means frontend→backend→DB→response.

## Intended workflow vs reality

| # | Step | Exists? | Works end-to-end? | Evidence / gap |
|---|---|---|---|---|
| 1 | Register | API only | **No** — no register page; `/register` 404s | `home.py` has only `/` and `/login`; login.html links to `/register` |
| 2 | Login | Yes | **Yes** | login.html → `POST /api/auth/login` → JWT in localStorage → `/`. Verified by tests. No logout anywhere. |
| 3 | Create farm | API only | **No UI** | `POST /api/farms/` works (tested); dashboard only *reads* farms[0] for weather/sensors — never offers creation |
| 4 | Add farm info (location/area/soil) | API only | **No UI** | PATCH exists; Farm lacks lat/lon fields — weather uses free-text `location` |
| 5 | Manage crops | API only, minimal | **No UI** | POST/GET crops under farm; no update/delete; no season/harvest fields |
| 6 | Weather info | API + partial UI | **Partial** | `/api/weather/current` real; dashboard calls it with `farms[0].location` or "Bengaluru" fallback and writes result into the *sensors* view's summary element — header badge stays hardcoded "Bengaluru: 28°C"; forecast endpoint unused |
| 7 | Yield prediction | Yes | **Yes (API+form)** | Form → `/api/ml/crop-yield/options` populates state/season/crop; predict returns real GBM output + model version + limitations; persisted to history. District & area inputs ignored. Result is state-level average, not farm-specific |
| 8 | Upload leaf image → disease | Yes | **Yes** | Upload → `/api/ml/plant-disease/predict` → class, confidence, top_k, healthy/disease status, limitations. No treatment advice, no image stored, history labeled `"pest"` |
| 9 | Agricultural recommendations | — | **No** | No recommendation content anywhere; only model `limitations` text |
| 10 | Historical info | API only | **No UI** | `GET /api/history` works; nothing renders it |
| 11 | Account/farm management | API only | **No UI** | No profile page, no farm switcher (dashboard always uses `farms[0]`), no logout, no password management |
| 12 | Sensor data (optional) | API + partial UI | **Partial** | Sensors view shows real latest readings + online status for farms[0]; **no way to register a sensor via UI** (API-only); firmware incompatible with MQTT contract |

## Journey verdict

- **Steps that work end-to-end:** login → yield predict → disease diagnose → view sensor latest (if data exists).
- **Steps blocked by missing UI:** register, farm CRUD, crop management, history, account management, sensor registration.
- **Broken UX details:** `/register` dead link; hardcoded identity/weather/stats make the dashboard *look* personalized while being fake; farm context is invisible to predictions (a farmer with 3 farms sees the same state-level number regardless).
- **Auth/data isolation:** correct — every farm-scoped route enforces ownership; predictions are user-scoped.

**Bottom line:** the *intelligence* journey (predict, diagnose) works; the *farmer* journey (onboard, manage land/crops, review history, get advice) is mostly API-only.
