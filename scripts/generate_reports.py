"""Generate remaining reports: split strategy config + final summary (07).

Reads metadata produced by the earlier scripts; does NOT reprocess data.

Outputs:
  - datasets/metadata/split_strategy.json + .md
  - datasets/reports/07_data_preparation_final_summary.md

Run: python scripts/generate_reports.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (METADATA_DIR, REPORTS_DIR, PROCESSED_CROP_YIELD_CSV,
                    PROCESSED_DISEASE_DIR, ensure_dirs)


def build_split_strategy() -> dict:
    strategy = {
        "crop_yield": {
            "unit": "one row = state x crop x season x year aggregate record",
            "primary_split": "temporal",
            "temporal": {
                "method": "rolling-origin / leave-future-years-out",
                "detail": "Train on years <= Y, validate on Y+1..Y+k, test on the most recent "
                          "held-out years (e.g., last 20% of 1997-2020 range). Rationale: the "
                          "product predicts FUTURE yield; random splits leak year-level trends "
                          "and climate shifts.",
                "proposed": "train <=2012, val 2013-2016, test 2017-2020 (final boundary tuned "
                            "after leakage review; state-year clusters must not straddle splits)."},
            "geographic": {
                "method": "leave-one-state-out / GroupKFold by State",
                "detail": "Secondary robustness check: can the model generalize to an unseen "
                          "state? Reported separately, not merged with temporal metrics."},
            "secondary_split": "group-aware",
            "group_col": ["State", "Crop_Year"],
            "notes": [
                "Rows within a state-year are correlated (shared weather/fertilizer totals) — "
                "random row splits are INVALID.",
                "Zero-yield rows (is_zero_yield=1) kept but sensitivity-tested: report metrics "
                "with and without them.",
                "Yield outliers (is_yield_outlier=1) retained; report metrics with/without.",
                "Fertilizer/Pesticide temporal-availability unresolved — if excluded, splits "
                "unchanged; document final feature list before split freeze.",
            ],
            "ratio": "temporal blocks as above; no fixed random ratio — boundaries by year",
        },
        "plant_disease": {
            "unit": "one image",
            "primary_split": "stratified by class",
            "method": "StratifiedGroupKFold-style manual split",
            "detail": [
                "Exact-duplicate groups (MD5, duplicate_groups.csv) MUST land in a single "
                "partition — assign by group, not by file.",
                "Cross-class duplicate groups (same image under 2 labels): quarantine or "
                "canonical-class assignment BEFORE splitting — decision required at training.",
                "Perceptual near-duplicates not yet clustered — run near-dup detection "
                "(e.g., pHash sample) before freezing splits; group near-dups together.",
                "Proposed ratio: 70/15/15 train/val/test stratified by class; minority classes "
                "get proportionally fewer test images — enforce min-count per class.",
                "A held-out REAL-FIELD set (PlantDoc or owner-collected) is reserved entirely "
                "for final evaluation — never used in train/val/test.",
            ],
            "ratio": "70/15/15 stratified, group-constrained",
        },
        "reproducibility": {
            "seed": 42,
            "rules": [
                "All scripts accept fixed seeds; randomness only via random.Random(SEED) or np.random.seed(SEED).",
                "Splits saved as explicit CSV manifests (image paths / row ids) before training — "
                "the manifest IS the split; never re-split from scratch.",
                "Same raw input + same config => byte-identical processed outputs.",
            ],
        },
    }
    return strategy


def main() -> None:
    ensure_dirs()
    strategy = build_split_strategy()
    (METADATA_DIR / "split_strategy.json").write_text(json.dumps(strategy, indent=2))

    md = ["# Dataset Split Strategy (proposal — not yet frozen)", "",
          "Splits are NOT generated yet: freeze only after duplicate/quarantine decisions "
          "are made (see notes). This document records the intended protocol.", ""]
    cy = strategy["crop_yield"]
    md += ["## Crop yield", "",
           f"- **Primary: temporal** — {cy['temporal']['method']}",
           f"  - {cy['temporal']['detail']}",
           f"  - Proposed: {cy['temporal']['proposed']}",
           f"- **Secondary: geographic** — {cy['geographic']['method']}",
           f"  - {cy['geographic']['detail']}",
           f"- Group column: {cy['group_col']}", ""]
    md += ["Notes:"] + [f"- {n}" for n in cy["notes"]] + [""]
    pv = strategy["plant_disease"]
    md += ["## Plant disease images", "",
           f"- **Primary: stratified** — {pv['method']}",
           f"- Ratio: {pv['ratio']}", ""]
    md += ["Rules:"] + [f"- {n}" for n in pv["detail"]] + [""]
    md += ["## Reproducibility", ""] + [f"- {r}" for r in strategy["reproducibility"]["rules"]]
    (METADATA_DIR / "split_strategy.md").write_text("\n".join(md))

    # ---- final summary ----
    inv = json.loads((METADATA_DIR / "plantvillage_inventory.json").read_text())
    cy_prof = json.loads((METADATA_DIR / "crop_yield_profile.json").read_text())
    pv_meta_path = PROCESSED_DISEASE_DIR / "processing_metadata.json"
    pv_meta = json.loads(pv_meta_path.read_text()) if pv_meta_path.exists() else {}
    val_path = METADATA_DIR / "validation_results.json"
    val = json.loads(val_path.read_text()) if val_path.exists() else {"results": []}
    n_pass = sum(1 for r in val.get("results", []) if r["passed"])
    n_tot = len(val.get("results", []))

    cleaned_rows = "see cleaning report"
    if PROCESSED_CROP_YIELD_CSV.exists():
        cleaned_rows = f"{len(pd.read_csv(PROCESSED_CROP_YIELD_CSV)):,}"

    rep = ["# 07 — Data Preparation Final Summary", "",
           "**Scope:** prepare datasets only — NO model training performed.",
           "**Scripts:** `scripts/{inspect_datasets,analyze_crop_yield,clean_crop_yield,"
           "analyze_plant_disease,validate_datasets,generate_reports}.py`", "",
           "## Completion table", "",
           "| Area | Status | Evidence |", "|---|---|---|"]
    evidence = {
        "Repository inspection": "done — stack: Flask+SQLAlchemy backend, TF/sklearn remnants, "
                                 "no prior datasets in repo",
        "Dataset inventory": "done — `reports/00_dataset_inventory.md`",
        "Crop yield EDA": "done — `reports/02_crop_yield_eda_report.md` + figures",
        "Crop yield cleaning": "done — `reports/01_crop_yield_cleaning_report.md`, "
                               f"cleaned CSV ({cleaned_rows} rows)",
        "Crop yield data mining": "done — `reports/03_crop_yield_data_mining_report.md`",
        "Plant disease inventory": f"done — {pv_meta.get('n_classes','?')} classes, "
                                   f"{pv_meta.get('n_images','?'):,} files inventoried",
        "Image quality analysis": "done — `reports/05_plant_disease_quality_report.md`",
        "Duplicate analysis": f"done — {pv_meta.get('duplicates',{}).get('n_duplicate_groups','?')} "
                              "MD5 groups in `duplicate_groups.csv`",
        "Image processing": "metadata only — originals preserved per rules",
        "Dataset validation": f"{n_pass}/{n_tot} checks passed — `reports/06_dataset_validation_report.md`",
        "Documentation": "reports 00–07 + metadata JSONs + split strategy",
    }
    for k, v in evidence.items():
        rep.append(f"| {k} | done | {v} |")
    rep += ["", "## Headline numbers", "",
            f"- Crop yield original records: **{cy_prof['rows']:,}**",
            f"- Crop yield cleaned records: **{cleaned_rows}**",
            f"- PlantVillage files inventoried: **{pv_meta.get('n_images','?'):,}**",
            f"- Valid images: **{pv_meta.get('n_valid','?'):,}**",
            f"- Disease classes: **{pv_meta.get('n_classes','?')}**",
            f"- Exact-duplicate groups: **{pv_meta.get('duplicates',{}).get('n_duplicate_groups','?')}**",
            f"- Corrupt/non-image files: **{pv_meta.get('n_corrupt_or_nonimage','?')}**", "",
            "## Important data-quality issues (carried forward)", "",
            "1. `Yield` ≈ Production/Area but ~20% of rows differ by >20% — unit audit needed "
            "before training (see `yield_rel_diff`).",
            "2. `Production`/`Area` are mechanical components of `Yield` — excluded from features "
            "(leakage); `Fertilizer`/`Pesticide` are season totals whose prediction-time "
            "availability is unresolved.",
            "3. PlantVillage has cross-class exact duplicates (same photo, two labels) — "
            "quarantine decision pending; near-duplicates not yet clustered.",
            "4. Crop names include aggregate categories ('Oilseeds total', 'Other Kharif pulses'…) "
            "— decide include-vs-exclude at feature stage.",
            "5. Licences not verified from files — must be confirmed on Kaggle/source pages "
            "before any redistribution.", "",
            "## Remaining tasks before model training", "",
            "- Owner review & approval of these reports (FINAL GATE).",
            "- Freeze split manifests per `metadata/split_strategy.md` after duplicate decisions.",
            "- Decide quarantine of cross-class duplicate images; run near-dup clustering.",
            "- Resolve fertilizer/pesticide temporal availability; finalize feature list.",
            "- Acquire/confirm a real-field disease image set for the mandatory field eval.",
            "- Verify dataset licences.",
            ""]
    (REPORTS_DIR / "07_data_preparation_final_summary.md").write_text("\n".join(rep))
    print("Reports 07 + split strategy written.")


if __name__ == "__main__":
    main()
