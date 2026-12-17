# 18 — Final Data Readiness Report & Approval Gate

**Phase:** dataset freeze preparation — NO models trained, NO app code touched.
**All statistics independently recomputed** (report 08: 25/25 verification checks passed).

## 1. Verified dataset statistics

| Dataset | Records/Images | Classes/Crops | Quality |
|---|---|---|---|
| Crop yield | 19,689 rows (cleaned = raw, 0 removals justified) | 55 crops, 30 states, 6 seasons, 1997–2020 | 0 missing, 0 dupes, no impossible values |
| Plant disease | 54,305 valid images (256×256 RGB) | 38 classes | 0 corrupt, 21 exact-dup groups, 530 near-dup groups (1,166 imgs), imbalance ratio 36.2 |

## 2. Issues resolved this phase

- ✅ Previous work fully verified (25/25 checks — report 08).
- ✅ Yield discrepancy explained: `Yield ≈ Production/Area` (median ratio 0.996);
  only **14.3%** of rows >20% off, no systematic unit factor — source-data noise,
  not a conversion bug (report 09). Absolute yield units remain partially
  unresolved (mixed conventions for plantation crops).
- ✅ Feature leakage mapped: only Crop/State/Season/Year + lagged features are
  safe; same-season rainfall/fertilizer/pesticide flagged conditional/excluded
  (report 10).
- ✅ Crop labels audited: 6 aggregate categories identified for exclusion,
  3 borderline cases need owner decision (report 11).
- ✅ Duplicates: 21 exact (same-class) + 530 near-dup groups documented;
  group-constrained split policy defined (reports 12–13).
- ✅ Licences identified: crop yield = **CC BY-SA 4.0** (verified); PlantVillage
  mirror licence **ambiguous** (likely CC BY-NC-SA 4.0 or GPL-2 — non-commercial
  risk flagged) (report 16).
- ✅ Split strategy finalized as proposal (report 17); freeze config drafted
  (`metadata/dataset_freeze_proposal.json`).

## 3. Issues still unresolved

- ⚠️ Yield absolute units (tonnes vs kg per ha) mixed across crops — mitigation:
  per-crop normalization or relative-yield modeling; documented, not blocking.
- ⚠️ PlantVillage licence mirror unconfirmed — **non-commercial restriction
  likely applies**; fine for portfolio, must be resolved before commercial use.
- ⚠️ Cross-class *perceptual* near-duplicates not exhaustively checked (exact
  matches: none) — residual leakage risk, small.
- ⚠️ No real-field disease image set yet — required before claiming field
  readiness (report 15).
- ⚠️ `Peas & beans`, `Small millets`, `Rapeseed &Mustard` borderline aggregates.

## 4. Decisions requiring owner approval (freeze gate)

1. Yield mode: **A — pre-season forecast** (recommended) or B — end-of-season nowcast.
2. Exclude the 6 aggregate crop labels? (recommended: yes).
3. Borderline aggregates: keep or exclude?
4. Accept 530 near-dup groups under group-constrained splitting?
5. Confirm PlantVillage source licence / accept NC restriction for portfolio scope.
6. Approve acquisition of a real-field validation set (PlantDoc ~2,600 imgs or
   owner-collected photos).

## 5. Feature selection recommendations

- **Use:** Crop, State, Season, Crop_Year + lagged yield/rainfall/fertilizer/
  pesticide (prior-year) + optional forecast rainfall.
- **Exclude:** Production, Area (target components); same-season Fertilizer/
  Pesticide (post-harvest outcomes); same-season rainfall total in pre-season mode.

## 6. Target suitability

`Yield` is usable as target: ~80% consistent with Production/Area, median ratio
0.996, disagreements look like source noise not unit errors. Keep original
column; carry noise flags; report metrics with/without flagged rows.
**Label-noise caveat documented — not blocking.**

## 7. Duplicate handling recommendation

Group-constrained splits for both exact (21) and near-dup (530) groups; keep all
files on disk; optionally drop second copies at training time only.

## 8. Licensing status

- Crop yield: **CC BY-SA 4.0 — OK** with attribution + share-alike.
- PlantVillage: **AMBIGUOUS — likely CC BY-NC-SA 4.0 (non-commercial)** —
  acceptable for portfolio/educational; commercial SaaS needs clarification.

## 9. Final split recommendation

- Yield: temporal 1997–12 / 2013–16 / 2017–20 + separate geographic check;
  out-of-fold target encoding.
- Disease: stratified 70/15/15, group-constrained, seed 42; external field set
  fully reserved.

## 10. Risks affecting model performance

- Yield: label noise (~14% rows >20% discrepancy), mixed yield units across
  crops, aggregate-crop contamination if not excluded, temporal drift
  (agriculture changes 1997→2020).
- Disease: lab-vs-field domain gap (expected significant drop on real photos),
  class imbalance (36.2×), thin classes, look-alike disease pairs, NC licence.

## 11. Files created/modified this phase

- Reports: `08`–`18` in `datasets/reports/` (+ figures under `figures/`).
- Scripts: `audit_previous_work.py`, `audit_yield_units.py`,
  `near_duplicate_analysis.py` added to `scripts/`.
- Data: `processed/crop_yield/{crop_yield_cleaned.csv,yield_discrepancy.csv,
  crop_category_summary.csv}`, `processed/plant_disease/{image_inventory.csv,
  class_distribution.csv,corrupt_images.csv,duplicate_groups.csv,
  near_duplicate_groups.csv,phash_inventory.csv,processing_metadata.json}`.
- Metadata: `checksums.json`, `crop_yield_profile.json`, `validation_results.json`,
  `yield_unit_audit.json`, `dataset_freeze_proposal.json`, `split_strategy.*`.
- **No application/backend/frontend/deployment files modified. Raw datasets untouched.**

## 12. Recommended next phase

**Phase 3 — Crop Yield ML pipeline** (and Phase 4 — disease pipeline in
parallel), per `docs/MASTER_AIML_REBUILD_PLAN.md`, once owner approves the six
decisions above and freezes the split manifests.

---

## FINAL APPROVAL GATE

| Dataset | Status | Condition |
|---|---|---|
| **Crop yield** | **READY WITH DOCUMENTED LIMITATIONS** | pending owner decisions 1–3 (mode, aggregate exclusion) |
| **Plant disease** | **READY WITH DOCUMENTED LIMITATIONS** | pending owner decisions 4–6 (near-dup policy, licence scope, field set) |

**STOP — awaiting explicit owner approval before any model training.**
