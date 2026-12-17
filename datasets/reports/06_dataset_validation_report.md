# 06 — Dataset Validation Report

**Script:** `scripts/validate_datasets.py` — every check is asserted and reported; no silent passes.

## Summary: 23/23 checks passed

| Check | Result | Detail |
|---|---|---|
| expected columns present | PASS | got ['Crop', 'Crop_Year', 'Season', 'State', 'Area', 'Production', 'Annual_Rainfall', 'Fertilizer', 'Pesticide', 'Yield' |
| no missing values in core columns | PASS | {'Crop': 0, 'Crop_Year': 0, 'Season': 0, 'State': 0, 'Area': 0, 'Production': 0, 'Annual_Rainfall': 0, 'Fertilizer': 0,  |
| Crop_Year int in sane range | PASS | range 1997-2020 |
| non-negative quantities | PASS |  |
| Area > 0 | PASS |  |
| Yield >= 0 and finite | PASS |  |
| categories stripped (no leading/trailing ws) | PASS |  |
| flag columns are binary | PASS |  |
| no leakage columns in candidate features | PASS | features=['Crop', 'Season', 'State', 'Crop_Year', 'Annual_Rainfall', 'Fertilizer', 'Pesticide'] |
| yield_calc consistent with Production/Area | PASS |  |
| image_inventory.csv exists | PASS | /Users/pc/Documents/My Projects/AgroSaas/datasets/processed/plant_disease/image_inventory.csv |
| class_distribution.csv exists | PASS | /Users/pc/Documents/My Projects/AgroSaas/datasets/processed/plant_disease/class_distribution.csv |
| processing_metadata.json exists | PASS | /Users/pc/Documents/My Projects/AgroSaas/datasets/processed/plant_disease/processing_metadata.json |
| corrupt_images.csv exists | PASS | /Users/pc/Documents/My Projects/AgroSaas/datasets/processed/plant_disease/corrupt_images.csv |
| inventory has required columns | PASS | ['path', 'class', 'size_bytes', 'extension', 'width', 'height', 'mode', 'format', 'is_valid', 'flag_tiny', 'flag_graysca |
| class count == 38 | PASS | got 38 |
| valid images > 50k | PASS | 54305 |
| no zero/negative dimensions among valid | PASS |  |
| all valid images have mode+format | PASS |  |
| class_distribution percentages sum ~100 | PASS | sum=100.00 |
| every class has >= 100 images | PASS | min=152 |
| metadata n_valid matches inventory | PASS | meta=54305 inv=54305 |
| corrupt_images.csv empty (0 corrupt images) | PASS | file contains no records |

## Crop yield stats

- rows: 19689
- n_crops: 55
- n_states: 30
- n_years: 24
- n_seasons: 6
- zero_yield_rows: 116
- outlier_rows: 241

## Plant disease stats

- inventory_rows: 54305
- classes: 38
- meta_valid: 54305
- corrupt_count: 0

## Interpretation

- A passing suite verifies *data readiness*, not model accuracy.
- Known open items carried forward: yield unit inconsistencies (`yield_rel_diff` > 20% rows), PlantVillage cross-class duplicates, perceptual near-duplicates not yet clustered, fertilizer/pesticide temporal-availability question.
