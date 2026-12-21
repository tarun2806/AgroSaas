"""Crop yield evaluation: metrics, error analysis, plots."""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from sklearn.metrics import mean_absolute_error

from ml.common.metrics import regression_metrics

from .config import ARTIFACTS, REPORTS
from .dataset import get_xy, load_frozen


def evaluate_saved(model_path: Path = None, out_dir: Path = None,
                   min_n: int = 30, write_outputs: bool = True):
    model_path = model_path or ARTIFACTS / "model_metadata.json"
    meta = json.loads(model_path.read_text())
    bundle_path = Path(meta["artifact"])
    if not bundle_path.exists():
        # metadata may store an absolute path from the training machine;
        # the bundle always lives in this module's artifacts directory
        bundle_path = ARTIFACTS / bundle_path.name
    bundle = joblib.load(bundle_path)
    pipe, feats = bundle["pipeline"], bundle["features"]

    df = load_frozen()
    te = df[df.partition == "test"]
    Xte, yte = get_xy(te, feats)
    pred = pipe.predict(Xte)
    te = te.assign(y_true=yte.values, y_pred=pred,
                   resid=pred - yte.values)

    m = regression_metrics(yte, pred)
    target_dir = out_dir or ARTIFACTS
    if write_outputs:
        target_dir.mkdir(parents=True, exist_ok=True)
        # plots
        fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
        axes[0].scatter(yte, pred, s=6, alpha=0.3)
        lim = [min(yte.min(), pred.min()), max(yte.max(), pred.max())]
        axes[0].plot(lim, lim, "r--", lw=1)
        axes[0].set_xlabel("Actual Yield"); axes[0].set_ylabel("Predicted Yield")
        axes[0].set_title(f"Test: MAE={m['mae']:.2f} RMSE={m['rmse']:.2f} R²={m['r2']:.3f}")
        axes[1].hist(te["resid"], bins=60, color="steelblue")
        axes[1].axvline(0, color="k", lw=1); axes[1].set_xlabel("Residual (pred − true)")
        axes[1].set_title("Residual distribution")
        axes[2].scatter(yte, te["resid"], s=6, alpha=0.3)
        axes[2].axhline(0, color="r", lw=1); axes[2].set_xlabel("Actual Yield")
        axes[2].set_ylabel("Residual"); axes[2].set_title("Residuals vs actual")
        fig.tight_layout()
        fig.savefig(target_dir / "test_diagnostics.png", dpi=110)
        plt.close(fig)

    # error analysis by crop/state/season/year
    rows = []
    for col in ["Crop", "State", "Season", "Crop_Year"]:
        g = te.groupby(col).apply(
            lambda d: pd.Series({"n": len(d),
                                 "mae": mean_absolute_error(d.y_true, d.y_pred),
                                 "bias": float((d.y_pred - d.y_true).mean())}),
            include_groups=False).reset_index()
        g["group"] = col
        g["low_sample"] = g["n"] < 30
        rows.append(g)
    err = pd.concat(rows, ignore_index=True)

    # worst crops by MAE (configurable min_n; low_sample flags n < 30 such as Coconut)
    crop_err = err[(err.group == "Crop") & (err.n >= min_n)].sort_values("mae", ascending=False)
    if write_outputs:
        err.to_csv(target_dir / "error_analysis.csv", index=False)
        crop_err.head(15).to_csv(target_dir / "worst_crops.csv", index=False)

    return {"metrics": m, "min_n": min_n,
            "error_analysis": str(target_dir / "error_analysis.csv"),
            "worst_crops": crop_err.head(10).to_dict("records")}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Evaluate saved crop yield model")
    parser.add_argument("--min-n", type=int, default=30,
                        help="Minimum test samples per crop in worst_crops (use 1 to include Coconut n=25)")
    parser.add_argument("--no-write", action="store_true",
                        help="Do not overwrite diagnostic CSV/PNG outputs")
    args = parser.parse_args()
    print(json.dumps(
        evaluate_saved(min_n=args.min_n, write_outputs=not args.no_write),
        indent=2, default=str)[:3000])
