# 25 — Plant Disease: Final Evaluation

**Date:** 2026-12-17 · **Model:** MobileNetV3Small (frozen) + LogisticRegression head
· **Test:** untouched partition, evaluated exactly once (n=8,131)

## Test metrics

| Metric | Value |
|---|---|
| Accuracy | **0.848** |
| Macro F1 | **0.806** |
| Weighted F1 | 0.847 |
| Macro precision | 0.814 |
| Macro recall | 0.800 |

Validation (used for model selection): acc 0.829 / macro-F1 0.786.
Test ≈ val → no evidence of split leakage or overfitting to val.

## Per-class highlights (`test_per_class.csv`, `test_classification_report.csv`)

**Best classes:** Orange___Haunglongbing (F1 0.967, n=826),
Corn Common_rust (0.952), Tomato___healthy (0.950).

**Worst classes:**

| Class | F1 | Support |
|---|---|---|
| Potato___healthy | 0.450 | 22 |
| Tomato___Early_blight | 0.507 | 150 |
| Apple___Apple_scab | 0.548 | 94 |
| Tomato___Septoria_leaf_spot | 0.644 | 265 |
| Tomato___Late_blight | 0.663 | 286 |

Pattern is exactly as predicted in reports 14–15: the thinnest class
(`Potato___healthy`, 152 train imgs) performs worst, and the
Early/Late blight + Septoria confusions are the known hard cases.
Healthy-vs-diseased within a crop is generally easier than disease-vs-disease.

## Diagnostics

`test_diagnostics.png` (confusion matrix), `test_f1.png` (per-class F1),
`test_confusion_matrix.csv`, `test_classification_report.csv`.

## Honest limitations

1. **PlantVillage domain gap** — controlled-background lab images; real-field
   performance will be lower. The approved independent field-validation set
   remains to be acquired before any deployment claim.
2. **Licence** — non-commercial portfolio use only per owner decision.
3. Frozen backbone + linear head is a strong baseline but leaves accuracy on
   the table vs full fine-tuning on GPU hardware.
4. Input 160px (vs 224 native) — minor information loss, documented.
5. Probabilities are softmax-of-logreg on features — reasonably calibrated
   but not temperature-scaled.

## Reproducible inference

`python -m ml.plant_disease.predict <image.jpg>` → top-5 classes + confidence.
Verified live: correctly classified a Tomato___Late_blight image @ 80.8%.
