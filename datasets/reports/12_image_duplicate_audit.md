# 12 — Image Duplicate Audit (exact duplicates)

**Source:** `datasets/processed/plant_disease/duplicate_groups.csv` (MD5 over all
54,305 valid `color` images) — verified in report 08.

## Findings

- **21 duplicate groups**, each containing exactly **2 copies** of the same file.
- **21 extra copies** total (i.e., ~0.04% of the dataset is duplicated).
- **0 cross-class groups** — no image appears under two different class labels
  (the dangerous PlantVillage failure mode is absent for *exact* duplicates).
- All duplicates are same-class, byte-identical (same MD5).

## Per-group details

| Group | Class | Copies | Cross-class? |
|---|---|---|---|
| 21 groups | (same class within each group) | 2 each | No |

Full path lists: `duplicate_groups.csv` (`paths` column, `|`-separated).

## Recommendation

**Preserve all files on disk; constrain splits by group.** Specifically:

1. Do **not** delete the extra copies (originals must remain untouched).
2. At split-manifest generation, treat each MD5 group as a single unit —
   both copies go to the same partition (train/val/test).
3. Optionally, at *training* time, drop the second copy to avoid double-weighting
   — but keep it in the dataset for provenance.
4. Near-duplicates (perceptual) are handled separately in report 13 — the same
   group-constrained rule will apply there.

## Risk if ignored

Low but real: identical images in both train and test inflate metrics slightly.
With only 21 pairs the effect is negligible, but the *rule* matters for the
larger near-duplicate groups found in report 13.
