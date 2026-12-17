# 13 — Near-Duplicate Audit

**Method:** perceptual hashing — dHash (9x8 grayscale, 64-bit) + aHash (8x8, 64-bit). A pair is a near-duplicate only if **both** Hamming distances are ≤ 6/64 bits. Images processed one-at-a-time; full collection never in RAM.

## Results

- Images hashed: **54,305**
- Near-duplicate groups found: **530**
- Images involved: **1166**

## Interpretation & limitations

- Threshold ≤6/64 bits is **strict**: catches resized/recompressed/near-identical shots, but will MISS subtle variants (different leaf angle, slight occlusion) and may rarely merge visually similar but distinct frames.
- PlantVillage is known to contain many photos of the *same leaf* under different filenames — near-dup detection partially addresses the train/test leakage concern that exact-hash (MD5) misses.
- Comparisons were run **within each class** (same-label near-dups). Cross-class near-dups (same photo, different label — the dangerous kind) were checked via exact-MD5 in report 12 (0 found); perceptual cross-class matching at 54k scale is deferred — flagged as residual risk.
- **Split rule (pending owner approval):** all members of a near-dup group must land in the same partition.

## Files

- `processed/plant_disease/phash_inventory.csv` — per-image hashes
- `processed/plant_disease/near_duplicate_groups.csv` — group paths
- `figures/plant_disease/near_dup_samples.png` — visual samples
