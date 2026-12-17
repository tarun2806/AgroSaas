# 26 — Phase 3 Final Summary

**Date:** 2026-12-17 · Both models trained, evaluated, registered. No app code touched.

## Crop yield prediction — `ml/crop_yield/`

- **Task:** pre-season yield forecast (Mode A), target `Yield` quintal/ha.
- **Features:** Crop, State, Season, Crop_Year + 4 lagged features
  (yield/rainfall/fertilizer/pesticide lag1, 91.5% coverage, median-imputed
  with missingness indicators). Same-season totals & Production/Area excluded.
- **Experiments:** 10 runs (2 missing-value strategies × 5 models) on frozen
  temporal split; validation-only selection.
- **Winner:** GradientBoostingRegressor (with-lags strategy).
- **Test metrics (2017–2020, n=3,026, evaluated once):**
  MAE **8.72** · RMSE 107.1 · R² **0.985** · median AE 0.44.
- **Error analysis:** error concentrated in "Whole Year" season (MAE 53.5),
  Coconut (unit inconsistency, MAE 911), small states (Goa, Puducherry).
  Per-season MAE 0.5–1.4 — genuinely strong where units are consistent.
- **Artifacts:** `ml/artifacts/crop_yield/` · registry v1 · reports 22–23.

## Plant disease classification — `ml/plant_disease/`

- **Task:** 38-class PlantVillage color classification, frozen group-constrained split.
- **Approach:** MobileNetV3Small (ImageNet) frozen backbone → 576-d GAP features
  → LogisticRegression head. End-to-end fine-tuning attempted (5 documented
  experiments incl. two failure modes) — not justified on CPU; see report 24.
- **Test metrics (n=8,131, evaluated once):**
  accuracy **0.848** · macro-F1 **0.806** · macro-recall 0.800.
- **Weak spots:** Potato___healthy (F1 0.45, n=22), Early/Late blight
  confusion — consistent with documented class-imbalance limits.
- **Artifacts:** `ml/artifacts/plant_disease/` (features cache, head, metrics,
  confusion matrix, per-class reports) · registry v1 · reports 24–25.

## Experiments & tracking

- Every run logged: `ml/crop_yield/experiments/*.json|csv`,
  `ml/plant_disease/experiments/*.csv|json`, Keras CSVLogs, train.log.
- Local JSON registry: `ml/artifacts/registry/{crop_yield,plant_disease}.json`.
- Seeds: 42 everywhere; env captured in `model_metadata.json`/registry.

## Tests

`python -m pytest ml/tests/` — **6/6 pass**: schema, preprocessing fit/transform,
model reload + inference, split integrity, group constraint, artifact presence.

## Hardware / reproducibility

Intel i9-9880H, 16 GB, CPU-only, TF 2.16.2, sklearn 1.6.1, Python 3.9.
Reproduce via `ml/README.md`. Feature cache makes disease re-runs fast.

## Known issues

- Disease val acc plateaued ~32% end-to-end; feature-head reached 83% —
  GPU fine-tuning could push higher (documented, not hidden).
- PlantVillage licence = non-commercial portfolio only; field-validation set
  still to be acquired (approved, independent).
- Yield "Whole Year" season and Coconut unit quirk remain documented limitations.

## Recommended next phase

Phase 4 (per MASTER_AIML_REBUILD_PLAN): serve both models behind a clean
inference API + minimal UI, add the real-field disease validation set,
MLflow persistence, then Phase 5–7 (security hardening → Render deploy).

**STOP — awaiting owner review before application integration.**
