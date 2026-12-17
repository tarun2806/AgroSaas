"""Dataset loading for crop yield (frozen CSV + split manifest)."""
from __future__ import annotations

import pandas as pd

from .config import FROZEN_CSV, SPLIT_CSV, TARGET

REQUIRED_COLS = ["Crop", "State", "Season", "Crop_Year", "Yield",
                 "yield_lag1", "rainfall_lag1", "fertilizer_lag1", "pesticide_lag1",
                 "partition", "row_id"]


def load_frozen() -> pd.DataFrame:
    df = pd.read_csv(FROZEN_CSV)
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"frozen CSV missing columns: {missing}")
    return df


def get_xy(df: pd.DataFrame, feature_cols: list[str]):
    return df[feature_cols], df[TARGET].astype(float)
