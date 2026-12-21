"""Crop yield experiment runner: baselines + missing-value strategy comparison."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeRegressor

from ml.common.metrics import regression_metrics
from ml.common.model_registry import register
from ml.common.reproducibility import env_info, set_seed

from .config import ARTIFACTS, CATEGORICAL, EXPERIMENTS, LAG_FEATURES, NUMERIC_BASE, REPO_ROOT, SEED
from .dataset import get_xy, load_frozen
from .preprocessing import feature_columns, make_preprocessor

log = logging.getLogger("yield.train")

MODELS = {
    "dummy_mean": DummyRegressor(strategy="mean"),
    "linear": LinearRegression(),
    "decision_tree": DecisionTreeRegressor(random_state=SEED, max_depth=12,
                                           min_samples_leaf=10),
    "random_forest": RandomForestRegressor(random_state=SEED, n_estimators=200,
                                           max_depth=None, min_samples_leaf=5,
                                           n_jobs=-1),
    "gradient_boosting": GradientBoostingRegressor(random_state=SEED, n_estimators=300,
                                                   learning_rate=0.05, max_depth=4,
                                                   subsample=0.8),
}

STRATEGIES = {
    "with_lags_imputed": True,
    "no_lags_baseline": False,
}


def run_experiments() -> pd.DataFrame:
    set_seed(SEED)
    df = load_frozen()
    parts = {p: df[df.partition == p] for p in ["train", "val", "test"]}
    results = []
    for strat_name, with_lags in STRATEGIES.items():
        feats = feature_columns(with_lags)
        Xtr, ytr = get_xy(parts["train"], feats)
        Xva, yva = get_xy(parts["val"], feats)
        for mname, model in MODELS.items():
            pipe = Pipeline([("prep", make_preprocessor(with_lags)),
                             ("model", model)])
            t0 = time.time()
            pipe.fit(Xtr, ytr)
            pred = pipe.predict(Xva)
            m = regression_metrics(yva, pred)
            dur = round(time.time() - t0, 1)
            rec = {"experiment": f"{strat_name}__{mname}", "strategy": strat_name,
                   "model": mname, "with_lags": with_lags, "duration_s": dur,
                   "n_features": len(feats), **{f"val_{k}": v for k, v in m.items()}}
            results.append(rec)
            log.info("%s %s: val_RMSE=%.3f val_MAE=%.3f val_R2=%.3f (%.0fs)",
                     strat_name, mname, m["rmse"], m["mae"], m["r2"], dur)
            (EXPERIMENTS / f"{rec['experiment']}.json").write_text(json.dumps(rec, indent=2))
    out = pd.DataFrame(results).sort_values("val_rmse")
    out.to_csv(EXPERIMENTS / "experiment_summary.csv", index=False)
    return out


def select_and_finalize(summary: pd.DataFrame):
    """Pick best val model; refit on train+val; single test evaluation."""
    best = summary.iloc[0]
    strat, mname = best["strategy"], best["model"]
    with_lags = bool(best["with_lags"])
    feats = feature_columns(with_lags)
    df = load_frozen()
    tr_va = df[df.partition.isin(["train", "val"])]
    te = df[df.partition == "test"]

    model = MODELS[mname]
    # fresh instance to avoid state carryover
    model = type(model)(**model.get_params())
    pipe = Pipeline([("prep", make_preprocessor(with_lags)), ("model", model)])

    X_fit = pd.concat([get_xy(tr_va, feats)[0], get_xy(te, feats)[0].head(0)])
    y_fit = pd.concat([get_xy(tr_va, feats)[1], get_xy(te, feats)[1].head(0)])
    t0 = time.time()
    pipe.fit(X_fit, y_fit)
    fit_s = round(time.time() - t0, 1)

    Xte, yte = get_xy(te, feats)
    pred = pipe.predict(Xte)
    test_m = regression_metrics(yte, pred)

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    model_file = ARTIFACTS / f"yield_{strat}_{mname}.joblib"
    joblib.dump({"pipeline": pipe, "features": feats, "strategy": strat,
                 "model": mname}, model_file)

    feat_names = pipe.named_steps["prep"].get_feature_names_out()
    meta = {
        "model_name": f"crop_yield_{mname}",
        "strategy": strat, "with_lags": with_lags,
        "input_features": feats,
        "n_encoded_features": int(len(feat_names)),
        "target": "Yield", "units": "metric tons per hectare (mixed source-dataset units for some crops such as Coconut)",
        "split": {"train": "1997-2012", "val": "2013-2016", "test": "2017-2020",
                  "final_fit": "train+val"},
        "val_metrics": {k: float(best[f"val_{k}"]) for k in
                        ["mae", "rmse", "r2", "median_ae"]},
        "test_metrics": test_m,
        "fit_seconds": fit_s,
        "seed": SEED, "env": env_info(),
        "artifact": str(model_file.relative_to(REPO_ROOT)),
    }
    (ARTIFACTS / "model_metadata.json").write_text(json.dumps(meta, indent=2, default=str))
    (ARTIFACTS / "test_metrics.json").write_text(json.dumps(test_m, indent=2))
    (ARTIFACTS / "feature_names.json").write_text(json.dumps([str(n) for n in feat_names], indent=2))

    reg = register("crop_yield", {
        "model_name": meta["model_name"], "version_note": "final",
        "architecture": mname, "dataset": "crop_yield_frozen.csv (freeze 2026-12-16)",
        "feature_config": {"categorical": CATEGORICAL,
                           "numeric": NUMERIC_BASE + (LAG_FEATURES if with_lags else [])},
        "validation_metrics": meta["val_metrics"],
        "test_metrics": test_m,
        "artifact_path": str(model_file.relative_to(REPO_ROOT)),
        "preprocessing": "ColumnTransformer: OneHotEncoder(handle_unknown=ignore) + "
                         "SimpleImputer(median,add_indicator)+StandardScaler; fit on train+val",
        "seed": SEED, "env": env_info(),
    })
    log.info("FINAL %s/%s test: %s", strat, mname, test_m)
    return meta, reg


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    EXPERIMENTS.mkdir(parents=True, exist_ok=True)
    summary = run_experiments()
    print(summary[["experiment", "val_rmse", "val_mae", "val_r2"]].to_string(index=False))
    meta, reg = select_and_finalize(summary)
    print("SELECTED:", meta["strategy"], meta["model_name"] if "model_name" in meta else meta)
    print("TEST:", meta["test_metrics"])
    print("registry:", reg["version"])


if __name__ == "__main__":
    main()
