"""Crop yield inference example / helper."""
from __future__ import annotations

import joblib
from pathlib import Path

from .config import ARTIFACTS


def load_model():
    meta_path = ARTIFACTS / "model_metadata.json"
    import json
    meta = json.loads(meta_path.read_text())
    bundle_path = Path(meta["artifact"])
    if not bundle_path.exists():
        # metadata may store an absolute path from the training machine;
        # the bundle always lives in this module's artifacts directory
        bundle_path = ARTIFACTS / bundle_path.name
    bundle = joblib.load(bundle_path)
    return bundle["pipeline"], bundle["features"]


def predict_records(records: list[dict]) -> list[float]:
    """records: dicts with Crop, State, Season, Crop_Year and lag features."""
    import pandas as pd
    pipe, feats = load_model()
    df = pd.DataFrame(records)
    return [float(v) for v in pipe.predict(df[feats])]


if __name__ == "__main__":
    # reproducible inference example: Rice, Karnataka-like state, Kharif, year+1 lags
    ex = [{"Crop": "Rice", "State": "Karnataka", "Season": "Kharif",
           "Crop_Year": 2021, "yield_lag1": 2.1, "rainfall_lag1": 900.0,
           "fertilizer_lag1": 120.0, "pesticide_lag1": 3.0}]
    print("example prediction (dataset units; metric tons/ha for grain crops):", predict_records(ex))
