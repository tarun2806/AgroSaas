# 07 — Test Results

All commands run locally on 2026-12-17 against the working tree.

## Backend suite — `cd backend && python -m pytest tests -q`

**70 passed**, 0 failed (~64s). Includes new regression tests:

- `test_yield_predict_rejects_nonfinite_lag` (nan/inf/Infinity → 400)
- `test_yield_history_lags_are_json_safe` (nulls in stored JSON)
- disease history asserts `prediction_type="disease"`
- `test_crop_update_delete` (PATCH/DELETE + cross-user 404)
- `test_farm_area_rejects_nonfinite`, `test_farm_coordinates_validation`
- `test_ready_endpoint`, `test_history_normalizes_legacy_pest_type`
- `test_change_password`, `test_logout_and_register_page`
- `test_weather_current_by_coordinates`, `test_weather_snapshot_persisted`
- `test_recommendations_requires_farm`, `test_recommendations_scoped_to_user`
- `test_mqtt_not_started_on_import` (opt-in gate verified both ways)

## ML artifact suite — `python -m pytest ml/tests -q`

**6 passed** (frozen schema, preprocessor, model reload, split manifest,
group constraint, artifact presence).

## Migration verification

- Fresh SQLite DB: `upgrade()` to head `b9bff4e1e57c` — all 7 tables incl.
  `weather_snapshots`, `users.role`, `farms.latitude/longitude`. PASS
- Incremental upgrade from `d5e6f7a8b9c0` (pre-change head). PASS
- Downgrade→upgrade round-trip on SQLite. PASS
- PostgreSQL: upgrade tested in CI job (postgres:15 service); local PG run
  not repeated here — CI is the gate.

## Clean production-dependency verification

Fresh `python3.11` venv installing ONLY `requirements.txt` +
`requirements-inference.txt`: `create_app()` boots, `/health`+`/ready` 200,
yield predict returns real value, disease predict on real image returns
correct class using packaged backbone weights (no downloads).

## Not executed

- Docker image build locally (covered by CI `docker-build` job).
- PostgreSQL integration run locally (covered by CI `migrations` job).
- Frontend visual/responsive pass (JS syntax checked via `node --check`).
- Live MQTT broker round-trip (no broker provisioned; handler unit-tested).
