"""Feature-based disease classifier: frozen MobileNetV3Small backbone ->
GAP features -> sklearn classifier head.

Rationale (documented in report 24): end-to-end Keras fine-tuning on this
CPU-only host plateaued ~32% val acc and fine-tune attempts did not improve;
frozen-backbone features proved highly separable (logreg probe: 52% val on
400 train samples). This is still transfer learning — ImageNet-pretrained
backbone, trained 38-way head — and is the justified approach on CPU.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import tensorflow as tf

from ml.common.reproducibility import set_seed

from .config import (ARTIFACTS, BACKBONE_WEIGHTS, EXPERIMENTS, IMAGE_SIZE,
                     NUM_CLASSES, SEED)
from .dataset import class_index, load_split

log = logging.getLogger("disease.features")
FEAT_DIR = ARTIFACTS / "features"


def extract_features() -> None:
    """One pass over all partitions; saves features_<part>.npy + labels."""
    FEAT_DIR.mkdir(parents=True, exist_ok=True)
    split = load_split()
    c2i = class_index(split)

    base = tf.keras.applications.MobileNetV3Small(
        weights=str(BACKBONE_WEIGHTS), include_top=False,
        input_shape=(IMAGE_SIZE, IMAGE_SIZE, 3),
        classifier_activation=None)
    gap = tf.keras.layers.GlobalAveragePooling2D()

    def make(paths_labels, batch=64):
        paths, labels = paths_labels
        ds = tf.data.Dataset.from_tensor_slices((paths, labels))

        def load(p, y):
            img = tf.io.read_file(p)
            img = tf.image.decode_jpeg(img, channels=3)
            img = tf.image.convert_image_dtype(img, tf.float32)
            img = tf.image.resize(img, [IMAGE_SIZE, IMAGE_SIZE])
            img = img * 2.0 - 1.0
            return img, y

        ds = ds.map(load, num_parallel_calls=tf.data.AUTOTUNE)
        return ds.batch(batch).prefetch(tf.data.AUTOTUNE)

    for part in ["train", "val", "test"]:
        out_x, out_y = FEAT_DIR / f"{part}_X.npy", FEAT_DIR / f"{part}_y.npy"
        if out_x.exists():
            log.info("%s features cached, skipping", part)
            continue
        df = split[split.partition == part]
        paths = df["path"].tolist()
        labels = df["class"].map(c2i).astype(np.int64).tolist()
        ds = make((paths, labels))
        feats, labs = [], []
        t0 = time.time()
        for i, (imgs, ys) in enumerate(ds):
            f = gap(base(imgs, training=False)).numpy()
            feats.append(f)
            labs.append(ys.numpy())
            if (i + 1) % 50 == 0:
                log.info("%s batch %d (%.0f img/s)", part, i + 1,
                         (i + 1) * 64 / (time.time() - t0))
        X = np.concatenate(feats)
        y = np.concatenate(labs)
        np.save(out_x, X)
        np.save(out_y, y)
        log.info("%s: %d features in %.0fs", part, len(y), time.time() - t0)

    (FEAT_DIR / "class_index.json").write_text(json.dumps(c2i, indent=2))


def train_head() -> dict:
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import (accuracy_score, f1_score, precision_score,
                                 recall_score)
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline

    Xtr = np.load(FEAT_DIR / "train_X.npy")
    ytr = np.load(FEAT_DIR / "train_y.npy")
    Xva = np.load(FEAT_DIR / "val_X.npy")
    yva = np.load(FEAT_DIR / "val_y.npy")
    Xte = np.load(FEAT_DIR / "test_X.npy")
    yte = np.load(FEAT_DIR / "test_y.npy")
    log.info("shapes: train %s val %s test %s", Xtr.shape, Xva.shape, Xte.shape)

    # candidate heads — compare on VAL only
    cands = {
        "logreg_lbfgs": make_pipeline(StandardScaler(),
                                      LogisticRegression(max_iter=2000, C=4.0,
                                                         n_jobs=-1)),
    }
    results = {}
    for name, clf in cands.items():
        t0 = time.time()
        clf.fit(Xtr, ytr)
        pv = clf.predict(Xva)
        results[name] = {
            "val_acc": float(accuracy_score(yva, pv)),
            "val_macro_f1": float(f1_score(yva, pv, average="macro")),
            "val_macro_rec": float(recall_score(yva, pv, average="macro",
                                                zero_division=0)),
            "fit_s": round(time.time() - t0, 1)}
        log.info("%s: %s", name, results[name])
    (EXPERIMENTS / "feature_head_experiments.json").write_text(
        json.dumps(results, indent=2))

    best = max(results, key=lambda k: results[k]["val_macro_f1"])
    log.info("selected head: %s", best)

    # refit on train+val, single test eval
    Xfit = np.concatenate([Xtr, Xva])
    yfit = np.concatenate([ytr, yva])
    final = cands[best]
    final.fit(Xfit, yfit)
    pte = final.predict(Xte)
    test_metrics = {
        "accuracy": float(accuracy_score(yte, pte)),
        "macro_f1": float(f1_score(yte, pte, average="macro")),
        "weighted_f1": float(f1_score(yte, pte, average="weighted")),
        "macro_precision": float(precision_score(yte, pte, average="macro",
                                                 zero_division=0)),
        "macro_recall": float(recall_score(yte, pte, average="macro",
                                           zero_division=0)),
        "n": int(len(yte)), "head": best,
        "val_metrics": results[best],
    }
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    joblib.dump(final, ARTIFACTS / "disease_head.joblib")
    (ARTIFACTS / "test_metrics.json").write_text(json.dumps(test_metrics, indent=2))
    np.save(ARTIFACTS / "test_pred.npy", pte)
    np.save(ARTIFACTS / "test_true.npy", yte)
    log.info("TEST: %s", test_metrics)
    return test_metrics


def main():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    set_seed(SEED)
    extract_features()
    train_head()


if __name__ == "__main__":
    main()
