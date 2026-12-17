# Report 41 — Weather Integration

Date: 2026-12-17 · Status: COMPLETE

## `backend/app/utils/weather.py` — rewritten

- **Two real provider calls:** `get_current(location)` → OpenWeather
  `/data/2.5/weather` (observations); `get_forecast(location, days)` →
  `/data/2.5/forecast` aggregated to **daily** min/max temp, rainfall sum,
  humidity, condition. `kind: "observation" | "forecast"` explicitly separates
  the two — never conflated.
- **No fabricated fallback.** The old `{temp:25, humidity:60, rainfall:0,
  status:'fallback'}` is gone. Every failure path returns
  `{"available": False, "status": "unavailable", "reason": ...}`.
- **Honesty:** results carry `fetched_at`; cache TTL is 30 min (current) /
  3 h (forecast). Expired entries are never served — provider is re-queried,
  and failure yields `unavailable`, so stale data can't pose as current.
- **Units:** metric — °C, %, mm rain, m/s wind (documented in module docstring).
- **Errors:** timeout 5 s; 429 → unavailable(retryable); 401 → bad key;
  404 → location not found; non-200/invalid JSON → unavailable. Missing
  `temperature_c` in a 200 response → unavailable (no partial fabrication).
- **Caching:** Redis (lazy connect now — no import-time connection attempt)
  with in-memory fallback; `/health`'s `weather_service.redis` property still
  reports cache backend.
- Removed dubious `rain.1h * 24` daily-rainfall extrapolation; current
  endpoint reports `rainfall_mm` = last-hour rain only (`rain.1h`), null when
  absent.

## `backend/app/api/weather.py` — NEW blueprint `/api/weather`

| Route | Auth | Params | Responses |
|---|---|---|---|
| `GET /current` | JWT | `location` (required, ≤100 chars) | 200 observation · 400 invalid · 503 unavailable |
| `GET /forecast` | JWT | `location`, `days` 1–5 (default 5) | 200 forecast · 400/503 same |

Both return the service dict verbatim — including `available:false` +
`reason` on provider failure. No invented values anywhere.

## Verified

- Mocked-provider tests: current success (temp/humidity/condition/fetched_at),
  forecast daily aggregation (min/max/rain sum across 3-hourly slots),
  provider-down → 503 with **no weather fields**, missing location → 400,
  unauthenticated → 401. (tests/test_weather_iot.py)
