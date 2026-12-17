# 14 — Class Imbalance Audit (PlantVillage, 38 classes)

**Source:** `datasets/processed/plant_disease/class_distribution.csv` —
recomputed stats below. Imbalance ratio (max/min) = **36.2**.

## Distribution summary

- **Total valid images:** 54,305 across 38 classes.
- **Largest classes:** `Orange___Haunglongbing_(Citrus_greening)` 5,507;
  `Tomato___Tomato_Yellow_Leaf_Curl_Virus` 5,357; `Soybean___healthy` 5,090.
- **Smallest classes:** `Potato___healthy` **152**; `Apple___Cedar_apple_rust`
  **275**; `Peach___healthy` 360; `Raspberry___healthy` 371;
  `Tomato___Tomato_mosaic_virus` 373.
- **Median class size:** ~1,300 images; mean ~1,429.

## Interpretation

The imbalance is **structural to PlantVillage**, not a download defect:

- Healthy classes for some crops are under-photographed (e.g., only 152 healthy
  potato images vs ~1,000+ diseased).
- A few classes dominate (HLB citrus, TYLCV tomato, soybean healthy).
- Every class still has **≥152 images** — comfortably above the minimum needed
  for transfer-learning fine-tuning (typically ~100/class is workable with
  augmentation + class weights).

## Per-class adequacy

| Tier | Classes (examples) | Count range | Adequacy |
|---|---|---|---|
| Adequate | most disease classes | 500–5,500 | ✅ strong |
| Sufficient | healthy/minority classes | 275–500 | ✅ workable with weights+augmentation |
| Thin | `Potato___healthy` (152), `Apple___Cedar_apple_rust` (275) | 152–275 | ⚠️ usable but expect weaker metrics; report per-class |

## Recommended handling (no artificial duplication, no removals)

1. **Class-weighted loss** (inverse-frequency or sqrt-frequency weights) — primary.
2. **Stratified splits** so minority classes keep proportional representation
   in val/test (with min-count guard).
3. **Augmentation** during training (flip/rotate/color jitter) — increases
   effective diversity without duplicating files.
4. **Do NOT oversample by file duplication** — creates exact duplicates that
   leak across epochs; if oversampling is needed use augmentation-on-the-fly.
5. **Do NOT remove majority classes** — would discard real data.
6. Report **per-class precision/recall + macro-F1** so minority-class
   performance is visible, not hidden by accuracy.

## Residual risk

The thin classes (`Potato___healthy`, `Apple___Cedar_apple_rust`) will have
noisier metrics — their confidence intervals should be noted in the eval report.
