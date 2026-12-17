"""Configuration for crop yield experiments."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASETS = REPO_ROOT / "datasets"

FROZEN_CSV = DATASETS / "processed" / "crop_yield" / "crop_yield_frozen.csv"
SPLIT_CSV = DATASETS / "metadata" / "splits" / "crop_yield_split.csv"
ARTIFACTS = REPO_ROOT / "ml" / "artifacts" / "crop_yield"
EXPERIMENTS = Path(__file__).resolve().parent / "experiments"
REPORTS = DATASETS / "reports"

TARGET = "Yield"
CATEGORICAL = ["Crop", "State", "Season"]
NUMERIC_BASE = ["Crop_Year"]
LAG_FEATURES = ["yield_lag1", "rainfall_lag1", "fertilizer_lag1", "pesticide_lag1"]
# Forbidden (leakage / post-planting): Production, Area, yield_calc,
# Annual_Rainfall, Fertilizer, Pesticide (same-season totals).
SEED = 42
