"""Model tests: loading, preprocessing, serialization, inference."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))


def test_yield_frozen_schema():
    from ml.crop_yield.config import FROZEN_CSV
    df = pd.read_csv(FROZEN_CSV, nrows=5)
    for c in ["Crop", "State", "Season", "Crop_Year", "Yield", "partition"]:
        assert c in df.columns


def test_yield_preprocessor_fit_predict():
    from ml.crop_yield.dataset import get_xy, load_frozen
    from ml.crop_yield.preprocessing import feature_columns, make_preprocessor
    df = load_frozen()
    tr = df[df.partition == "train"].head(200)
    feats = feature_columns(True)
    X, y = get_xy(tr, feats)
    prep = make_preprocessor(True)
    Xt = prep.fit_transform(X, y)
    assert Xt.shape[0] == len(tr)
    assert Xt.shape[1] > 0
    # transform-only on val-like unseen categories must not crash
    va = df[df.partition == "val"].head(50)
    Xv, _ = get_xy(va, feats)
    Xvt = prep.transform(Xv)
    assert Xvt.shape[1] == Xt.shape[1]


def test_yield_model_reload_and_predict(tmp_path=None):
    from ml.crop_yield.predict import predict_records
    preds = predict_records([{"Crop": "Rice", "State": "Karnataka",
                              "Season": "Kharif", "Crop_Year": 2021,
                              "yield_lag1": 2.0, "rainfall_lag1": 900.0,
                              "fertilizer_lag1": 120.0, "pesticide_lag1": 3.0}])
    assert len(preds) == 1 and np.isfinite(preds[0]) and preds[0] > 0


def test_disease_split_manifest():
    from ml.plant_disease.dataset import class_index, load_split
    df = load_split()
    assert len(df) == 54305
    assert df["class"].nunique() == 38
    assert set(df["partition"].unique()) == {"train", "val", "test"}
    c2i = class_index(df)
    assert len(c2i) == 38 and len(set(c2i.values())) == 38


def test_disease_group_constraint():
    df = pd.read_csv(REPO / "datasets/metadata/splits/plant_disease_split.csv",
                     usecols=["group_id", "partition"])
    multi = df[df.group_id < 10_000_000]  # constrained groups only
    assert (multi.groupby("group_id")["partition"].nunique() <= 1).all()


def test_disease_model_files_exist():
    art = REPO / "ml/artifacts/plant_disease"
    assert (art / "disease_head.joblib").exists()
    ci = art / "features" / "class_index.json"
    c2i = json.loads(ci.read_text())
    assert len(c2i) == 38
    tm = json.loads((art / "test_metrics.json").read_text())
    assert tm["n"] == 8131


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
