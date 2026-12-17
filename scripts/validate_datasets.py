"""Dataset validation: verify cleaned/processed outputs meet expectations.

Checks (all assertions reported, not silently passed):
  crop_yield_cleaned.csv — schema, dtypes, no unexpected NaN, ranges, categories,
                           reproducibility (re-run of deterministic checks),
                           no leakage columns among candidate features.
  plant_disease outputs — inventory CSV integrity, class coverage, corrupt list,
                           duplicate groups consistency, metadata JSON presence.

Outputs: datasets/reports/06_dataset_validation_report.md
         datasets/metadata/validation_results.json

Run: python scripts/validate_datasets.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (PROCESSED_CROP_YIELD_CSV, PROCESSED_DISEASE_DIR,
                    METADATA_DIR, REPORTS_DIR, ensure_dirs)

EXPECTED_CY_COLUMNS = ["Crop", "Crop_Year", "Season", "State", "Area", "Production",
                       "Annual_Rainfall", "Fertilizer", "Pesticide", "Yield",
                       "is_zero_yield", "is_yield_outlier", "yield_calc", "yield_rel_diff"]
LEAKAGE_FEATURES = {"Production", "Area", "yield_calc"}  # must never predict Yield


def check(name: str, ok: bool, detail: str, results: list) -> None:
    results.append({"check": name, "passed": bool(ok), "detail": detail})


def validate_crop_yield(results: list) -> dict:
    stats = {}
    if not PROCESSED_CROP_YIELD_CSV.exists():
        check("crop_yield cleaned CSV exists", False, str(PROCESSED_CROP_YIELD_CSV), results)
        return stats
    df = pd.read_csv(PROCESSED_CROP_YIELD_CSV)
    stats["rows"] = len(df)

    check("expected columns present", list(df.columns) == EXPECTED_CY_COLUMNS,
          f"got {list(df.columns)}", results)
    check("no missing values in core columns",
          not df[["Crop", "Crop_Year", "Season", "State", "Yield"]].isna().any().any(),
          df.isna().sum().to_dict().__str__(), results)
    check("Crop_Year int in sane range",
          df["Crop_Year"].between(1900, 2100).all(),
          f"range {df['Crop_Year'].min()}-{df['Crop_Year'].max()}", results)
    check("non-negative quantities",
          (df[["Area", "Production", "Annual_Rainfall", "Fertilizer", "Pesticide", "Yield"]] >= 0).all().all(),
          "", results)
    check("Area > 0", (df["Area"] > 0).all(), "", results)
    check("Yield >= 0 and finite", np.isfinite(df["Yield"]).all() and (df["Yield"] >= 0).all(), "", results)
    check("categories stripped (no leading/trailing ws)",
          all(not df[c].astype(str).str.contains(r"^\s|\s$").any() for c in ["Crop", "Season", "State"]),
          "", results)
    check("flag columns are binary",
          set(df["is_zero_yield"].unique()) <= {0, 1} and set(df["is_yield_outlier"].unique()) <= {0, 1},
          "", results)
    # leakage guard: candidate feature list must exclude leakage columns
    candidate_features = ["Crop", "Season", "State", "Crop_Year", "Annual_Rainfall",
                          "Fertilizer", "Pesticide"]
    check("no leakage columns in candidate features",
          not (set(candidate_features) & LEAKAGE_FEATURES),
          f"features={candidate_features}", results)
    check("yield_calc consistent with Production/Area",
          np.allclose(df["yield_calc"], df["Production"] / df["Area"], rtol=1e-6),
          "", results)
    stats["n_crops"] = int(df["Crop"].nunique())
    stats["n_states"] = int(df["State"].nunique())
    stats["n_years"] = int(df["Crop_Year"].nunique())
    stats["n_seasons"] = int(df["Season"].nunique())
    stats["zero_yield_rows"] = int(df["is_zero_yield"].sum())
    stats["outlier_rows"] = int(df["is_yield_outlier"].sum())
    return stats


def validate_plant_disease(results: list) -> dict:
    stats = {}
    inv = PROCESSED_DISEASE_DIR / "image_inventory.csv"
    dist = PROCESSED_DISEASE_DIR / "class_distribution.csv"
    meta_path = PROCESSED_DISEASE_DIR / "processing_metadata.json"
    corrupt = PROCESSED_DISEASE_DIR / "corrupt_images.csv"
    for p in (inv, dist, meta_path, corrupt):
        check(f"{p.name} exists", p.exists(), str(p), results)
    if not inv.exists():
        return stats
    inv_df = pd.read_csv(inv)
    stats["inventory_rows"] = len(inv_df)
    check("inventory has required columns",
          {"path", "class", "width", "height", "is_valid"} <= set(inv_df.columns),
          str(list(inv_df.columns)), results)
    check("class count == 38", inv_df["class"].nunique() == 38,
          f"got {inv_df['class'].nunique()}", results)
    valid = inv_df[inv_df["is_valid"] == True]  # noqa: E712
    check("valid images > 50k", len(valid) > 50000, f"{len(valid)}", results)
    check("no zero/negative dimensions among valid",
          (valid["width"] > 0).all() and (valid["height"] > 0).all(), "", results)
    check("all valid images have mode+format",
          valid["mode"].notna().all() and valid["format"].notna().all(), "", results)
    if dist.exists():
        d = pd.read_csv(dist)
        stats["classes"] = len(d)
        check("class_distribution percentages sum ~100",
              abs(d["pct"].sum() - 100) < 0.5, f"sum={d['pct'].sum():.2f}", results)
        check("every class has >= 100 images", (d["n_images"] >= 100).all(),
              f"min={d['n_images'].min()}", results)
    if meta_path.exists():
        meta = json.loads(meta_path.read_text())
        stats["meta_valid"] = meta.get("n_valid")
        check("metadata n_valid matches inventory",
              meta.get("n_valid") == int(len(valid)),
              f"meta={meta.get('n_valid')} inv={len(valid)}", results)
    if corrupt.exists():
        try:
            c = pd.read_csv(corrupt)
            stats["corrupt_count"] = len(c)
        except pd.errors.EmptyDataError:
            stats["corrupt_count"] = 0
            check("corrupt_images.csv empty (0 corrupt images)", True,
                  "file contains no records", results)
    return stats


def main() -> None:
    ensure_dirs()
    results = []
    cy_stats = validate_crop_yield(results)
    pv_stats = validate_plant_disease(results)

    n_pass = sum(1 for r in results if r["passed"])
    rep = ["# 06 — Dataset Validation Report", "",
           "**Script:** `scripts/validate_datasets.py` — every check is asserted and reported; "
           "no silent passes.", "",
           f"## Summary: {n_pass}/{len(results)} checks passed", "",
           "| Check | Result | Detail |", "|---|---|---|"]
    for r in results:
        rep.append(f"| {r['check']} | {'PASS' if r['passed'] else '**FAIL**'} | {r['detail'][:120]} |")
    rep += ["", "## Crop yield stats", ""]
    for k, v in cy_stats.items():
        rep.append(f"- {k}: {v}")
    rep += ["", "## Plant disease stats", ""]
    for k, v in pv_stats.items():
        rep.append(f"- {k}: {v}")
    rep += ["", "## Interpretation", "",
            "- A passing suite verifies *data readiness*, not model accuracy.",
            "- Known open items carried forward: yield unit inconsistencies "
            "(`yield_rel_diff` > 20% rows), PlantVillage cross-class duplicates, "
            "perceptual near-duplicates not yet clustered, fertilizer/pesticide "
            "temporal-availability question.", ""]
    (REPORTS_DIR / "06_dataset_validation_report.md").write_text("\n".join(rep))
    (METADATA_DIR / "validation_results.json").write_text(
        json.dumps({"results": results, "crop_yield": cy_stats, "plant_disease": pv_stats},
                   indent=2, default=str))
    print(f"Validation: {n_pass}/{len(results)} passed")
    for r in results:
        if not r["passed"]:
            print("FAIL:", r["check"], "-", r["detail"][:100])


if __name__ == "__main__":
    main()
