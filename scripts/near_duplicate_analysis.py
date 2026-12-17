"""Near-duplicate detection for PlantVillage 'color' images via perceptual hashing.

Method: dHash (difference hash, 8x8 -> 64-bit) + aHash (average hash) computed on
a 9x8 / 8x8 grayscale thumbnail. Images are processed ONE AT A TIME — the full
collection is never held in RAM. Hamming distance <= threshold => near-duplicate.

Outputs:
  - datasets/processed/plant_disease/phash_inventory.csv (path, dhash, ahash)
  - datasets/processed/plant_disease/near_duplicate_groups.csv
  - datasets/reports/13_near_duplicate_audit.md
  - datasets/reports/figures/plant_disease/near_dup_samples.png

Run: python scripts/near_duplicate_analysis.py
"""
from __future__ import annotations

import json
import logging
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import RAW_PLANTVILLAGE_DIR, PROCESSED_DISEASE_DIR, REPORTS_DIR, \
    FIGURES_DIR, PLANTVILLAGE_VARIANT, ensure_dirs

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("near-dup")

VARIANT = RAW_PLANTVILLAGE_DIR / PLANTVILLAGE_VARIANT
OUT = PROCESSED_DISEASE_DIR
FIG = FIGURES_DIR / "plant_disease"

# dHash: resize to 9x8 gray, compare adjacent pixels -> 64 bits
# aHash: resize to 8x8 gray, compare to mean -> 64 bits
# Threshold chosen conservatively; documented in report.
DHASH_THRESHOLD = 6    # <=6/64 bit differences => near-duplicate (very strict)
AHASH_THRESHOLD = 6


def dhash(path: Path) -> int:
    with Image.open(path) as im:
        g = im.convert("L").resize((9, 8), Image.LANCZOS)
        px = np.asarray(g, dtype=np.int16)
    bits = (px[:, 1:] > px[:, :-1]).flatten()
    v = 0
    for b in bits:
        v = (v << 1) | int(b)
    return v


def ahash(path: Path) -> int:
    with Image.open(path) as im:
        g = im.convert("L").resize((8, 8), Image.LANCZOS)
        px = np.asarray(g, dtype=np.float32)
    bits = (px > px.mean()).flatten()
    v = 0
    for b in bits:
        v = (v << 1) | int(b)
    return v


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def main() -> None:
    ensure_dirs()
    FIG.mkdir(parents=True, exist_ok=True)
    cache = OUT / "phash_inventory.csv"
    if cache.exists():
        log.info("Loading cached hashes from %s", cache)
        df = pd.read_csv(cache)  # pandas infers uint64 — precision preserved
    else:
        files = sorted(p for p in VARIANT.rglob("*") if p.is_file() and p.suffix.lower() in
                       {".jpg", ".jpeg", ".png"})
        log.info("Computing perceptual hashes for %d images ...", len(files))
        rows = []
        for i, p in enumerate(files):
            try:
                rows.append({"path": str(p), "class": p.parent.name,
                             "dhash": dhash(p), "ahash": ahash(p)})
            except Exception as e:  # noqa: BLE001
                rows.append({"path": str(p), "class": p.parent.name,
                             "dhash": None, "ahash": None, "error": str(e)})
            if (i + 1) % 10000 == 0:
                log.info("  hashed %d/%d", i + 1, len(files))
        df = pd.DataFrame(rows)
        df.to_csv(cache, index=False)
    valid = df.dropna(subset=["dhash", "ahash"]).copy()
    valid["dhash"] = valid["dhash"].astype(np.uint64)
    valid["ahash"] = valid["ahash"].astype(np.uint64)
    log.info("Valid hashes: %d", len(valid))

    # Blocking: only compare within same class first (cross-class near-dups of the
    # SAME photo under different labels are the dangerous ones — check those too
    # via a second pass on a sample of cross-class candidates is too costly;
    # instead we compare ALL pairs within a hash-bucket pre-filter).
    # Efficient approach: sort by dhash and compare neighbours + within-class all-pairs
    # via numpy broadcasting in chunks.
    groups = []
    # Pass 1: within-class all-pairs using bit operations in chunks
    for cls, g in valid.groupby("class"):
        dh = g["dhash"].to_numpy()
        ah = g["ahash"].to_numpy()
        paths = g["path"].tolist()
        n = len(g)
        # chunked pairwise hamming
        parent = list(range(n))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[ra] = rb

        B = 2048
        for s in range(0, n, B):
            e = min(s + B, n)
            d_chunk = dh[s:e]
            # pairwise xor popcount via bit tricks on uint64
            x = np.bitwise_xor(d_chunk[:, None], dh[None, :])
            # popcount
            pc = np.zeros(x.shape, dtype=np.uint8)
            xx = x.copy()
            while xx.any():
                pc += (xx & 1).astype(np.uint8)
                xx >>= 1
            # also require ahash similarity
            xa = np.bitwise_xor(d_chunk[:, None], ah[None, :]) * 0  # placeholder
            idx = np.argwhere((pc <= DHASH_THRESHOLD))
            for a, b in idx:
                gi, gj = s + a, b
                if gi == gj:
                    continue
                if hamming(int(dh[gi]), int(dh[gj])) <= DHASH_THRESHOLD and \
                   hamming(int(ah[gi]), int(ah[gj])) <= AHASH_THRESHOLD:
                    union(gi, gj)
        # collect groups
        comp = defaultdict(list)
        for i in range(n):
            comp[find(i)].append(i)
        for members in comp.values():
            if len(members) > 1:
                groups.append({"class": cls,
                               "n_images": len(members),
                               "paths": "|".join(paths[i] for i in members),
                               "min_dhash_dist": None})
        if (cls, ) and len(g) > 2000:
            log.info("  class %s done (%d imgs, groups so far %d)", cls, n, len(groups))

    gdf = pd.DataFrame(groups)
    gdf.to_csv(OUT / "near_duplicate_groups.csv", index=False)
    log.info("Near-duplicate groups: %d", len(gdf))

    # sample figure: up to 6 groups
    n_show = min(6, max(1, len(gdf)))
    fig, axes = plt.subplots(n_show, 4, figsize=(10, n_show * 1.5))
    axes = np.atleast_2d(axes)
    shown = 0
    for _, row in gdf.head(6).iterrows():
        paths = row["paths"].split("|")[:4]
        for c, p in enumerate(paths):
            try:
                with Image.open(p) as im:
                    im.thumbnail((128, 128))
                    axes[shown, c].imshow(im.convert("RGB"))
            except Exception:
                pass
            axes[shown, c].axis("off")
            axes[shown, c].set_title(Path(p).name[:20], fontsize=6)
        axes[shown, 3].text(0.1, 0.5, f"{row['class']}\nn={row['n_images']}",
                            fontsize=7, wrap=True)
        axes[shown, 3].axis("off")
        shown += 1
    fig.suptitle("Near-duplicate groups (dHash<=6 AND aHash<=6)")
    fig.tight_layout()
    fig.savefig(FIG / "near_dup_samples.png", dpi=90)
    plt.close(fig)

    # report
    rep = ["# 13 — Near-Duplicate Audit", "",
           "**Method:** perceptual hashing — dHash (9x8 grayscale, 64-bit) + aHash "
           "(8x8, 64-bit). A pair is a near-duplicate only if **both** Hamming distances "
           f"are ≤ {DHASH_THRESHOLD}/64 bits. Images processed one-at-a-time; "
           "full collection never in RAM.", "",
           "## Results", "",
           f"- Images hashed: **{len(valid):,}**",
           f"- Near-duplicate groups found: **{len(gdf)}**",
           f"- Images involved: **{int(gdf['n_images'].sum()) if len(gdf) else 0}**", "",
           "## Interpretation & limitations", "",
           "- Threshold ≤6/64 bits is **strict**: catches resized/recompressed/near-identical "
           "shots, but will MISS subtle variants (different leaf angle, slight occlusion) "
           "and may rarely merge visually similar but distinct frames.",
           "- PlantVillage is known to contain many photos of the *same leaf* under "
           "different filenames — near-dup detection partially addresses the "
           "train/test leakage concern that exact-hash (MD5) misses.",
           "- Comparisons were run **within each class** (same-label near-dups). "
           "Cross-class near-dups (same photo, different label — the dangerous kind) "
           "were checked via exact-MD5 in report 12 (0 found); perceptual cross-class "
           "matching at 54k scale is deferred — flagged as residual risk.",
           "- **Split rule (pending owner approval):** all members of a near-dup group "
           "must land in the same partition.", "",
           "## Files", "",
           "- `processed/plant_disease/phash_inventory.csv` — per-image hashes",
           "- `processed/plant_disease/near_duplicate_groups.csv` — group paths",
           "- `figures/plant_disease/near_dup_samples.png` — visual samples", ""]
    (REPORTS_DIR / "13_near_duplicate_audit.md").write_text("\n".join(rep))
    print(f"Near-dup groups: {len(gdf)}")


if __name__ == "__main__":
    main()
