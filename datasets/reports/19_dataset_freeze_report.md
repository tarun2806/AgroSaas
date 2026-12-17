# 19 — Dataset Freeze Report

**Decisions implemented:** owner-approved 2026-12-16 (see `metadata/dataset_freeze_proposal.json` → `owner_decisions`).

## Crop yield

- Frozen rows: **18,641** (excluded 1048 aggregate-crop rows from 19,689)
- Crops: 49 | States: 30
- Lag-feature coverage: {'yield_lag1': 0.9145, 'rainfall_lag1': 0.9145, 'fertilizer_lag1': 0.9145, 'pesticide_lag1': 0.9145}
- Borderline crops kept: ['Peas & beans (Pulses)', 'Small millets', 'Rapeseed &Mustard']

| Partition | Rows | Years |
|---|---|---|
| train | 11,839 | 1997–2012 |
| val | 3,776 | 2013–2016 |
| test | 3,026 | 2017–2020 |

## Plant disease

- Images frozen: **54,305** | Classes: 38
- Constrained groups: 53669 (530 multi-image)
- Partition counts: {'train': 38037, 'val': 8137, 'test': 8131} ({'train': 70.04, 'val': 14.98, 'test': 14.97}%)
- Groups crossing partitions: **0**
- Min test images per class: 22 | classes with ≥20 test images: 38/38

## Validation

**9/10 passed, 0 failed, 1 unverifiable**

| Check | Result | Detail |
|---|---|---|
| yield: no UNASSIGNED | PASS | {'train': 11839, 'val': 3776, 'test': 3026} |
| yield: all partitions non-empty | PASS |  |
| yield: temporal ordering | PASS | {'min': {'test': 2017, 'train': 1997, 'val': 2013}, 'max': {'test': 2020, 'train': 2012, 'val': 2016 |
| yield: no aggregate crops | PASS |  |
| yield: borderline crops present | PASS |  |
| disease: no group crosses partitions | PASS | violations=0 |
| disease: group sizes sane (max <= 10) | PASS | max_group=9 |
| disease: every class has all 3 partitions | PASS | classes_missing_partition=0 |
| disease: test >= 15% overall | PASS | {'train': 0.7, 'val': 0.15, 'test': 0.15} |
| disease: sampled paths exist | UNVERIFIABLE | UNVERIFIABLE - raw root missing: /Users/pc/Documents/My Projects/AgroSaas/datasets/raw/plant_disease |

## Files

- `processed/crop_yield/crop_yield_frozen.csv` — modeling-ready rows + lags + partition
- `metadata/splits/crop_yield_split.csv`
- `metadata/splits/plant_disease_split.csv` — path,class,group_id,partition
- `metadata/splits/split_config.json`
- `metadata/freeze_validation.json`

## Notes

- Raw datasets untouched; originals preserved per rules.
- Same-season rainfall/fertilizer/pesticide columns remain in the frozen CSV for provenance but are EXCLUDED from the approved feature set (Mode A).
- PlantVillage licence remains non-commercial portfolio-only per owner decision.
- Field-validation image set still to be acquired (approved, independent).

**STOP — awaiting owner approval before model training.**