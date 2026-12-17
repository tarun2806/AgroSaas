# 05 — Plant Disease Image Quality Report

**Script:** `scripts/analyze_plant_disease.py` — strict decode check (`Image.verify()` + reopen-and-load), originals untouched.

## Quality flags

| Check | Count | Action |
|---|---|---|
| `flag_tiny` | 0 | Retain but flag; too-small images may hurt training — review list in inventory CSV. |
| `flag_grayscale_mode` | 0 | Retain; convert('RGB') at training time. |
| `flag_unusual_ext` | 1 | Retain; PIL handles format — normalize at training. |
| `flag_extreme_aspect` | 0 | Retain; extreme aspect ratios may be panorama/non-leaf shots — review. |

## Corrupt / unreadable files

- **0** files failed strict decode or are non-images (full list: `datasets/processed/plant_disease/corrupt_images.csv`).
- These are EXCLUDED from the valid pool but kept on disk (originals untouched).

## Processing metadata

- `datasets/processed/plant_disease/processing_metadata.json` — counts, flags, duplicate stats, dimension ranges, format/mode distribution.
- `datasets/processed/plant_disease/image_inventory.csv` — per-image metadata (path, class, size, dimensions, mode, flags).

## Notes

- No images were resized, converted, or augmented — originals preserved per rules.
- 'Blank image' detection was not automated beyond decode checks; the contact sheet (`class_samples_grid.png`) is provided for manual visual spot-check.
- Perceptual-hash near-duplicate detection was NOT run (impractical at 54k scale in this pass); exact MD5 duplicates + known cross-class issue documented instead. Recommended before training: near-dup clustering on a sample to size the problem.
