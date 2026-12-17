# Report 29 — Phase 4F: Frontend Integration

Date: 2026-12-17 · Status: COMPLETE · Design preserved (same Tailwind/glass layout)

## What changed

### `backend/app/templates/v2/login.html`
- Removed the simulated login (`setTimeout` → redirect).
- Now POSTs `{email, password}` to the **existing** `POST /api/auth/login`, stores
  `access_token` in `localStorage["agro_token"]`, redirects to `/`.
- Shows server error text on 401/400; disables button during request.

### `backend/app/templates/v2/dashboard.html`
- **Auth guard:** `window.onload` calls `requireAuth()` — no token → redirect `/login`.
  All API calls attach `Authorization: Bearer <token>`; a 401 anywhere clears the
  token and returns to `/login`.
- **Yield view:**
  - Dropdowns are now populated from `GET /api/ml/crop-yield/options` — the 49 crops,
    30 states and 6 seasons the model actually supports (previously hardcoded fake
    lists of ~30 crops/14 states).
  - Season select now offers the real model seasons (Autumn, Kharif, Rabi, Summer,
    Whole Year, Winter) instead of the cosmetic Kharif/Rabi/Zaid grouping.
  - Added a **Crop Year** input; "Last Year Yield" now maps to the `yield_lag1`
    lag feature. District select kept (district is not a model feature; states
    without district data show "District data unavailable").
  - `handlePredict()` fake `setTimeout` ("ESTIMATED: 5.4 T/Ha") **removed** — now a
    real `POST /api/ml/crop-yield/predict` with loading state, client-side
    required-field validation, server error display (including per-field
    validation details), and a result card showing predicted yield, model
    name/version/mode, timestamped metadata and the API's limitations/unit note.
- **Pest view:**
  - Upload now POSTs multipart to `POST /api/ml/plant-disease/predict` **with auth**
    (previously `/api/pest/detect` with no token).
  - Result card shows plant + disease/healthy status, model confidence (labelled as
    model confidence, not guaranteed accuracy), model version, and limitations.
  - **Fake fallback removed** — the old catch-block fabricated "Stem Borer
    (Fallback)". Errors now show an explicit "Diagnosis Unavailable" state.

## What was NOT changed
- Layout, colors, glassmorphism, nav, IoT simulation tab, dashboard chart — untouched.
- No new dependencies; vanilla JS only.
- Legacy blueprints (`/api/yield/predict`, `/api/pest/detect`) still exist but are
  no longer called by the UI (see report 31, known issues).

## Manual verification
- Login → token stored → dashboard loads options (49 crops / 30 states / 6 seasons).
- Yield predict returns real model output; error paths tested in report 30.
