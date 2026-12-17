"""Crop yield EDA: univariate, bivariate, multivariate analysis.

Outputs:
  - figures under datasets/reports/figures/crop_yield_*.png
  - datasets/reports/02_crop_yield_eda_report.md
  - datasets/metadata/crop_yield_eda_stats.json

Run: python scripts/analyze_crop_yield.py
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import RAW_CROP_YIELD_CSV, REPORTS_DIR, FIGURES_DIR, METADATA_DIR, ensure_dirs

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("cy-eda")

sns.set_theme(style="whitegrid")

def log10s(s: pd.Series) -> np.ndarray:
    """log10 of a series, safe for zeros/ints (cast to float before clipping)."""
    return np.log10(pd.to_numeric(s, errors="coerce").astype(float).clip(lower=1e-9).to_numpy())


FIG = FIGURES_DIR / "crop_yield"

NUMERIC = ["Area", "Production", "Annual_Rainfall", "Fertilizer", "Pesticide", "Yield"]
CATEGORICAL = ["Crop", "Season", "State"]


def load() -> pd.DataFrame:
    df = pd.read_csv(RAW_CROP_YIELD_CSV)
    # whitespace hygiene for reporting only (raw file untouched)
    for c in ["Crop", "Season", "State"]:
        df[c] = df[c].astype(str).str.strip()
    return df


def univariate(df: pd.DataFrame, stats: dict) -> list[str]:
    md = ["## Univariate analysis", ""]
    # numeric distributions
    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    for ax, col in zip(axes.ravel(), NUMERIC):
        s = df[col]
        ax.hist(log10s(s), bins=50, color="#2e86ab", alpha=0.85)
        ax.set_title(f"log10({col})")
        ax.set_xlabel(col)
    fig.suptitle("Numeric feature distributions (log10 scale)")
    fig.tight_layout()
    fig.savefig(FIG / "univariate_numeric_hist.png", dpi=110)
    plt.close(fig)

    # boxplots
    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    for ax, col in zip(axes.ravel(), NUMERIC):
        ax.boxplot(log10s(df[col]), vert=True)
        ax.set_title(f"log10({col})")
    fig.tight_layout()
    fig.savefig(FIG / "univariate_numeric_box.png", dpi=110)
    plt.close(fig)

    md.append("Histograms and boxplots (log10 scale, since magnitudes span orders of "
              "magnitude) saved under `figures/crop_yield/`.")
    md.append("")
    md.append("| Column | min | p1 | median | p99 | max | skew |")
    md.append("|---|---|---|---|---|---|---|")
    for col in NUMERIC:
        s = df[col]
        stats[f"univariate_{col}"] = {
            "min": float(s.min()), "p1": float(s.quantile(.01)),
            "median": float(s.median()), "p99": float(s.quantile(.99)),
            "max": float(s.max()), "skew": float(s.skew()),
            "zeros": int((s == 0).sum()),
        }
        u = stats[f"univariate_{col}"]
        md.append(f"| {col} | {u['min']:.3g} | {u['p1']:.3g} | {u['median']:.3g} | "
                  f"{u['p99']:.3g} | {u['max']:.3g} | {u['skew']:.2f} |")
    md.append("")

    # categorical frequencies
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    for ax, col in zip(axes, CATEGORICAL):
        vc = df[col].value_counts()
        ax.barh(vc.index[:15][::-1], vc.values[:15][::-1], color="#588157")
        ax.set_title(f"Top 15 {col}")
        ax.set_xlabel("records")
    fig.tight_layout()
    fig.savefig(FIG / "univariate_categorical.png", dpi=110)
    plt.close(fig)

    md.append("### Categorical distributions")
    md.append("")
    for col in CATEGORICAL:
        vc = df[col].value_counts()
        stats[f"categorical_{col}"] = {"n_unique": int(df[col].nunique()),
                                       "top10": vc.head(10).to_dict()}
        md.append(f"- **{col}**: {df[col].nunique()} unique values; top: " +
                  ", ".join(f"{k} ({v})" for k, v in vc.head(5).items()))
    md.append("")

    # year distribution
    yr = df.groupby("Crop_Year").size()
    stats["records_per_year"] = yr.to_dict()
    md.append("### Records per year")
    md.append("")
    md.append("| Year | Records |")
    md.append("|---|---|")
    for y, n in yr.items():
        md.append(f"| {y} | {n} |")
    md.append("")
    return md


def bivariate(df: pd.DataFrame, stats: dict) -> list[str]:
    md = ["## Bivariate analysis", ""]
    pairs = [("Area", "Production"), ("Area", "Yield"), ("Production", "Yield"),
             ("Annual_Rainfall", "Production"), ("Annual_Rainfall", "Yield"),
             ("Fertilizer", "Production"), ("Fertilizer", "Yield"),
             ("Pesticide", "Production"), ("Crop_Year", "Production")]
    fig, axes = plt.subplots(3, 3, figsize=(18, 14))
    for ax, (x, y) in zip(axes.ravel(), pairs):
        ax.scatter(log10s(df[x]) if x != "Crop_Year" else df[x].to_numpy(),
                   log10s(df[y]), s=4, alpha=0.25, color="#b5838d")
        ax.set_xlabel(x); ax.set_ylabel(f"log10({y})" if y != "Crop_Year" else y)
    fig.suptitle("Pairwise relationships (log10 where magnitudes are large)")
    fig.tight_layout()
    fig.savefig(FIG / "bivariate_scatter.png", dpi=110)
    plt.close(fig)

    md.append("Scatter grid saved: `figures/crop_yield/bivariate_scatter.png`.")
    md.append("")
    md.append("| Pair | Pearson r (raw) | Spearman r |")
    md.append("|---|---|---|")
    for x, y in pairs:
        pr = df[x].corr(df[y])
        sr = df[x].corr(df[y], method="spearman")
        stats.setdefault("correlations", {})[f"{x}~{y}"] = {"pearson": float(pr), "spearman": float(sr)}
        md.append(f"| {x} vs {y} | {pr:.3f} | {sr:.3f} |")
    md.append("")

    # categorical vs numeric (top categories only for readability)
    for cat, num in [("Crop", "Production"), ("State", "Production"),
                     ("Season", "Production"), ("Crop", "Yield"), ("State", "Yield")]:
        top = df[cat].value_counts().head(12).index
        sub = df[df[cat].isin(top)]
        order = sub.groupby(cat)[num].median().sort_values(ascending=False).index
        fig, ax = plt.subplots(figsize=(11, 5))
        sns.boxplot(data=sub, x=cat, y=num, order=order, ax=ax, showfliers=False,
                    color="#6d6875")
        ax.set_yscale("log")
        ax.set_title(f"{num} by {cat} (top 12, median, log scale, no fliers)")
        ax.tick_params(axis="x", rotation=45)
        fig.tight_layout()
        fig.savefig(FIG / f"bivar_{num}_by_{cat}.png", dpi=110)
        plt.close(fig)
    md.append("Category-vs-numeric boxplots (log y-scale, fliers hidden) saved per pair.")
    md.append("")
    return md


def multivariate(df: pd.DataFrame, stats: dict) -> list[str]:
    md = ["## Multivariate analysis", ""]
    corr = df[NUMERIC].corr()
    stats["correlation_matrix"] = corr.round(4).to_dict()
    fig, ax = plt.subplots(figsize=(9, 7))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0, ax=ax)
    ax.set_title("Numeric feature correlation matrix")
    fig.tight_layout()
    fig.savefig(FIG / "multivariate_corr_heatmap.png", dpi=110)
    plt.close(fig)
    md.append("Correlation heatmap: `figures/crop_yield/multivariate_corr_heatmap.png`.")
    md.append("")
    md.append("| Pair | r |")
    md.append("|---|---|")
    for i, c1 in enumerate(NUMERIC):
        for c2 in NUMERIC[i + 1:]:
            md.append(f"| {c1} vs {c2} | {corr.loc[c1, c2]:.3f} |")
    md.append("")

    # crop x state pivot for production (top crops only)
    top_crops = df["Crop"].value_counts().head(8).index
    pivot = (df[df["Crop"].isin(top_crops)]
             .groupby(["Crop", "State"])["Production"].sum()
             .unstack(fill_value=0))
    fig, ax = plt.subplots(figsize=(14, 6))
    sns.heatmap(np.log10(pivot.replace(0, np.nan).astype(float)), annot=False, cmap="YlGnBu", ax=ax)
    ax.set_title("log10(total Production) — top 8 crops × states")
    fig.tight_layout()
    fig.savefig(FIG / "multivariate_crop_state_production.png", dpi=110)
    plt.close(fig)
    md.append("Crop×state production heatmap saved.")
    md.append("")
    return md


def main() -> None:
    ensure_dirs()
    FIG.mkdir(parents=True, exist_ok=True)
    df = load()
    log.info("Loaded %d rows", len(df))
    stats: dict = {"n_rows": int(len(df)), "columns": list(df.columns)}

    parts = ["# 02 — Crop Yield EDA Report", "",
             "**Dataset:** `datasets/raw/crop_yield/crop_yield.csv` (19,689 rows × 10 cols)",
             "**Generated by:** `scripts/analyze_crop_yield.py` — all figures in `datasets/reports/figures/crop_yield/`", ""]
    parts += univariate(df, stats)
    parts += bivariate(df, stats)
    parts += multivariate(df, stats)

    parts += ["## Caveats", "",
              "- Correlation is not causation; `Production`, `Area`, and `Yield` are "
              "arithmetically related (Yield = Production / Area, pending unit check) — "
              "their mutual correlations are mechanical, not independent evidence.",
              "- `Fertilizer`/`Pesticide` are totals per state-crop-season, not per-hectare "
              "intensities; comparisons across differing `Area` must normalize first.",
              "- Season strings contain trailing whitespace in raw file (cleaned copy fixes this).",
              ""]
    (REPORTS_DIR / "02_crop_yield_eda_report.md").write_text("\n".join(parts))
    (METADATA_DIR / "crop_yield_eda_stats.json").write_text(json.dumps(stats, indent=2, default=str))
    log.info("Wrote EDA report and stats.")


if __name__ == "__main__":
    main()
