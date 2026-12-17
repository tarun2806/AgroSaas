"""Shared configuration for dataset preparation scripts.

All paths are relative to the repository root so scripts can be run from
any working directory. Override with environment variables if needed.
"""
from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

DATASETS_DIR = Path(os.environ.get("AGRO_DATASETS_DIR", REPO_ROOT / "datasets"))
REPORTS_DIR = DATASETS_DIR / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
PROCESSED_DIR = DATASETS_DIR / "processed"
EXTRACTED_DIR = DATASETS_DIR / "extracted"
METADATA_DIR = DATASETS_DIR / "metadata"

RAW_CROP_YIELD_CSV = DATASETS_DIR / "raw" / "crop_yield" / "crop_yield.csv"
RAW_PLANTVILLAGE_DIR = DATASETS_DIR / "raw" / "plant_disease" / "plantvillage"

PROCESSED_CROP_YIELD_DIR = PROCESSED_DIR / "crop_yield"
PROCESSED_CROP_YIELD_CSV = PROCESSED_CROP_YIELD_DIR / "crop_yield_cleaned.csv"

PROCESSED_DISEASE_DIR = PROCESSED_DIR / "plant_disease"

SEED = 42

# PlantVillage variant used as canonical source for analysis.
# 'color' contains the original RGB photographs; 'grayscale' and 'segmented'
# are derived variants of the same images.
PLANTVILLAGE_VARIANT = "color"


def ensure_dirs() -> None:
    for d in (REPORTS_DIR, FIGURES_DIR, PROCESSED_CROP_YIELD_DIR,
              PROCESSED_DISEASE_DIR, METADATA_DIR, EXTRACTED_DIR):
        d.mkdir(parents=True, exist_ok=True)
