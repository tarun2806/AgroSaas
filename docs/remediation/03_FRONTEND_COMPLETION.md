# 03 — Frontend Completion

## Status: FIXED (code-level); visual/responsive verification PARTIAL

## What changed (`backend/app/templates/v2/`)

### New: `register.html` + `/register` route
- Full-name/email/password/confirm form → `POST /api/auth/register` →
  redirect to `/login`. Client-side confirm-match + server error display.

### `login.html`
- Unchanged (already real auth); its `/register` link now resolves.

### `dashboard.html`

**Removed hardcoded data (all verified gone):**
- "4.8 T/Ha" predicted yield, "12% Increase", "LOW" pest risk, "28°C"
  Bengaluru badge, "Tarun S" identity, "Karnataka, India", static "Regional
  Insights" paragraph, hardcoded chart series `[42,45,...62]`.

**Now live:**
- User card ← `GET /api/auth/me` (name + generated avatar).
- Header weather badge ← `GET /api/weather/current` (farm location or
  lat/lon; honest "unavailable" states).
- Stat cards: Total Farms, Active Crops (from `/api/farms/`),
  Latest Yield Prediction + Disease Detections (from `/api/history/`).
- Chart: yield predictions from history; explicit empty state when <2 points.
- Weather & Insights card: real weather text + rule-based recommendations
  from `GET /api/recommendations/` (each tagged with its data source).
- Sidebar: Logout (clears token → `/login`, calls `/api/auth/logout`) and
  Change Password (`POST /api/auth/change-password`).

**New views:**
- *My Farms*: add farm (name/location/area/soil/lat/lon), list with crops,
  add/delete crop, edit farm (prompt-based), delete farm with confirm.
- *Prediction History*: table of last 100 records — date, type badge
  (yield/disease), result, confidence, inputs summary; empty state.

**Renames:** "Pest Analysis" → "Plant Disease Detection" (nav + view title);
dashboard card now "Disease Detections". Disease view already used accurate
terminology and honest confidence/limitation messaging.

## Honest-empty-state policy

Every widget renders "—", "No predictions yet", or an explicit unavailable
message when its API returns nothing — no invented values anywhere.

## Backend additions supporting the UI

- `POST /api/auth/change-password` (current-password verified, min 8 chars)
- `POST /api/auth/logout` (stateless JWT — client discards token; endpoint
  documented as such)
- `GET /api/recommendations/` (rule-based, source-tagged; see 06)
- Weather endpoints accept `farm_id`, `lat`, `lon`
- Register password policy raised to min 8 (`schemas.py`)

## Tests

`test_change_password`, `test_logout_and_register_page`,
`test_recommendations_*`, `test_weather_current_by_coordinates`,
`test_weather_snapshot_persisted` — all passing (70 total).

## NOT fully verified

- Visual/responsive check (desktop/tablet/mobile) not performed — no browser
  session was run against a live server. JS syntax validated with
  `node --check`. Manual UI pass recommended before release.
- HttpOnly-cookie session migration NOT done — localStorage JWT retained
  (documented transition; CSRF not applicable to Bearer-token API calls but
  token theft via XSS remains a known limitation).
