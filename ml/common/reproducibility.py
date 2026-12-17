"""Reproducibility helpers: seeds, environment capture."""
from __future__ import annotations

import os
import platform
import random
import sys
from importlib.metadata import PackageNotFoundError, version

import numpy as np

SEED = 42


def set_seed(seed: int = SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    try:
        import torch  # noqa: F401
        torch.manual_seed(seed)
    except Exception:
        pass
    try:
        import tensorflow as tf
        tf.random.set_seed(seed)
    except Exception:
        pass


def env_info() -> dict:
    info = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "packages": {},
    }
    for pkg in ["scikit-learn", "pandas", "numpy", "tensorflow", "pillow", "matplotlib"]:
        try:
            info["packages"][pkg] = version(pkg)
        except PackageNotFoundError:
            pass
    return info
