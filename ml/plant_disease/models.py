"""Model construction: MobileNetV3Small transfer learning."""
from __future__ import annotations

import tensorflow as tf
from tensorflow import keras


def build_model(num_classes: int = 38, input_size: int = 160,
                backbone_name: str = "MobileNetV3Small",
                freeze_backbone: bool = True, dropout: float = 0.3):
    """Pretrained backbone + new 38-way head. Returns (model, base_model)."""
    if backbone_name == "MobileNetV3Small":
        base = keras.applications.MobileNetV3Small(
            weights="imagenet", include_top=False,
            input_shape=(input_size, input_size, 3),
            classifier_activation=None)
    elif backbone_name == "MobileNetV3Large":
        base = keras.applications.MobileNetV3Large(
            weights="imagenet", include_top=False,
            input_shape=(input_size, input_size, 3),
            classifier_activation=None)
    else:
        raise ValueError(f"unsupported backbone {backbone_name}")

    if freeze_backbone:
        base.trainable = False

    inp = keras.Input(shape=(input_size, input_size, 3))
    x = base(inp)
    x = keras.layers.GlobalAveragePooling2D()(x)
    x = keras.layers.Dropout(dropout)(x)
    out = keras.layers.Dense(num_classes, activation="softmax",
                             kernel_regularizer=keras.regularizers.l2(1e-4))(x)
    model = keras.Model(inp, out)
    return model, base


def class_weights(counts: dict[int, int]) -> dict[int, float]:
    """Inverse-frequency weights, normalized to mean 1."""
    total = sum(counts.values())
    n = len(counts)
    w = {c: total / (n * cnt) for c, cnt in counts.items()}
    mean = sum(w.values()) / len(w)
    return {c: v / mean for c, v in w.items()}
