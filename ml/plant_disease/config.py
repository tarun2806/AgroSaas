"""Configuration for plant disease experiments."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASETS = REPO_ROOT / "datasets"

SPLIT_CSV = DATASETS / "metadata" / "splits" / "plant_disease_split.csv"
ARTIFACTS = REPO_ROOT / "ml" / "artifacts" / "plant_disease"
EXPERIMENTS = Path(__file__).resolve().parent / "experiments"
REPORTS = DATASETS / "reports"

SEED = 42
IMAGE_SIZE = 160          # CPU-only x86 Mac; 224 is ~2x slower — documented deviation
BATCH_SIZE = 32
EPOCHS_HEAD = 10
EPOCHS_FINETUNE = 8
BACKBONE = "MobileNetV3Small"
NUM_CLASSES = 38
# Packaged ImageNet weights — identical to keras.applications "imagenet"
# but loaded offline (no CDN download at train/inference time).
BACKBONE_WEIGHTS = ARTIFACTS / "backbone" / "mobilenet_v3_small_imagenet.h5"
