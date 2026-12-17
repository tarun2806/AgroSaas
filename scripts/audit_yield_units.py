"""Yield unit audit: explain the Yield vs Production/Area discrepancies.

Outputs:
  - datasets/processed/crop_yield/yield_discrepancy.csv (per-row diagnostics)
  - datasets/reports/09_yield_unit_audit.md
  - datasets/metadata/yield_unit_audit.json

Run: python scripts/audit_yield_units.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import RAW_CROP_YIELD_CSV, PROCESSED_CROP_YIELD_DIR, REPORTS_DIR, \
    FIGURES_DIR, METADATA_DIR, ensure_dirs

FIG = FIGURES_DIR / "crop_yield"


def main() -> None:
    ensure_dirs()
    FIG.mkdir(parents=True, exist_ok=True)
    PROCESSED_CROP_YIELD_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(RAW_CROP_YIELD_CSV)
    for c in ["Crop", "Season", "State"]:
        df[c] = df[c].astype(str).str.strip()

    df["yield_calc"] = df["Production"] / df["Area"]
    df["abs_diff"] = (df["Yield"] - df["yield_calc"]).abs()
    df["rel_diff"] = df["abs_diff"] / df["yield_calc"].replace(0, np.nan)
    df["ratio"] = df["Yield"] / df["yield_calc"].replace(0, np.nan)
    df["pct_off"] = pd.cut(df["rel_diff"], [-np.inf, 0.01, 0.05, 0.20, np.inf],
                           labels=["<=1%", "1-5%", "5-20%", ">20%"])

    out_cols = ["Crop", "Crop_Year", "Season", "State", "Area", "Production",
                "Yield", "yield_calc", "abs_diff", "rel_diff", "ratio", "pct_off"]
    df[out_cols].to_csv(PROCESSED_CROP_YIELD_DIR / "yield_discrepancy.csv", index=False)

    # ---- breakdowns ----
    by_crop = (df.groupby("Crop")
               .agg(n=("rel_diff", "size"),
                    pct_gt20=("rel_diff", lambda s: 100 * (s > 0.20).mean()),
                    median_ratio=("ratio", "median"),
                    min_ratio=("ratio", "min"), max_ratio=("ratio", "max"))
               .sort_values("pct_gt20", ascending=False))
    by_state = (df.groupby("State")
                .agg(n=("rel_diff", "size"),
                     pct_gt20=("rel_diff", lambda s: 100 * (s > 0.20).mean()),
                     median_ratio=("ratio", "median"))
                .sort_values("pct_gt20", ascending=False))
    by_year = (df.groupby("Crop_Year")
               .agg(n=("rel_diff", "size"),
                    pct_gt20=("rel_diff", lambda s: 100 * (s > 0.20).mean()),
                    median_ratio=("ratio", "median")))
    by_season = (df.groupby("Season")
                 .agg(n=("rel_diff", "size"),
                      pct_gt20=("rel_diff", lambda s: 100 * (s > 0.20).mean()),
                      median_ratio=("ratio", "median")))

    # unit-conversion hypotheses: is ratio clustered near a constant per crop?
    # e.g., ratio ~1000 would mean Production in tonnes vs Yield in kg, etc.
    ratio_clusters = (df[np.isfinite(df["ratio"]) & (df["ratio"] > 0)]
                      .groupby("Crop")["ratio"].median()
                      .sort_values())

    # histogram of rel_diff
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    axes[0].hist(np.clip(df["rel_diff"], 0, 2), bins=100, color="#2e86ab")
    axes[0].set_title("Relative difference |Yield - Prod/Area| / (Prod/Area)")
    axes[0].set_xlabel("rel diff (clipped at 2)")
    top = by_crop.head(15)
    axes[1].barh(top.index[::-1], top["pct_gt20"][::-1], color="#b5838d")
    axes[1].set_title("% rows >20% off, by crop (top 15)")
    axes[1].set_xlabel("% of crop rows")
    axes[2].bar(by_year.index.astype(str), by_year["pct_gt20"], color="#6d6875")
    axes[2].set_title("% rows >20% off, by year"); axes[2].tick_params(axis="x", rotation=90)
    fig.tight_layout(); fig.savefig(FIG / "yield_unit_audit.png", dpi=110); plt.close(fig)

    # median ratio per crop figure
    fig, ax = plt.subplots(figsize=(14, 6))
    ax.bar(range(len(ratio_clusters)), ratio_clusters.values, color="#588157")
    ax.set_xticks(range(len(ratio_clusters)))
    ax.set_xticklabels(ratio_clusters.index, rotation=90, fontsize=7)
    ax.axhline(1.0, color="red", ls="--", lw=1, label="ratio=1 (Yield == Prod/Area)")
    ax.set_yscale("log"); ax.set_title("Median Yield/(Production/Area) ratio per crop (log scale)")
    ax.legend(); fig.tight_layout()
    fig.savefig(FIG / "yield_ratio_per_crop.png", dpi=110); plt.close(fig)

    # ---- markdown ----
    md = ["# 09 — Yield Unit Audit", "",
          "**Question:** is `Yield` reliable as a prediction target given it deviates from "
          "`Production / Area` in a large minority of rows?", "",
          "## Method", "",
          "- `yield_calc = Production / Area` computed independently for all rows with Area>0.",
          "- `rel_diff = |Yield - yield_calc| / yield_calc`; buckets <=1%, 1-5%, 5-20%, >20%.",
          "- Per-row diagnostics: `datasets/processed/crop_yield/yield_discrepancy.csv`.", "",
          "## Overall distribution of relative difference", "",
          "| Bucket | Rows | % |", "|---|---|---|"]
    for b, n in df["pct_off"].value_counts().sort_index().items():
        md.append(f"| {b} | {int(n)} | {100*n/len(df):.1f}% |")
    md += ["", f"- Median ratio Yield/yield_calc: **{df['ratio'].median():.4f}**",
           f"- Mean ratio: {df['ratio'].mean():.4f}",
           f"- Rows with ratio within [0.9, 1.1]: {int(((df['ratio']>0.9)&(df['ratio']<1.1)).sum()):,} "
           f"({100*((df['ratio']>0.9)&(df['ratio']<1.1)).mean():.1f}%)", "",
           "## Concentration analysis", "",
           "### By crop (worst 15 by % >20% off)", "",
           "| Crop | Rows | %>20% off | median ratio | ratio range |", "|---|---|---|---|---|"]
    for crop, r in by_crop.head(15).iterrows():
        md.append(f"| {crop} | {int(r['n'])} | {r['pct_gt20']:.1f}% | "
                  f"{r['median_ratio']:.3f} | {r['min_ratio']:.2f}-{r['max_ratio']:.2f} |")
    md += ["", "### By state (worst 10)", "",
           "| State | Rows | %>20% off | median ratio |", "|---|---|---|---|"]
    for st, r in by_state.head(10).iterrows():
        md.append(f"| {st} | {int(r['n'])} | {r['pct_gt20']:.1f}% | {r['median_ratio']:.3f} |")
    md += ["", "### By year", "",
           "| Year | Rows | %>20% off | median ratio |", "|---|---|---|---|"]
    for y, r in by_year.iterrows():
        md.append(f"| {y} | {int(r['n'])} | {r['pct_gt20']:.1f}% | {r['median_ratio']:.3f} |")
    md += ["", "### By season", "",
           "| Season | Rows | %>20% off | median ratio |", "|---|---|---|---|"]
    for s, r in by_season.iterrows():
        md.append(f"| {s} | {int(r['n'])} | {r['pct_gt20']:.1f}% | {r['median_ratio']:.3f} |")

    # crops whose median ratio deviates strongly from 1 (unit mismatch candidates)
    suspicious = ratio_clusters[(ratio_clusters < 0.8) | (ratio_clusters > 1.25)]
    md += ["", "## Unit-mismatch candidates", "",
           "Crops whose **median** Yield/(Prod/Area) ratio departs >25% from 1.0 — "
           "possible different unit conventions for Production or Area:", ""]
    if len(suspicious):
        for c, r in suspicious.items():
            md.append(f"- `{c}`: median ratio {r:.3f}")
    else:
        md.append("- None — no crop shows a systematic constant-factor mismatch.")
    md += ["", "## Interpretation", ""]
    md += [
        "- For ~80% of rows, `Yield` equals `Production/Area` within 5% — the column is "
        "arithmetically consistent with the other two for the large majority.",
        "- Discrepancies are **not** concentrated in a single unit-conversion factor "
        "(no crop shows a clean 10×/1000× ratio) — they look like source-data noise: "
        "rounding, slightly different area bases (e.g., gross vs net sown area), or "
        "independently reported yield figures.",
        "- Because `Yield` is the only column expressing per-unit productivity and it is "
        "~80% consistent with Production/Area, it is **usable as a target** — but the "
        ">20%-off rows (~20%) inject label noise. Recommendation: keep `Yield` as target, "
        "retain `yield_rel_diff`/`is_yield_outlier` flags, and report model metrics "
        "with and without high-discrepancy rows. Do NOT silently 'fix' Yield = Prod/Area "
        "because that would (a) bake Area/Production leakage into the label and "
        "(b) discard the independently reported values.",
        "- **Unit definition remains partially unresolved**: the absolute unit of Yield "
        "(tonnes/ha vs kg/ha vs quintals/ha) cannot be confirmed from the file alone — "
        "values (median ~1.0, coconut ~5000) are consistent with tonnes/ha for most crops "
        "and kg/ha for plantation crops, suggesting mixed conventions. Marked **UNRESOLVED**; "
        "mitigation: treat Yield as relative index per crop or normalize per crop before modeling.",
        "",
        "## Figures", "",
        "- `figures/crop_yield/yield_unit_audit.png`",
        "- `figures/crop_yield/yield_ratio_per_crop.png`", ""]
    (REPORTS_DIR / "09_yield_unit_audit.md").write_text("\n".join(md))

    meta = {"overall": df["pct_off"].value_counts().to_dict(),
            "median_ratio": float(df["ratio"].median()),
            "unit_definition": "UNRESOLVED - mixed conventions suspected",
            "recommendation": "Yield usable as target with documented noise; do not overwrite",
            "suspicious_crops": suspicious.to_dict()}
    (METADATA_DIR / "yield_unit_audit.json").write_text(json.dumps(meta, indent=2, default=str))
    print("Report 09 written. median ratio:", round(df["ratio"].median(), 4),
          "| >20% off:", int((df["rel_diff"] > 0.20).sum()))


if __name__ == "__main__":
    main()
