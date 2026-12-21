"""ML model service: lazy singletons for Phase-3 artifacts.

Models are loaded once on first use and reused. No mock/fallback predictions —
callers must handle ModelUnavailable explicitly.
"""
from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path

logger = logging.getLogger("AgroSaaS-MLService")

# Repo root: backend/app/services/ml_service.py -> parents[3]
REPO_ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS_DIR = Path(os.environ.get(
    "ML_ARTIFACTS_DIR", REPO_ROOT / "ml" / "artifacts"))

YIELD_BUNDLE = ARTIFACTS_DIR / "crop_yield" / \
    "yield_with_lags_imputed_extra_trees.joblib"
YIELD_META = ARTIFACTS_DIR / "crop_yield" / "model_metadata.json"
DISEASE_HEAD = ARTIFACTS_DIR / "plant_disease" / "disease_head_mlp_v2.joblib"
DISEASE_CLASS_INDEX = ARTIFACTS_DIR / "plant_disease" / "features" / "class_index.json"
DISEASE_TEST_METRICS = ARTIFACTS_DIR / "plant_disease" / "test_metrics.json"

IMAGE_SIZE = 160  # must match ml/plant_disease/config.py

# Locally packaged MobileNetV3Small ImageNet backbone weights — avoids any
# runtime download from the keras CDN (required for offline/reproducible deploys).
BACKBONE_WEIGHTS = (ARTIFACTS_DIR / "plant_disease" / "backbone" /
                    "mobilenet_v3_small_imagenet.h5")

_lock = threading.Lock()
_yield_bundle = None
_disease = None


class ModelUnavailable(RuntimeError):
    pass


def _load_yield():
    global _yield_bundle
    if _yield_bundle is None:
        with _lock:
            if _yield_bundle is None:
                if not YIELD_BUNDLE.exists():
                    raise ModelUnavailable(f"yield artifact missing: {YIELD_BUNDLE}")
                import joblib
                _yield_bundle = joblib.load(YIELD_BUNDLE)
                logger.info("Yield model loaded: %s", YIELD_BUNDLE.name)
    return _yield_bundle


def get_yield_predictor():
    """Returns dict with predict(features_df)->y, supported categories, meta."""
    bundle = _load_yield()
    pipe = bundle["pipeline"]
    prep = pipe.named_steps["prep"]
    cats = prep.named_transformers_["cat"].categories_
    feature_names = ["Crop", "State", "Season"]
    supported = {
        "crops": sorted(str(c) for c in cats[0]),
        "states": sorted(str(c) for c in cats[1]),
        "seasons": sorted(str(c) for c in cats[2]),
    }
    meta = json.loads(YIELD_META.read_text()) if YIELD_META.exists() else {}

    def predict(record: dict) -> float:
        import pandas as pd
        df = pd.DataFrame([record])
        return float(pipe.predict(df[bundle["features"]])[0])

    return {"predict": predict, "supported": supported, "meta": meta,
            "features": bundle["features"]}


def _load_disease():
    global _disease
    if _disease is None:
        with _lock:
            if _disease is None:
                for p in (DISEASE_HEAD, DISEASE_CLASS_INDEX):
                    if not p.exists():
                        raise ModelUnavailable(f"disease artifact missing: {p}")
                import joblib
                if not BACKBONE_WEIGHTS.exists():
                    raise ModelUnavailable(
                        f"backbone weights missing: {BACKBONE_WEIGHTS}")
                import tensorflow as tf
                backbone = tf.keras.applications.MobileNetV3Small(
                    weights=str(BACKBONE_WEIGHTS), include_top=False,
                    input_shape=(IMAGE_SIZE, IMAGE_SIZE, 3),
                    classifier_activation=None)
                head = joblib.load(DISEASE_HEAD)
                c2i = json.loads(DISEASE_CLASS_INDEX.read_text())
                _disease = {"backbone": backbone, "head": head,
                            "class_index": c2i,
                            "index_to_class": {v: k for k, v in c2i.items()}}
                logger.info("Disease model loaded (MobileNetV3Small + logreg head)")
    return _disease


def predict_disease_image(image_bytes: bytes) -> dict:
    """Full Phase-3 pipeline: bytes -> RGB JPEG -> resize160 -> [-1,1] ->
    backbone GAP(576) -> LogisticRegression head -> class + probabilities."""
    import io
    import numpy as np
    import tensorflow as tf
    from PIL import Image, ImageOps

    # validate + apply EXIF orientation + normalize to RGB JPEG
    # (Phase-3 pipeline used decode_jpeg); done before model load so corrupt uploads fail fast
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img.verify()
        img = Image.open(io.BytesIO(image_bytes))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Exception as e:
        raise ValueError(f"invalid or corrupted image: {e}")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)

    svc = _load_disease()

    t = tf.image.decode_jpeg(tf.constant(buf.getvalue()), channels=3)
    t = tf.image.convert_image_dtype(t, tf.float32)
    t = tf.image.resize(t, [IMAGE_SIZE, IMAGE_SIZE])
    t = (t * 2.0 - 1.0)[tf.newaxis, ...]

    feat = tf.keras.layers.GlobalAveragePooling2D()(
        svc["backbone"](t, training=False))
    proba = svc["head"].predict_proba(feat.numpy())[0]
    order = np.argsort(proba)[::-1]
    i2c = svc["index_to_class"]
    top = [{"class": i2c[int(i)], "confidence": float(proba[i])}
           for i in order[:5]]
    return {"predicted_class": top[0]["class"], "top_k": top,
            "probabilities": {i2c[int(i)]: float(proba[i]) for i in order}}
