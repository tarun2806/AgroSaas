"""PlantVillage image dataset analysis (canonical 'color' variant).

Processes images in batches; never loads full images into RAM (PIL header
reads + verify only). Originals are never modified.

Outputs:
  - datasets/processed/plant_disease/image_inventory.csv
  - datasets/processed/plant_disease/class_distribution.csv
  - datasets/processed/plant_disease/duplicate_groups.csv
  - datasets/processed/plant_disease/corrupt_images.csv
  - datasets/processed/plant_disease/processing_metadata.json
  - datasets/reports/figures/plant_disease/*.png
  - datasets/reports/04_plant_disease_analysis_report.md
  - datasets/reports/05_plant_disease_quality_report.md

Run: python scripts/analyze_plant_disease.py
"""
from __future__ import annotations

import hashlib
import json
import logging
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image, ImageFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (RAW_PLANTVILLAGE_DIR, PROCESSED_DISEASE_DIR, REPORTS_DIR,
                    FIGURES_DIR, METADATA_DIR, PLANTVILLAGE_VARIANT, SEED,
                    ensure_dirs)

ImageFile.LOAD_TRUNCATED_IMAGES = False  # strict: truncated files = corrupt
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pv-analysis")

FIG = FIGURES_DIR / "plant_disease"
VARIANT_DIR = RAW_PLANTVILLAGE_DIR / PLANTVILLAGE_VARIANT
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"}
MIN_DIM = 32          # images smaller than this on either side are flagged 'tiny'
DUP_SAMPLE_BYTES = 1 << 20


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def scan_images() -> tuple[pd.DataFrame, list[dict]]:
    """Return inventory dataframe + list of corrupt file records."""
    rows, corrupt = [], []
    files = sorted(p for p in VARIANT_DIR.rglob("*") if p.is_file())
    imgs = [p for p in files if p.suffix.lower() in IMAGE_EXTS]
    non_imgs = [p for p in files if p.suffix.lower() not in IMAGE_EXTS]
    log.info("Scanning %d image files (%d non-image files skipped)", len(imgs), len(non_imgs))

    for i, p in enumerate(imgs):
        cls = p.parent.name
        rec = {"path": str(p), "class": cls, "size_bytes": p.stat().st_size,
               "extension": p.suffix.lower()}
        try:
            with Image.open(p) as im:
                rec.update(width=im.width, height=im.height,
                           mode=im.mode, format=im.format)
                im.verify()  # structural check without full decode
            # verify() closes the file; reopen to confirm decodability of a small crop
            with Image.open(p) as im:
                im.draft("RGB", (64, 64))
                im.load()
        except Exception as e:  # noqa: BLE001 - record any decode failure
            rec.update(width=None, height=None, mode=None, format=None,
                       error=f"{type(e).__name__}: {e}")
            corrupt.append(rec)
        rows.append(rec)
        if (i + 1) % 5000 == 0:
            log.info("  scanned %d/%d", i + 1, len(imgs))
    for p in non_imgs:
        corrupt.append({"path": str(p), "class": p.parent.name,
                        "size_bytes": p.stat().st_size, "extension": p.suffix.lower(),
                        "error": "non-image file in image tree"})
    df = pd.DataFrame(rows)
    df["is_valid"] = df["error"].isna() if "error" in df else True
    return df, corrupt


def add_quality_flags(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    valid = df["is_valid"]
    df["flag_tiny"] = valid & ((df["width"] < MIN_DIM) | (df["height"] < MIN_DIM))
    df["flag_grayscale_mode"] = valid & df["mode"].isin(["L", "LA", "1"])
    df["flag_unusual_ext"] = ~df["extension"].isin([".jpg", ".jpeg"])
    # near-square / extreme aspect checks
    df["aspect"] = df["height"] / df["width"].replace(0, np.nan)
    df["flag_extreme_aspect"] = valid & ((df["aspect"] < 0.2) | (df["aspect"] > 5.0))
    return df


def find_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Exact duplicates via MD5 over valid images."""
    valid = df[df["is_valid"]].copy()
    log.info("Hashing %d valid images for duplicate detection ...", len(valid))
    hashes = {}
    for i, (_, row) in enumerate(valid.iterrows()):
        p = Path(row["path"])
        try:
            hashes[row["path"]] = md5_file(p)
        except OSError as e:
            hashes[row["path"]] = f"ERROR:{e}"
        if (i + 1) % 10000 == 0:
            log.info("  hashed %d/%d", i + 1, len(valid))
    valid["md5"] = valid["path"].map(hashes)
    groups = valid[valid["md5"].str.len() == 32].groupby("md5")["path"].apply(list)
    dup_groups = groups[groups.str.len() > 1]
    dup_rows = []
    for md5, paths in dup_groups.items():
        classes = {Path(p).parent.name for p in paths}
        dup_rows.append({"md5": md5, "n_copies": len(paths),
                         "n_classes": len(classes),
                         "cross_class": len(classes) > 1,
                         "paths": "|".join(paths)})
    dup_df = pd.DataFrame(dup_rows)
    n_dup_files = int(sum(d["n_copies"] - 1 for d in dup_rows)) if dup_rows else 0
    stats = {"n_duplicate_groups": len(dup_rows),
             "n_extra_copies": n_dup_files,
             "n_cross_class_groups": int(sum(1 for d in dup_rows if d["cross_class"]))}
    return dup_df, stats


def contact_sheet(df: pd.DataFrame, out_path: Path, per_class: int = 4) -> None:
    """One contact sheet: rows=classes, cols=sample images."""
    classes = sorted(df["class"].unique())
    rng = random.Random(SEED)
    fig, axes = plt.subplots(len(classes), per_class,
                             figsize=(per_class * 1.6, len(classes) * 1.6))
    if len(classes) == 1:
        axes = np.array([axes])
    for r, cls in enumerate(classes):
        paths = df[df["class"] == cls]["path"].tolist()
        picks = rng.sample(paths, min(per_class, len(paths)))
        for c in range(per_class):
            ax = axes[r, c]
            ax.axis("off")
            if c < len(picks):
                try:
                    with Image.open(picks[c]) as im:
                        im = im.convert("RGB")
                        im.thumbnail((128, 128))
                        ax.imshow(im)
                except Exception:
                    ax.text(0.5, 0.5, "ERR", ha="center", va="center")
            if c == 0:
                ax.set_ylabel(cls, fontsize=7, rotation=0, ha="right",
                              va="center", labelpad=40)
    fig.suptitle("PlantVillage 'color' — 4 random samples per class", fontsize=12)
    fig.tight_layout()
    fig.savefig(out_path, dpi=90)
    plt.close(fig)


def main() -> None:
    ensure_dirs()
    FIG.mkdir(parents=True, exist_ok=True)
    PROCESSED_DISEASE_DIR.mkdir(parents=True, exist_ok=True)

    df, corrupt = scan_images()
    df = add_quality_flags(df)
    df.to_csv(PROCESSED_DISEASE_DIR / "image_inventory.csv", index=False)

    # class distribution
    dist = (df[df["is_valid"]].groupby("class")
            .agg(n_images=("path", "count"),
                 min_w=("width", "min"), max_w=("width", "max"),
                 min_h=("height", "min"), max_h=("height", "max"),
                 mean_w=("width", "mean"), mean_h=("height", "mean"),
                 mean_kb=("size_bytes", lambda s: s.mean() / 1024))
            .reset_index().sort_values("n_images", ascending=False))
    dist["pct"] = (100 * dist["n_images"] / dist["n_images"].sum()).round(3)
    dist.to_csv(PROCESSED_DISEASE_DIR / "class_distribution.csv", index=False)

    corrupt_df = pd.DataFrame(corrupt)
    corrupt_df.to_csv(PROCESSED_DISEASE_DIR / "corrupt_images.csv", index=False)

    dup_df, dup_stats = find_duplicates(df)
    if len(dup_df):
        dup_df.to_csv(PROCESSED_DISEASE_DIR / "duplicate_groups.csv", index=False)

    # figures
    fig, ax = plt.subplots(figsize=(12, 7))
    dd = dist.sort_values("n_images").tail(38)
    ax.barh(dd["class"], dd["n_images"], color="#588157")
    ax.set_title("Images per class (ascending)"); ax.set_xlabel("count")
    fig.tight_layout(); fig.savefig(FIG / "class_distribution.png", dpi=110); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(df.loc[df["is_valid"], "width"], bins=60, alpha=0.6, label="width")
    ax.hist(df.loc[df["is_valid"], "height"], bins=60, alpha=0.6, label="height")
    ax.set_title("Image dimension distribution"); ax.legend()
    fig.tight_layout(); fig.savefig(FIG / "dimension_distribution.png", dpi=110); plt.close(fig)

    contact_sheet(df[df["is_valid"]], FIG / "class_samples_grid.png")

    meta = {
        "variant": PLANTVILLAGE_VARIANT,
        "variant_dir": str(VARIANT_DIR),
        "n_files_seen": int(len(df) + len(corrupt)),
        "n_images": int(len(df)),
        "n_valid": int(df["is_valid"].sum()),
        "n_corrupt_or_nonimage": int(len(corrupt)),
        "n_classes": int(df["class"].nunique()),
        "flags": {c: int(df[c].sum()) for c in
                  ["flag_tiny", "flag_grayscale_mode", "flag_unusual_ext", "flag_extreme_aspect"]},
        "duplicates": dup_stats,
        "size_bytes_total": int(df["size_bytes"].sum()),
        "width_range": [int(df["width"].min()), int(df["width"].max())],
        "height_range": [int(df["height"].min()), int(df["height"].max())],
        "modes": df["mode"].value_counts().to_dict(),
        "formats": df["format"].value_counts().to_dict(),
        "imbalance_ratio": float(dist["n_images"].max() / dist["n_images"].min()),
    }
    (PROCESSED_DISEASE_DIR / "processing_metadata.json").write_text(json.dumps(meta, indent=2))

    # ---------- reports ----------
    vd = df[df["is_valid"]]
    rep4 = ["# 04 — Plant Disease (PlantVillage) Analysis Report", "",
            "**Variant analyzed:** `color` (original RGB). `grayscale` and `segmented` are "
            "derived copies of the same images — analyzed via inventory, not re-scanned.",
            "**Script:** `scripts/analyze_plant_disease.py`", "",
            "## Inventory", "",
            f"- Image files in `color/`: **{meta['n_images']:,}** across **{meta['n_classes']} classes**",
            f"- Valid images: **{meta['n_valid']:,}** | Corrupt/unreadable/non-image: **{meta['n_corrupt_or_nonimage']}**",
            f"- Total size: {meta['size_bytes_total']/1e9:.2f} GB",
            f"- Formats: {meta['formats']} | Modes: {meta['modes']}",
            f"- Width range: {meta['width_range']} px | Height range: {meta['height_range']} px",
            f"- Class imbalance ratio (max/min): **{meta['imbalance_ratio']:.2f}**", "",
            "## Class distribution", "",
            "| Class | Images | % |", "|---|---|---|"]
    for _, r in dist.iterrows():
        rep4.append(f"| `{r['class']}` | {int(r['n_images']):,} | {r['pct']}% |")
    rep4 += ["", "## Duplicate analysis", "",
             f"- Exact-duplicate groups (MD5): **{dup_stats['n_duplicate_groups']}** groups, "
             f"**{dup_stats['n_extra_copies']}** extra copies.",
             f"- Groups spanning multiple classes (same image labelled differently — "
             f"a known PlantVillage issue): **{dup_stats['n_cross_class_groups']}**.",
             "- Full group list: `datasets/processed/plant_disease/duplicate_groups.csv`.",
             "- **Split implication:** duplicate groups MUST stay in the same partition; "
             "cross-class duplicates mean the same leaf photo appears under two labels — "
             "these groups should be quarantined or assigned to a single canonical class "
             "before training (decision deferred to model phase, documented here).", "",
             "## Figures", "",
             "- `figures/plant_disease/class_distribution.png`",
             "- `figures/plant_disease/dimension_distribution.png`",
             "- `figures/plant_disease/class_samples_grid.png` (4 random samples/class)", ""]
    (REPORTS_DIR / "04_plant_disease_analysis_report.md").write_text("\n".join(rep4))

    rep5 = ["# 05 — Plant Disease Image Quality Report", "",
            "**Script:** `scripts/analyze_plant_disease.py` — strict decode check "
            "(`Image.verify()` + reopen-and-load), originals untouched.", "",
            "## Quality flags", "",
            "| Check | Count | Action |", "|---|---|---|"]
    flag_actions = {
        "flag_tiny": "Retain but flag; too-small images may hurt training — review list in inventory CSV.",
        "flag_grayscale_mode": "Retain; convert('RGB') at training time.",
        "flag_unusual_ext": "Retain; PIL handles format — normalize at training.",
        "flag_extreme_aspect": "Retain; extreme aspect ratios may be panorama/non-leaf shots — review.",
    }
    for f, n in meta["flags"].items():
        rep5.append(f"| `{f}` | {n} | {flag_actions[f]} |")
    rep5 += ["", "## Corrupt / unreadable files", "",
             f"- **{meta['n_corrupt_or_nonimage']}** files failed strict decode or are non-images "
             "(full list: `datasets/processed/plant_disease/corrupt_images.csv`).",
             "- These are EXCLUDED from the valid pool but kept on disk (originals untouched).", "",
             "## Processing metadata", "",
             "- `datasets/processed/plant_disease/processing_metadata.json` — counts, flags, "
             "duplicate stats, dimension ranges, format/mode distribution.",
             "- `datasets/processed/plant_disease/image_inventory.csv` — per-image metadata "
             "(path, class, size, dimensions, mode, flags).", "",
             "## Notes", "",
             "- No images were resized, converted, or augmented — originals preserved per rules.",
             "- 'Blank image' detection was not automated beyond decode checks; the contact "
             "sheet (`class_samples_grid.png`) is provided for manual visual spot-check.",
             "- Perceptual-hash near-duplicate detection was NOT run (impractical at 54k scale "
             "in this pass); exact MD5 duplicates + known cross-class issue documented instead. "
             "Recommended before training: near-dup clustering on a sample to size the problem.",
             ""]
    (REPORTS_DIR / "05_plant_disease_quality_report.md").write_text("\n".join(rep5))
    log.info("Done. valid=%d corrupt=%d dup_groups=%d",
             meta["n_valid"], meta["n_corrupt_or_nonimage"], dup_stats["n_duplicate_groups"])


if __name__ == "__main__":
    main()
