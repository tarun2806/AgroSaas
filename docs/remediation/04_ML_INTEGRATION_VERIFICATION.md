# 04 — ML Integration Verification

## Status: FIXED AND TESTED (real inference verified end-to-end)

## Verified artifact chain (clean environment, py3.11)

| Component | Artifact | Status |
|---|---|---|
| Yield model | `ml/artifacts/crop_yield/yield_with_lags_imputed_gradient_boosting.joblib` + `model_metadata.json` | loads; real prediction returned (2.07 for Rice/Karnataka/Kharif/2021) |
| Disease head | `ml/artifacts/plant_disease/disease_head.joblib` + `features/class_index.json` | loads; 38 PlantVillage classes |
| Disease backbone | `ml/artifacts/plant_disease/backbone/mobilenet_v3_small_imagenet.h5` | loads OFFLINE via `weights=<path>` — no CDN download |

Disease inference verified on a real dataset image:
`Strawberry___healthy` @ 0.9999 confidence (first call ~137s incl. TF import;
warm inference is sub-second on CPU).

## Inference-path corrections

- Backbone weights: packaged `.h5` used; `ModelUnavailable` (→503) if absent.
  The unused `.keras` artifact remains in the repo as a training artifact —
  not on the inference path (documented, not deleted).
- No mock/random fallback exists anywhere; missing models → 503.

## Monitoring foundations added

Prometheus metrics on `/metrics` (already exposed):
- `agrosaas_predictions_total{model,kind,status}` — ok/error/unavailable/invalid_input
- `agrosaas_inference_seconds{model}` — latency histogram
- `agrosaas_history_write_failures_total{kind}` — persistence failures

Mock `app/utils/mlops.py` (fake drift detection) DELETED — it was unreferenced.

## Disclosures already surfaced in API responses (unchanged, verified)

- Yield: dataset-unit ambiguity note, state-level average caveat, lag
  imputation note.
- Disease: PlantVillage-domain confidence caveat, "not field-validated" note.

## Remaining gaps (honest)

- No prediction-feedback loop (actual yields/disease outcomes not collected).
- No drift detection — removed the mock; real drift monitoring is future work.
- No uncertainty intervals for yield (point estimate only).
- Disease `.keras` artifact unused — candidate for cleanup, kept for now.
