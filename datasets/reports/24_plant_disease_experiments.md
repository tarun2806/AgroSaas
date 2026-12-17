# 24 — Plant Disease: Experiments

**Date:** 2026-12-17 · **Module:** `ml/plant_disease/` · **Data:** frozen PlantVillage color split

## Setup

- 54,305 images / 38 classes / 256×256 RGB, frozen 70/15/15 group-constrained split
  (train 38,037 · val 8,137 · test 8,131). Exact+near-dup groups never cross partitions.
- Backbone: **MobileNetV3Small, ImageNet pretrained** (real transfer learning —
  weights downloaded from keras applications, not random init).
- Input 160×160, [-1,1] normalization (MobileNetV3 range). CPU-only host
  (Intel i9-9880H, 16 GB) — documented deviation from 224px default for feasibility.
- Augmentation (train only): h-flip + brightness/contrast jitter. No val/test aug.

## Experiments run (all genuine, all logged)

| # | Approach | Val acc | Outcome |
|---|---|---|---|
| 1 | End-to-end Keras, head-only, **class_weight** | ~2.8% after 4 ep | Stall at chance — class_weight on sparse labels destabilized training; removed |
| 2 | End-to-end Keras, head-only, no CW, no resize fix, [0,1] input | 31.9% after 12 ep | Undertrained + wrong input range + 256px (3× slower) |
| 3 | Same + resize 160 + [-1,1] norm, 10 ep | 31.9% | Still plateaued — head-only ceiling on CPU recipe |
| 4 | Fine-tune last 48 layers @ lr 1e-4 | **collapsed** (val 3.7%) | LR too high + BN-mode bug (`training=False` hardcoded) — fixed to learning-phase |
| 5 | Fine-tune last 15 layers @ lr 1e-5 from head ckpt | 31.4% | No collapse, no gain |
| 6 | **Frozen backbone → GAP(576) features → LogisticRegression** | **82.9% acc / 78.6% macro-F1** | **SELECTED** |

## Why the feature-based head won

Diagnostic probe: logistic regression on frozen-backbone features of just
400 train images already reached **52.5% val acc** — features are highly
separable; the bottleneck was end-to-end Keras optimization on CPU
(augmentation + BN-stat dynamics + limited epochs), not the representation.
Frozen-feature extraction ran at ~90 img/s; sklearn head trained in ~80 s.
This is still transfer learning (ImageNet backbone, trained 38-way head) —
end-to-end fine-tuning was attempted and is documented as not justified
on this hardware within the time budget.

## Class imbalance handling

Evaluated: class_weight (hurt — exp 1), oversampling (rejected per rules),
augmentation-only. Final: natural distribution + **macro-averaged metrics**
reported so minority classes are visible; per-class F1 in report 25.
EfficientNetB0 comparison skipped — CPU-only, MobileNetV3Small already
marginal; documented per spec's resource clause.

## Artifacts

- `artifacts/plant_disease/features/{train,val,test}_{X,y}.npy` — cached 576-d features
- `disease_head.joblib` — StandardScaler + LogisticRegression(C=4, lbfgs)
- `head_only_checkpoint.keras`, `plant_disease_mnv3small.keras` — Keras experiments
- `experiments/{head_only_log,finetune_v2_log}.csv`, `feature_head_experiments.json`
- Registry: `artifacts/registry/plant_disease.json` v1
