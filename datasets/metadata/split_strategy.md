# Dataset Split Strategy (proposal — not yet frozen)

Splits are NOT generated yet: freeze only after duplicate/quarantine decisions are made (see notes). This document records the intended protocol.

## Crop yield

- **Primary: temporal** — rolling-origin / leave-future-years-out
  - Train on years <= Y, validate on Y+1..Y+k, test on the most recent held-out years (e.g., last 20% of 1997-2020 range). Rationale: the product predicts FUTURE yield; random splits leak year-level trends and climate shifts.
  - Proposed: train <=2012, val 2013-2016, test 2017-2020 (final boundary tuned after leakage review; state-year clusters must not straddle splits).
- **Secondary: geographic** — leave-one-state-out / GroupKFold by State
  - Secondary robustness check: can the model generalize to an unseen state? Reported separately, not merged with temporal metrics.
- Group column: ['State', 'Crop_Year']

Notes:
- Rows within a state-year are correlated (shared weather/fertilizer totals) — random row splits are INVALID.
- Zero-yield rows (is_zero_yield=1) kept but sensitivity-tested: report metrics with and without them.
- Yield outliers (is_yield_outlier=1) retained; report metrics with/without.
- Fertilizer/Pesticide temporal-availability unresolved — if excluded, splits unchanged; document final feature list before split freeze.

## Plant disease images

- **Primary: stratified** — StratifiedGroupKFold-style manual split
- Ratio: 70/15/15 stratified, group-constrained

Rules:
- Exact-duplicate groups (MD5, duplicate_groups.csv) MUST land in a single partition — assign by group, not by file.
- Cross-class duplicate groups (same image under 2 labels): quarantine or canonical-class assignment BEFORE splitting — decision required at training.
- Perceptual near-duplicates not yet clustered — run near-dup detection (e.g., pHash sample) before freezing splits; group near-dups together.
- Proposed ratio: 70/15/15 train/val/test stratified by class; minority classes get proportionally fewer test images — enforce min-count per class.
- A held-out REAL-FIELD set (PlantDoc or owner-collected) is reserved entirely for final evaluation — never used in train/val/test.

## Reproducibility

- All scripts accept fixed seeds; randomness only via random.Random(SEED) or np.random.seed(SEED).
- Splits saved as explicit CSV manifests (image paths / row ids) before training — the manifest IS the split; never re-split from scratch.
- Same raw input + same config => byte-identical processed outputs.