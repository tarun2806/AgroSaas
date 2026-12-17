# Report 31 — Phase 4 Final Handover

Date: 2026-12-17 · Status: INTEGRATION COMPLETE — awaiting owner review before deployment

## Delivered

Both Phase-3 models are live behind authenticated Flask endpoints and wired into the
existing UI. No retraining, no test-set re-evaluation, no fabricated predictions.

| Component | Artifact / file | Version |
|---|---|---|
| Yield model | `ml/artifacts/crop_yield/yield_with_lags_imputed_gradient_boosting.joblib` | v1 |
| Disease model | `ml/artifacts/plant_disease/disease_head.joblib` + MobileNetV3Small ImageNet backbone | v1 |
| Service | `backend/app/services/ml_service.py` | — |
| API | `backend/app/api/ml.py` (`/api/ml/*`) | — |
| Frontend | `templates/v2/dashboard.html`, `v2/login.html` | — |
| Tests | `backend/tests/test_ml_api.py` — **15/15 pass**; `ml/tests` — **6/6 pass** |

## Verified acceptance criteria

- ✅ Both models load (lazy singletons) and return genuine predictions — verified
  over real HTTP (test client): yield 1.75 for Rice/Karnataka/Kharif/2021;
  disease `Tomato___Late_blight` @ 0.815.
- ✅ Both APIs work with JWT; 401 without.
- ✅ Frontend yield + disease pages call the real APIs; fake `handlePredict`
  ("ESTIMATED: 5.4 T/Ha") and pest "Stem Borer (Fallback)" removed; simulated
  login replaced with real `/api/auth/login`.
- ✅ Validation: supported-category checks, forbidden leakage fields, lag
  imputation via training-fitted pipeline, image type/size/corruption checks.
- ✅ No fake prediction paths in the **new** code; rate limiting (30/60s/user),
  in-memory-only image handling, no secrets/paths exposed.
- ✅ Existing features preserved (layout, nav, IoT tab, district picker).

## Known issues / honest limitations

1. **Legacy endpoints still exist.** `/api/yield/predict` (heuristic + hardcoded
   3.14 fallback) and `/api/pest/detect` (random/mock) are unchanged — the UI no
   longer calls them, but they still respond if hit directly. Recommend either
   removing them or gating behind a flag in a follow-up; left untouched per
   "do not break existing features".
2. **Yield unit unresolved** — API returns `unit: null` + explanatory note
   (report 09); values are dataset-native units, to be treated as relative.
3. **Disease domain gap** — PlantVillage-controlled accuracy (test acc 0.848)
   will be lower on real field photos; the real-field validation set approved in
   Phase 2 is still pending. Response payloads carry this caveat.
4. **Disease first-call latency** — MobileNetV3 weights download on first load
   (~/.keras cache); subsequent inferences are fast. Offline first-run → 503.
5. **JWT secret** — dev default is weak; set `JWT_SECRET_KEY` (≥32 bytes) via env
   before deployment. PyJWT already warns about key length.
6. **Rate limiter is in-memory** — per-process; revisit if scaling to
   multi-worker/multi-instance (Redis path exists in the app already).
7. **`PredictionHistory` writes are best-effort** — failures are logged/rolled
   back and never break a prediction (seen in tests when the table is absent).
8. **Frontend session** — token in `localStorage` (XSS-exposed); acceptable for
   portfolio scope, noted for production hardening.

## Reproduce

```bash
cd backend && ../venv_agro/bin/python -m pytest tests/test_ml_api.py -q   # 15 tests
cd .. && venv_agro/bin/python -m pytest ml/tests -q                        # 6 tests
# run app: cd backend && ../venv_agro/bin/python run.py   (port 5001)
```

## Recommended next steps (owner decision)

1. Review UI flow end-to-end in a browser (login → yield → disease).
2. Decide fate of legacy `/api/yield/predict` + `/api/pest/detect`.
3. Acquire the approved real-field image set and measure field accuracy.
4. Set strong `JWT_SECRET_KEY`/`SECRET_KEY` env vars before any deployment.
5. Optionally: rate-limit via Redis, add API docs page, refresh-token flow.

**STOPPING here per instructions — no deployment performed. Awaiting owner review.**
