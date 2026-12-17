# 02 — Backend & Database Fixes

## Status: FIXED AND TESTED

## Fixes

### A. Prediction-history JSON serialization (P0 data-loss bug)

- Root cause: missing lag inputs stored as `float("nan")` inside the JSON
  `inputs` column. SQLite tolerates it; PostgreSQL JSONB rejects `NaN` →
  insert raised → caught → history silently lost while prediction returned 200.
- Fix (`app/api/ml.py`): non-finite lag inputs (`nan`, `inf`, `-inf`,
  `Infinity`, numeric overflow) now rejected with 400; missing lags persist
  as JSON `null`.
- History write failures now increment
  `agrosaas_history_write_failures_total{kind}` Prometheus counter and log a
  warning (no silent loss without a metric).
- Tests: `test_yield_predict_rejects_nonfinite_lag`,
  `test_yield_history_lags_are_json_safe` (asserts stored JSON contains only
  nulls and round-trips through `json.dumps`).

### B. Prediction classification

- Disease predictions now stored as `prediction_type="disease"` (was `"pest"`).
- `/api/history/` normalizes legacy `"pest"` rows to `"disease"` on read —
  existing records remain compatible.
- Test: `test_history_normalizes_legacy_pest_type`,
  disease inference test asserts stored type.

### C. Farm management

- `total_area` now rejects NaN/±Infinity on create AND update
  (`math.isfinite` check — `nan <= 0` is `False` and previously passed).
- New nullable `latitude`/`longitude` columns (migration
  `e5f6a7b8c9d1`) with range validation (-90..90 / -180..180) on
  create/update; exposed in farm payloads.
- Ownership enforcement unchanged (404 for foreign farms — no existence leak).
- Tests: `test_farm_area_rejects_nonfinite`,
  `test_farm_coordinates_validation`.

### D. Crop management — completed

- New endpoints: `PATCH /api/farms/<farm>/crops/<crop>` and
  `DELETE /api/farms/<farm>/crops/<crop>` (ownership + farm-scoping enforced;
  invalid UUID → 404).
- Tests: `test_crop_update_delete` (incl. cross-user 404s).

### E. Readiness endpoint

- `GET /ready`: DB connectivity required (503 otherwise); reports ML
  availability as informational — ML is optional per vision.
- `/health` unchanged (process health + dependency status).
- Test: `test_ready_endpoint`.

### F. Schema additions (additive, non-destructive)

- `users.role` (default 'farmer') — groundwork for admin gating.
- `farms.latitude`, `farms.longitude`.
- `weather_snapshots` table (see 06).
- Migration `e5f6a7b8c9d1` hand-written (autogenerate on SQLite emits false
  CHAR→UUID diffs); verified upgrade-from-head AND fresh-database paths,
  plus downgrade/upgrade round-trip on SQLite.

## Test totals

Backend: 70 passed (was 56). ML artifact tests: 6 passed.
