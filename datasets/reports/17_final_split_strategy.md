# 17 — Final Dataset Split Strategy

**Status:** PROPOSED — manifests are generated only after owner approves the
duplicate/near-duplicate policies below. Seed = **42** everywhere.

## A. Crop Yield (tabular)

### Recommended scenario
Predict a state×crop×season **yield outcome** using only information knowable
at prediction time (see report 10). Two honest evaluation modes:

- **Mode A — pre-season/early forecast (preferred product claim):**
  features = crop, state, season, year + lagged history (prior-year yield,
  prior-year rainfall/fertilizer/pesticide) + forecast/early-season rainfall.
  Same-season realized totals are EXCLUDED.
- **Mode B — end-of-season nowcast (fallback):** may additionally use
  same-season rainfall/fertilizer/pesticide totals. Weaker claim, easier metrics.

### Split design (temporal-primary, per plan §3.A)

| Partition | Years | Rows (approx) | Purpose |
|---|---|---|---|
| Train | 1997–2012 | ~60% | fit |
| Validation | 2013–2016 | ~20% | model selection / HPO |
| Test | 2017–2020 | ~20% | final, untouched metrics |

- **Temporal boundary rationale:** product predicts *future* yield; the last
  4 years are a genuine future window. Boundaries finalized after the
  aggregate-crop exclusions (report 11) — removing ~5% of rows shifts counts.
- **Geographic robustness (secondary, reported separately):**
  leave-one-state-out or GroupKFold-by-State on the train+val pool to measure
  unseen-state generalization — never mixed into headline temporal metrics.
- **Group constraint:** rows sharing `(State, Crop_Year)` weather/fertilizer
  totals are correlated — splits are by year-blocks, so no state-year cluster
  straddles partitions (satisfied by construction).
- **Sensitivity splits:** report metrics with/without `is_zero_yield` and
  `is_yield_outlier` rows.
- **Target-encoding rule:** any encoding of State/Crop fitted **inside each
  training fold** (out-of-fold), per owner amendment.

## B. Plant Disease (images)

### Canonical source
`color` variant only (original RGB). `grayscale`/`segmented` are derived
duplicates — excluded from splitting to avoid triple-counting.

### Split design

- **Stratified 70 / 15 / 15** train/val/test by class, seed 42.
- **Group-constrained:** every exact-duplicate group (report 12) AND every
  near-duplicate group (report 13) is assigned as a unit — all members to the
  same partition.
- **Cross-class duplicates:** none found for exact matches; if near-dup
  analysis finds cross-class pairs, they are quarantined or canonicalized
  BEFORE splitting (owner decision).
- **Reserved external set:** a real-field image set (PlantDoc or owner photos)
  is held out entirely — never enters train/val/test — for the mandatory
  field-validation stage (report 15).
- **Thin classes:** `Potato___healthy` (152), `Apple___Cedar_apple_rust` (275)
  — stratification keeps ~30/23 images in val/test respectively; acceptable but
  flagged for wider confidence intervals.

## C. Manifest format (to be generated on approval)

- `datasets/metadata/splits/crop_yield_split.csv` — row index, partition.
- `datasets/metadata/splits/plant_disease_split.csv` — image path, class,
  partition, group_id (dup/near-dup group).
- `datasets/metadata/splits/split_config.json` — seed, boundaries, policy refs.

## D. Open decisions requiring owner approval before manifests

1. Yield: Mode A (pre-season, recommended) vs Mode B (nowcast) vs both.
2. Exclude the 6 aggregate crop labels (report 11)? Recommended: yes.
3. `Peas & beans (Pulses)`, `Small millets`, `Rapeseed &Mustard` — keep or
   exclude? (borderline aggregates)
4. Duplicate policy: group-constrained split (recommended) vs drop extra copies.
5. Near-duplicate threshold acceptance (report 13) once computed.
