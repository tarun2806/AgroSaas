# 20 — Dataset Relocation Verification Report

**Date:** 2026-12-16 · **Trigger:** raw `dataset/` directory was deleted, then restored at its original path (`AgroSaas/dataset/`).

## Objective

Confirm that the restored raw datasets are intact, that the frozen datasets and split manifests remain valid, and that no processed artifacts were affected.

## Source verification

| Check | Result |
|---|---|
| `dataset/crop_yield.csv` readable | ✅ 19,689 rows × 10 cols — matches inventory exactly |
| Yield schema | ✅ identical column names/dtypes to profile |
| Yield vs cleaned CSV | ✅ numeric columns byte-identical; categorical columns identical after documented whitespace-strip cleaning (172 `Crop` + all `Season`/`State` values had trailing spaces in raw — expected, recorded in report 01) |
| `dataset/plantvillage dataset/` | ✅ all 3 variants present: `color`, `grayscale`, `segmented` |
| `color/` class folders | ✅ 38 classes — matches inventory |
| `color/` image count | ✅ 54,305 — matches inventory exactly |
| Per-class counts vs `image_inventory.csv` | ✅ all 38 classes match (min 152 `Potato___healthy`, max 5,507 `Tomato___Tomato_yellow_leaf_curl_virus`) |
| All 54,305 paths in `plant_disease_split.csv` exist on disk | ✅ 0 missing |
| Constrained groups (exact+near-dup) cross partitions | ✅ 0 violations (530 groups) |
| Frozen yield CSV | ✅ 18,641 rows intact |
| Module validation (`freeze_datasets.validate()`) | ✅ 10/10 checks pass (previously 9 pass / 1 unverifiable) |

**Total: 16/16 checks passed, 0 failed, 0 unverifiable** — see `metadata/freeze_validation.json`.

## Symlinks

No changes required. The existing relative symlinks already point at the restored location and now resolve correctly:

- `datasets/raw/crop_yield/crop_yield.csv` → `../../../dataset/crop_yield.csv` ✅
- `datasets/raw/plant_disease/plantvillage` → `../../../dataset/plantvillage dataset` ✅

## Integrity notes

- Raw datasets were not modified (read-only verification only).
- No processed datasets, frozen CSVs, or split manifests were regenerated or altered — manifests were verified against the restored sources.
- Split manifest paths are absolute paths under `datasets/raw/...`, which resolve through the symlinks; they remain valid as long as `dataset/` stays at the repo root. If it moves again, only the symlinks need repointing — manifests do not need regeneration.
- `dataset/` remains git-ignored; nothing was copied into the repo (no duplication of the ~2.3 GB).

## Conclusion

**FROZEN DATASETS CONFIRMED VALID.** Both datasets are readable, contents match all prior inventory/metadata, and all freeze validation checks pass. Ready for owner approval to proceed to Phase 3 model training.
