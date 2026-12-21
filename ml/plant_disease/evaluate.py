"""Plant disease evaluation: metrics, confusion matrix, per-class report, plots.

Default mode evaluates the PRODUCTION model:
  offline MobileNetV3Small backbone + GAP(576) + disease_head_mlp_v2.joblib (E8 MLP v2).
Use --legacy-keras explicitly to evaluate the abandoned end-to-end Keras
checkpoint (plant_disease_mnv3small.keras).

Existing artifacts/metrics files are NOT overwritten unless --write-outputs
is explicitly passed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import tensorflow as tf
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score, precision_score,
                             recall_score)

from .config import ARTIFACTS, BACKBONE_WEIGHTS, IMAGE_SIZE, NUM_CLASSES
from .dataset import load_split, make_dataset


def _load_production_class_index() -> dict[str, int]:
    ci_path = ARTIFACTS / "features" / "class_index.json"
    if not ci_path.exists():
        raise FileNotFoundError(f"production class_index missing: {ci_path}")
    return json.loads(ci_path.read_text())


def _extract_partition_features(df: pd.DataFrame, c2i: dict[str, int]) -> tuple[np.ndarray, np.ndarray]:
    backbone = tf.keras.applications.MobileNetV3Small(
        weights=str(BACKBONE_WEIGHTS), include_top=False,
        input_shape=(IMAGE_SIZE, IMAGE_SIZE, 3),
        classifier_activation=None)
    gap = tf.keras.layers.GlobalAveragePooling2D()
    paths = df["path"].tolist()
    labels = df["class"].map(c2i).astype(np.int64).tolist()
    ds = tf.data.Dataset.from_tensor_slices((paths, labels))

    def load(p, y):
        img = tf.io.read_file(p)
        img = tf.image.decode_jpeg(img, channels=3)
        img = tf.image.convert_image_dtype(img, tf.float32)
        img = tf.image.resize(img, [IMAGE_SIZE, IMAGE_SIZE])
        img = img * 2.0 - 1.0
        return img, y

    ds = ds.map(load, num_parallel_calls=tf.data.AUTOTUNE).batch(64).prefetch(tf.data.AUTOTUNE)
    feats, labs = [], []
    for imgs, ys in ds:
        feats.append(gap(backbone(imgs, training=False)).numpy())
        labs.append(ys.numpy())
    return np.concatenate(feats), np.concatenate(labs)


def evaluate_partition(partition: str, model_path: Path = None,
                       out_prefix: str = None, legacy_keras: bool = False,
                       write_outputs: bool = False) -> dict:
    out_prefix = out_prefix or partition
    c2i = _load_production_class_index()
    i2c = {v: k for k, v in c2i.items()}

    if legacy_keras:
        model_type = "legacy_keras_mnv3small"
        model_path = model_path or ARTIFACTS / "plant_disease_mnv3small.keras"
        model = tf.keras.models.load_model(model_path)
        split = load_split()
        df = split[split.partition == partition]
        ds = make_dataset(df, c2i, batch_size=64, augment=False, seed=99)
        proba = model.predict(ds, verbose=1)
        y_true = df["class"].map(c2i).values
        y_pred = proba.argmax(axis=1)
    else:
        model_type = "production_mnv3small_mlp_v2"
        head_path = model_path or ARTIFACTS / "disease_head_mlp_v2.joblib"
        if not head_path.exists():
            raise FileNotFoundError(f"production disease head missing: {head_path}")
        if not BACKBONE_WEIGHTS.exists():
            raise FileNotFoundError(f"offline backbone weights missing: {BACKBONE_WEIGHTS}")
        head = joblib.load(head_path)
        feat_x = ARTIFACTS / "features" / f"{partition}_X.npy"
        feat_y = ARTIFACTS / "features" / f"{partition}_y.npy"
        if feat_x.exists() and feat_y.exists():
            X = np.load(feat_x)
            y_true = np.load(feat_y)
            feature_source = str(feat_x)
        else:
            split = load_split()
            df = split[split.partition == partition]
            X, y_true = _extract_partition_features(df, c2i)
            feature_source = "extracted_live"
        y_pred = head.predict(X)

    labels = list(range(NUM_CLASSES))
    acc = accuracy_score(y_true, y_pred)
    macro_f1 = f1_score(y_true, y_pred, average="macro")
    w_f1 = f1_score(y_true, y_pred, average="weighted")
    prec = precision_score(y_true, y_pred, average="macro", zero_division=0)
    rec = recall_score(y_true, y_pred, average="macro", zero_division=0)
    report = classification_report(y_true, y_pred, target_names=[i2c[i] for i in labels],
                                   zero_division=0, output_dict=True)
    cm = confusion_matrix(y_true, y_pred, labels=labels)

    metrics = {
        "model_type": model_type,
        "partition": partition,
        "n": int(len(y_true)),
        "accuracy": float(acc),
        "macro_f1": float(macro_f1),
        "weighted_f1": float(w_f1),
        "macro_precision": float(prec),
        "macro_recall": float(rec),
    }
    if not legacy_keras:
        metrics["feature_source"] = feature_source
        metrics["backbone_weights"] = str(BACKBONE_WEIGHTS.name)

    if write_outputs:
        ARTIFACTS.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(report).T.to_csv(ARTIFACTS / f"{out_prefix}_classification_report.csv")
        pd.DataFrame(cm, index=[i2c[i] for i in labels],
                     columns=[i2c[i] for i in labels]).to_csv(
            ARTIFACTS / f"{out_prefix}_confusion_matrix.csv")
        (ARTIFACTS / f"{out_prefix}_metrics.json").write_text(json.dumps(metrics, indent=2))

        fig, axes = plt.subplots(1, 2, figsize=(18, 7))
        sns.heatmap(cm, annot=False, cmap="Blues", ax=axes[0],
                    xticklabels=[i2c[i] for i in labels],
                    yticklabels=[i2c[i] for i in labels])
        axes[0].set_title(f"{partition} confusion matrix ({model_type}, acc={acc:.3f})")
        axes[0].set_xlabel("predicted"); axes[0].set_ylabel("true")
        per_class_f1 = [report[i2c[i]]["f1-score"] for i in labels]
        axes[1].barh([i2c[i] for i in labels], per_class_f1, color="seagreen")
        axes[1].set_xlabel("F1"); axes[1].set_title(f"{partition} per-class F1")
        plt.tight_layout()
        fig.savefig(ARTIFACTS / f"{out_prefix}_diagnostics.png", dpi=110)
        plt.close(fig)

        rows = [{"class": i2c[i], "precision": report[i2c[i]]["precision"],
                 "recall": report[i2c[i]]["recall"], "f1": report[i2c[i]]["f1-score"],
                 "support": int(report[i2c[i]]["support"])} for i in labels]
        pd.DataFrame(rows).sort_values("f1").to_csv(
            ARTIFACTS / f"{out_prefix}_per_class.csv", index=False)

    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate plant disease model")
    parser.add_argument("partition", nargs="?", default="val",
                        choices=["train", "val", "test"])
    parser.add_argument("--legacy-keras", action="store_true",
                        help="Evaluate abandoned plant_disease_mnv3small.keras checkpoint")
    parser.add_argument("--write-outputs", action="store_true",
                        help="Write CSV/JSON/PNG outputs (off by default to protect baseline)")
    args = parser.parse_args()
    print(json.dumps(
        evaluate_partition(args.partition, legacy_keras=args.legacy_keras,
                           write_outputs=args.write_outputs),
        indent=2))
