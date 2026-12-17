"""Plant disease inference: MobileNetV3Small backbone features + sklearn head."""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import tensorflow as tf

from .config import ARTIFACTS, BACKBONE_WEIGHTS, IMAGE_SIZE

_BACKBONE = None
_HEAD = None
_I2C = None


def _load():
    global _BACKBONE, _HEAD, _I2C
    if _BACKBONE is None:
        _BACKBONE = tf.keras.applications.MobileNetV3Small(
            weights=str(BACKBONE_WEIGHTS), include_top=False,
            input_shape=(IMAGE_SIZE, IMAGE_SIZE, 3),
            classifier_activation=None)
        _HEAD = joblib.load(ARTIFACTS / "disease_head.joblib")
        c2i = json.loads((ARTIFACTS / "features" / "class_index.json").read_text())
        _I2C = {v: k for k, v in c2i.items()}
    return _BACKBONE, _HEAD, _I2C


def predict_image(path: str, top_k: int = 5) -> list[dict]:
    base, head, i2c = _load()
    img = tf.io.read_file(path)
    img = tf.image.decode_jpeg(img, channels=3)
    img = tf.image.convert_image_dtype(img, tf.float32)
    img = tf.image.resize(img, [IMAGE_SIZE, IMAGE_SIZE])
    img = (img * 2.0 - 1.0)[tf.newaxis, ...]
    feat = tf.keras.layers.GlobalAveragePooling2D()(base(img, training=False))
    proba = head.predict_proba(feat.numpy())[0]
    order = np.argsort(proba)[::-1][:top_k]
    return [{"class": i2c[int(i)], "confidence": float(proba[i])} for i in order]


if __name__ == "__main__":
    import sys
    p = sys.argv[1] if len(sys.argv) > 1 else None
    if p:
        print(json.dumps(predict_image(p), indent=2))
