# 16 — Dataset Licence Audit

**Method:** the local downloads contain **no licence/metadata files** (verified —
only `.DS_Store` and data files). Licences below were identified by matching
the datasets to their public sources via web search on 2026-12-16. **Mirror
identity for the local PlantVillage copy cannot be proven from the files
alone** — treated as ambiguous where noted.

## 1. Crop Yield dataset — IDENTIFIED ✅

- **Kaggle title:** "Agricultural Crop Yield in Indian States Dataset"
- **Kaggle owner:** Akshat Gupta (`akshatgupta7/crop-yield-in-indian-states-dataset`)
- **File match:** `crop_yield.csv` — identical schema and row count (19,689);
  first rows match verbatim (verified against HuggingFace mirrors of the same file).
- **Content:** Indian state × crop × season × year, 1997–2020, 55 crops, 30 states.
- **Licence (per Kaggle page):** **CC BY-SA 4.0** — attribution + share-alike;
  commercial use permitted with attribution and share-alike obligations.
- **Unit definitions (per Kaggle column descriptions):**
  Area = hectares; Production = metric tons; Annual_Rainfall = mm;
  Fertilizer/Pesticide = kg; Yield = "production per unit area" (calculated).
- **Restrictions:** must credit source; derivative datasets shared under same
  licence; no additional technical restrictions stated.
- **Verification status:** licence text seen on Kaggle page — **VERIFIED**
  (page-level, not a downloaded licence file).

## 2. PlantVillage dataset — PARTIALLY IDENTIFIED ⚠️

- **Content:** 38 classes, ~54,305 images, three variants (`color`,
  `grayscale`, `segmented`) — the folder structure matches the Kaggle mirror
  **"PlantVillage Dataset" by Abdallah Ali (`abdallahalidev/plantvillage-dataset`)**,
  which is the well-known mirror of the original PlantVillage repository
  (plantvillage.psu.edu, Mohanty et al. 2016).
- **Licence ambiguity — IMPORTANT:**
  - The `abdallahalidev` Kaggle mirror states **CC BY-NC-SA 4.0**
    (**NonCommercial** + ShareAlike).
  - Another mirror (`mohitsingh1804/plantvillage`) states **GPL-2**.
  - The original PlantVillage GitHub repo has **no LICENSE file**; a HuggingFace
    card reports the underlying data as **CC BY-SA 3.0**; the 2016 paper is CC BY 4.0
    (covers the article, not necessarily the images).
  - **Our local copy has no metadata identifying which mirror it came from.**
- **Practical consequence:**
  - For a **portfolio/educational project**: all candidate licences permit use
    with attribution; NonCommercial is acceptable.
  - For a **commercial SaaS product**: the NC clause (if the abdallahalidev
    mirror is the source) and GPL-2 (if the other mirror) would be **problematic**.
    A commercial deployment should either (a) obtain images from a source with
    a verified commercial-friendly licence, or (b) treat the model as
    research/portfolio-only until clarified.
- **Verification status:** **UNRESOLVED** — exact mirror and applicable licence
  cannot be confirmed from local files. Owner should confirm which Kaggle page
  the download came from.

## 3. Attribution requirements (if used)

- Crop yield: cite "Agricultural Crop Yield in Indian States Dataset by Akshat
  Gupta, Kaggle, CC BY-SA 4.0" + link.
- PlantVillage: cite "PlantVillage Dataset (Mohanty et al., 2016),
  plantvillage.psu.edu" + the specific mirror/licence once confirmed.

## 4. Redistribution rule

Per project rules: **raw datasets are NOT redistributed** — they remain local,
git-ignored (`dataset/` in `.gitignore`). Only derived metadata/reports are
committed. This is compatible with all candidate licences.
