# 15 — Real-World Generalization Assessment (PlantVillage)

**Question:** will a model trained on this PlantVillage mirror work on real
farm photographs? Honest assessment — this is a known weakness of the dataset.

## What PlantVillage actually is

- Images are **leaf close-ups on plain/controlled backgrounds**, typically
  shot in a lab or with a plain surface — not in-field canopy shots.
- Lighting is even and diffuse; focus is consistent; the leaf fills the frame.
- Resolution is uniform **256×256** (pre-cropped/standardized).
- Classes are botanically verified labels — good label quality.

## Gaps vs. real field conditions

| Factor | PlantVillage | Real farm photos |
|---|---|---|
| Background | plain/blank | soil, other leaves, sky, clutter |
| Lighting | controlled | harsh sun, shadow, overcast |
| Framing | single leaf centered | multiple leaves, partial occlusion |
| Camera | consistent | phone cameras vary widely |
| Disease stage | curated examples | early/ambiguous symptoms |
| Similar classes | e.g., Tomato Early vs Late blight, several rusts | visually confusable in field |

**Expected consequence:** a model hitting 95%+ on PlantVillage test splits may
drop substantially on field photos. This is normal and must be reported, not
hidden. The plan already mandates a separate **real-field validation set** —
this assessment confirms it is *required*, not optional.

## Look-alike class risks (within the 38)

- `Tomato___Early_blight` vs `Tomato___Late_blight` — similar necrotic spots.
- `Apple___Apple_scab` vs `Apple___Cedar_apple_rust` vs `Apple___Black_rot`.
- `Corn_(maize)___Common_rust_` vs `Corn_(maize)___Northern_Leaf_Blight` vs
  `Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot`.
- `Grape___Black_rot` vs `Grape___Leaf_blight` vs `Grape___Esca`.
- `Potato___Early_blight` vs `Potato___Late_blight`.
Per-class confusion matrices (Phase 4) must specifically inspect these pairs.

## Recommended real-field validation set (small, practical)

Do **not** download anything yet — owner approval required. When approved,
candidates in order of practicality:

1. **PlantDoc** (Kaggle/GitHub) — real-field crop disease photos, ~2,600
   images, 27 classes; check licence; natural overlap with PlantVillage crops.
2. **Owner-collected field photos** — even 50–200 images across the deployed
   crops would be the most honest validation; document consent & conditions.
3. **iNaturalist / GBIF ag observations** — real-world but noisy labels;
   usable as a secondary sanity set only.

**Minimum viable field set:** ~20–50 images per deployed crop covering the
major disease classes + healthy + a few non-plant/unknown shots (for OOD
testing per the plan's unknown-handling requirement).

## Bottom line for freeze proposal

PlantVillage is **approved as the training corpus** (it's what exists, it's
well-labelled, it's the standard benchmark) — but the model card and UI must
state: *trained on curated leaf images; field performance requires separate
validation.* Status: **READY WITH DOCUMENTED LIMITATIONS** (pending near-dup
results in report 13 and licence confirmation in report 16).
