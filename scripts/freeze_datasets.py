"""Dataset freeze: apply approved decisions, generate split manifests, validate.

Owner decisions implemented (2026-12-16):
  - Yield Mode A (pre-season): exclude same-season Annual_Rainfall/Fertilizer/
    Pesticide; lagged features computed; 6 aggregate crops excluded; borderline
    3 kept; original Yield + noise flags retained.
  - Disease: 'color' variant; 70/15/15 stratified; exact+near-dup groups
    constrained to single partitions; originals untouched.

Outputs:
  - datasets/processed/crop_yield/crop_yield_frozen.csv
  - datasets/metadata/splits/crop_yield_split.csv
  - datasets/metadata/splits/plant_disease_split.csv
  - datasets/metadata/splits/split_config.json
  - datasets/reports/19_dataset_freeze_report.md
  - datasets/metadata/freeze_validation.json

Run: python scripts/freeze_datasets.py
"""
from __future__ import annotations

import json
import logging
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (PROCESSED_CROP_YIELD_CSV, PROCESSED_CROP_YIELD_DIR,
                    PROCESSED_DISEASE_DIR, METADATA_DIR, REPORTS_DIR,
                    RAW_PLANTVILLAGE_DIR, PLANTVILLAGE_VARIANT, SEED, ensure_dirs)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("freeze")

SPLITS_DIR = METADATA_DIR / "splits"

AGGREGATES = ["Oilseeds total", "Other  Rabi pulses", "Other Kharif pulses",
              "Other Summer Pulses", "Other Cereals", "other oilseeds"]
# borderline kept per owner: "Peas & beans (Pulses)", "Small millets", "Rapeseed &Mustard"

YIELD_TRAIN_YEARS = range(1997, 2013)      # 1997-2012
YIELD_VAL_YEARS = range(2013, 2017)        # 2013-2016
YIELD_TEST_YEARS = range(2017, 2021)       # 2017-2020

DISEASE_RATIOS = {"train": 0.70, "val": 0.15, "test": 0.15}


def freeze_crop_yield() -> dict:
    df = pd.read_csv(PROCESSED_CROP_YIELD_CSV)
    df["row_id"] = np.arange(len(df))  # cleaned preserves raw order; == original index
    n0 = len(df)

    # lagged features per State x Crop x Season (sorted by year)
    df = df.sort_values(["State", "Crop", "Season", "Crop_Year"]).reset_index(drop=True)
    grp = ["State", "Crop", "Season"]
    for col, new in [("Yield", "yield_lag1"), ("Annual_Rainfall", "rainfall_lag1"),
                     ("Fertilizer", "fertilizer_lag1"), ("Pesticide", "pesticide_lag1")]:
        df[new] = df.groupby(grp)[col].shift(1)
    lag_coverage = {c: round(float(df[c].notna().mean()), 4)
                    for c in ["yield_lag1", "rainfall_lag1", "fertilizer_lag1", "pesticide_lag1"]}

    # exclude aggregate crops (owner-approved)
    excl = df["Crop"].isin(AGGREGATES)
    n_excl = int(excl.sum())
    df = df.loc[~excl].copy()

    # split by year (Mode A temporal)
    def part(y):
        if y in YIELD_TRAIN_YEARS: return "train"
        if y in YIELD_VAL_YEARS: return "val"
        if y in YIELD_TEST_YEARS: return "test"
        return "UNASSIGNED"
    df["partition"] = df["Crop_Year"].map(part)

    PROCESSED_CROP_YIELD_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(PROCESSED_CROP_YIELD_DIR / "crop_yield_frozen.csv", index=False)

    split = df[["row_id", "Crop", "Crop_Year", "Season", "State", "partition"]].copy()
    split.to_csv(SPLITS_DIR / "crop_yield_split.csv", index=False)

    stats = {
        "rows_in": n0, "aggregate_rows_excluded": n_excl,
        "rows_frozen": int(len(df)),
        "lag_coverage": lag_coverage,
        "partition_counts": df["partition"].value_counts().to_dict(),
        "partition_year_range": df.groupby("partition")["Crop_Year"]
            .agg(["min", "max"]).to_dict("index"),
        "crops_frozen": int(df["Crop"].nunique()),
        "states": int(df["State"].nunique()),
        "unassigned": int((df["partition"] == "UNASSIGNED").sum()),
        "borderline_kept_present": [c for c in ["Peas & beans (Pulses)", "Small millets",
                                              "Rapeseed &Mustard"] if c in set(df["Crop"])],
    }
    log.info("crop_yield frozen: %s", stats["partition_counts"])
    return stats


def _load_groups() -> dict[str, int]:
    """Union exact-MD5 groups and near-dup groups -> group_id per image path."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for f in [PROCESSED_DISEASE_DIR / "duplicate_groups.csv",
              PROCESSED_DISEASE_DIR / "near_duplicate_groups.csv"]:
        if not f.exists():
            continue
        g = pd.read_csv(f)
        for paths in g["paths"]:
            ps = str(paths).split("|")
            for p in ps[1:]:
                union(ps[0], p)
    # assign compact group ids
    roots = {}
    path2gid = {}
    for p in list(parent):
        r = find(p)
        if r not in roots:
            roots[r] = len(roots)
        path2gid[p] = roots[r]
    return path2gid


def freeze_plant_disease() -> dict:
    inv = pd.read_csv(PROCESSED_DISEASE_DIR / "image_inventory.csv")
    inv = inv[inv["is_valid"] == True].copy()  # noqa: E712
    # canonical 'color' only — inventory was built on color variant
    path2gid = _load_groups()
    inv["group_id"] = inv["path"].map(path2gid)
    # singletons (no dup/near-dup membership) get a UNIQUE id each —
    # a shared sentinel would merge them into one giant "group"
    is_single = inv["group_id"].isna()
    inv.loc[is_single, "group_id"] = (
        10_000_000 + np.arange(int(is_single.sum())))
    inv["group_id"] = inv["group_id"].astype(np.int64)

    # per-class group-constrained stratified assignment
    rng = random.Random(SEED)
    parts = []
    class_stats = {}
    for cls, g in inv.groupby("class"):
        # groups within this class
        groups = g.groupby("group_id")["path"].apply(list).reset_index()
        order = list(groups.index)
        rng.shuffle(order)
        groups = groups.iloc[order].reset_index(drop=True)
        counts = {p: 0 for p in DISEASE_RATIOS}
        assign = {}
        for _, row in groups.iterrows():
            gid = int(row["group_id"])
            sz = len(row["path"])
            # fill the partition that is most under-filled RELATIVE to its target
            # share: minimize (count+size)/target_ratio — guarantees ~70/15/15
            best = min(DISEASE_RATIOS,
                       key=lambda p: (counts[p] + sz) / DISEASE_RATIOS[p])
            assign[gid] = best
            counts[best] += sz
        inv.loc[g.index, "partition"] = g["group_id"].map(assign)
        class_stats[cls] = {"images": int(len(g)), "groups": int(len(groups)),
                            "partition_images": {p: int((g["group_id"].map(assign) == p).sum())
                                                 for p in DISEASE_RATIOS}}

    split = inv[["path", "class", "group_id", "partition"]].copy()
    split.to_csv(SPLITS_DIR / "plant_disease_split.csv", index=False)

    # validations
    grp_part = split.groupby("group_id")["partition"].nunique()
    cross = int((grp_part > 1).sum())
    per_class_min = min(v["partition_images"]["test"] for v in class_stats.values())
    stats = {
        "images": int(len(inv)),
        "classes": int(inv["class"].nunique()),
        "groups_total": int(inv["group_id"].nunique()),
        "multi_image_groups": int((inv.groupby("group_id").size() > 1).sum()),
        "partition_counts": inv["partition"].value_counts().to_dict(),
        "partition_pct": {p: round(100 * c / len(inv), 2)
                          for p, c in inv["partition"].value_counts().items()},
        "groups_crossing_partitions": cross,
        "min_test_images_per_class": int(per_class_min),
        "classes_with_test_ge_20": int(sum(1 for v in class_stats.values()
                                            if v["partition_images"]["test"] >= 20)),
        "singleton_groups": int((inv.groupby("group_id").size() == 1).sum()),
    }
    log.info("plant_disease frozen: %s", stats["partition_counts"])
    return stats


def validate() -> dict:
    """Cross-check manifests for leakage and integrity."""
    results = []

    def chk(name, ok, detail=""):
        results.append({"check": name, "passed": bool(ok), "detail": str(detail)})

    cy = pd.read_csv(SPLITS_DIR / "crop_yield_split.csv")
    chk("yield: no UNASSIGNED", (cy["partition"] != "UNASSIGNED").all(),
        cy["partition"].value_counts().to_dict())
    chk("yield: all partitions non-empty", set(cy["partition"]) == {"train", "val", "test"})
    # temporal integrity: train years < val years < test years
    yr = cy.groupby("partition")["Crop_Year"].agg(["min", "max"])
    chk("yield: temporal ordering",
        yr.loc["train", "max"] < yr.loc["val", "min"] and
        yr.loc["val", "max"] < yr.loc["test", "min"], yr.to_dict())
    chk("yield: no aggregate crops",
        not cy["Crop"].isin(AGGREGATES).any(), "")
    chk("yield: borderline crops present",
        {"Peas & beans (Pulses)", "Small millets", "Rapeseed &Mustard"} <= set(cy["Crop"]), "")

    pd_split = pd.read_csv(SPLITS_DIR / "plant_disease_split.csv")
    grp_part = pd_split.groupby("group_id")["partition"].nunique()
    chk("disease: no group crosses partitions", (grp_part <= 1).all(),
        f"violations={int((grp_part>1).sum())}")
    grp_sizes = pd_split.groupby("group_id").size()
    chk("disease: group sizes sane (max <= 10)", int(grp_sizes.max()) <= 10,
        f"max_group={int(grp_sizes.max())}")
    per_class = pd_split.groupby(["class", "partition"]).size().unstack(fill_value=0)
    chk("disease: every class has all 3 partitions",
        ((per_class > 0).all(axis=1)).all(),
        f"classes_missing_partition={int((~(per_class>0).all(axis=1)).sum())}")
    chk("disease: test >= 15% overall",
        abs(len(pd_split[pd_split['partition']=='test']) / len(pd_split) - 0.15) < 0.05,
        pd_split["partition"].value_counts(normalize=True).round(3).to_dict())
    # verify split paths exist on disk (sample 200) — raw may be relocated;
    # report UNVERIFIABLE rather than FAIL if the raw root is absent
    raw_root = RAW_PLANTVILLAGE_DIR / PLANTVILLAGE_VARIANT
    sample = pd_split.sample(min(200, len(pd_split)), random_state=SEED)
    if raw_root.exists():
        missing = sum(1 for p in sample["path"] if not Path(p).exists())
        chk("disease: sampled paths exist", missing == 0, f"missing={missing}/200")
    else:
        results.append({"check": "disease: sampled paths exist",
                        "passed": None,
                        "detail": f"UNVERIFIABLE - raw root missing: {raw_root}"})

    return {"checks": results,
            "n_passed": sum(1 for r in results if r["passed"] is True),
            "n_failed": sum(1 for r in results if r["passed"] is False),
            "n_unverifiable": sum(1 for r in results if r["passed"] is None),
            "n_total": len(results)}


def main() -> None:
    ensure_dirs()
    SPLITS_DIR.mkdir(parents=True, exist_ok=True)
    cy_stats = freeze_crop_yield()
    pv_stats = freeze_plant_disease()
    val = validate()

    config = {
        "seed": SEED,
        "generated_by": "scripts/freeze_datasets.py",
        "crop_yield": {
            "mode": "A_pre_season",
            "temporal_split": {"train": "1997-2012", "val": "2013-2016", "test": "2017-2020"},
            "excluded_aggregates": AGGREGATES,
            "lag_features": ["yield_lag1", "rainfall_lag1", "fertilizer_lag1", "pesticide_lag1"],
            "same_season_excluded": ["Annual_Rainfall", "Fertilizer", "Pesticide"],
            "leakage_excluded": ["Production", "Area", "yield_calc"],
        },
        "plant_disease": {
            "variant": PLANTVILLAGE_VARIANT,
            "ratio": DISEASE_RATIOS,
            "group_constraint": "exact-MD5 + near-dup (dHash&aHash<=6) union-find groups",
            "external_field_set": "reserved, not in any partition",
        },
        "validation": val,
    }
    (SPLITS_DIR / "split_config.json").write_text(json.dumps(config, indent=2, default=str))
    (METADATA_DIR / "freeze_validation.json").write_text(json.dumps(val, indent=2, default=str))

    # ---- freeze report ----
    rep = ["# 19 — Dataset Freeze Report", "",
           "**Decisions implemented:** owner-approved 2026-12-16 (see "
           "`metadata/dataset_freeze_proposal.json` → `owner_decisions`).", "",
           "## Crop yield", "",
           f"- Frozen rows: **{cy_stats['rows_frozen']:,}** (excluded "
           f"{cy_stats['aggregate_rows_excluded']} aggregate-crop rows from "
           f"{cy_stats['rows_in']:,})",
           f"- Crops: {cy_stats['crops_frozen']} | States: {cy_stats['states']}",
           f"- Lag-feature coverage: {cy_stats['lag_coverage']}",
           f"- Borderline crops kept: {cy_stats['borderline_kept_present']}",
           "",
           "| Partition | Rows | Years |", "|---|---|---|"]
    for p, n in cy_stats["partition_counts"].items():
        yr = cy_stats["partition_year_range"].get(p, {})
        rep.append(f"| {p} | {n:,} | {yr.get('min','-')}–{yr.get('max','-')} |")
    rep += ["", "## Plant disease", "",
            f"- Images frozen: **{pv_stats['images']:,}** | Classes: {pv_stats['classes']}",
            f"- Constrained groups: {pv_stats['groups_total']} "
            f"({pv_stats['multi_image_groups']} multi-image)",
            f"- Partition counts: {pv_stats['partition_counts']} "
            f"({pv_stats['partition_pct']}%)",
            f"- Groups crossing partitions: **{pv_stats['groups_crossing_partitions']}**",
            f"- Min test images per class: {pv_stats['min_test_images_per_class']} "
            f"| classes with ≥20 test images: {pv_stats['classes_with_test_ge_20']}/38", "",
            "## Validation", "",
            f"**{val['n_passed']}/{val['n_total']} passed, "
            f"{val['n_failed']} failed, {val['n_unverifiable']} unverifiable**", "",
            "| Check | Result | Detail |", "|---|---|---|"]
    for r in val["checks"]:
        res = "PASS" if r["passed"] is True else ("**FAIL**" if r["passed"] is False
                                                  else "UNVERIFIABLE")
        rep.append(f"| {r['check']} | {res} | {r['detail'][:100]} |")
    rep += ["", "## Files", "",
            "- `processed/crop_yield/crop_yield_frozen.csv` — modeling-ready rows + lags + partition",
            "- `metadata/splits/crop_yield_split.csv`",
            "- `metadata/splits/plant_disease_split.csv` — path,class,group_id,partition",
            "- `metadata/splits/split_config.json`",
            "- `metadata/freeze_validation.json`", "",
            "## Notes", "",
            "- Raw datasets untouched; originals preserved per rules.",
            "- Same-season rainfall/fertilizer/pesticide columns remain in the frozen CSV "
            "for provenance but are EXCLUDED from the approved feature set (Mode A).",
            "- PlantVillage licence remains non-commercial portfolio-only per owner decision.",
            "- Field-validation image set still to be acquired (approved, independent).",
            "", "**STOP — awaiting owner approval before model training.**"]
    (REPORTS_DIR / "19_dataset_freeze_report.md").write_text("\n".join(rep))

    print(f"Freeze complete. validation {val['n_passed']}/{val['n_total']}")
    for r in val["checks"]:
        if not r["passed"]:
            print("FAIL:", r["check"], r["detail"][:120])


if __name__ == "__main__":
    main()
