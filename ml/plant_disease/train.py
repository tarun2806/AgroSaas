"""Plant disease training: head-only then partial fine-tune, early stopping."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow import keras

from ml.common.reproducibility import env_info, set_seed

from .config import (ARTIFACTS, BACKBONE, BATCH_SIZE, EPOCHS_FINETUNE,
                     EPOCHS_HEAD, EXPERIMENTS, IMAGE_SIZE, NUM_CLASSES, SEED)
from .dataset import class_index, load_split, make_dataset
from .models import build_model

log = logging.getLogger("disease.train")


def _steps(n: int) -> int:
    return int(np.ceil(n / BATCH_SIZE))


def train() -> dict:
    set_seed(SEED)
    tf.config.threading.set_intra_op_parallelism_threads(4)
    EXPERIMENTS.mkdir(parents=True, exist_ok=True)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)

    split = load_split()
    c2i = class_index(split)
    i2c = {v: k for k, v in c2i.items()}
    tr = split[split.partition == "train"]
    va = split[split.partition == "val"]
    te = split[split.partition == "test"]
    log.info("train=%d val=%d test=%d classes=%d", len(tr), len(va), len(te), len(c2i))

    # class weights from TRAIN only
    # Class imbalance: handled via stratified frozen split + macro metrics.
    # class_weight was evaluated and REMOVED — it stalled learning on CPU
    # (val_acc ~chance after 4 epochs); documented in report 24.

    ds_tr = make_dataset(tr, c2i, BATCH_SIZE, augment=True, seed=SEED)
    ds_va = make_dataset(va, c2i, BATCH_SIZE, augment=False, seed=SEED + 1)
    ds_te = make_dataset(te, c2i, BATCH_SIZE, augment=False, seed=SEED + 2)

    model, base = build_model(NUM_CLASSES, IMAGE_SIZE, BACKBONE, freeze_backbone=True)
    model.compile(optimizer=keras.optimizers.AdamW(learning_rate=1e-3,
                                                    weight_decay=1e-4),
                  loss=keras.losses.SparseCategoricalCrossentropy(),
                  metrics=[keras.metrics.SparseCategoricalAccuracy(name="acc")])

    ckpt = ARTIFACTS / "checkpoints_head"
    ckpt.mkdir(exist_ok=True)
    es = keras.callbacks.EarlyStopping(monitor="val_loss", patience=3,
                                       restore_best_weights=True, verbose=1)
    csvlog = keras.callbacks.CSVLogger(str(EXPERIMENTS / "head_only_log.csv"))

    t0 = time.time()
    h1 = model.fit(ds_tr, validation_data=ds_va, epochs=EPOCHS_HEAD,
                   callbacks=[es, csvlog], verbose=1)
    head_s = round(time.time() - t0, 1)

    # checkpoint head-only model before touching backbone
    model.save(ARTIFACTS / "head_only_checkpoint.keras")

    # Phase 2: fine-tune top backbone blocks
    base.trainable = True
    # freeze all but last ~30% of layers
    n_layers = len(base.layers)
    cut = int(n_layers * 0.7)
    for layer in base.layers[:cut]:
        layer.trainable = False
    n_trainable = sum(l.trainable for l in base.layers)
    log.info("fine-tune: %d/%d backbone layers trainable", n_trainable, n_layers)

    model.compile(optimizer=keras.optimizers.AdamW(learning_rate=1e-4,
                                                    weight_decay=1e-4),
                  loss=keras.losses.SparseCategoricalCrossentropy(),
                  metrics=[keras.metrics.SparseCategoricalAccuracy(name="acc")])
    es2 = keras.callbacks.EarlyStopping(monitor="val_loss", patience=3,
                                        restore_best_weights=True, verbose=1)
    csvlog2 = keras.callbacks.CSVLogger(str(EXPERIMENTS / "finetune_log.csv"))
    t0 = time.time()
    h2 = model.fit(ds_tr, validation_data=ds_va, epochs=EPOCHS_FINETUNE,
                   callbacks=[es2, csvlog2], verbose=1)
    ft_s = round(time.time() - t0, 1)

    # save best model (align class_index path with production features/ directory)
    model_path = ARTIFACTS / "plant_disease_mnv3small.keras"
    model.save(model_path)
    feat_dir = ARTIFACTS / "features"
    feat_dir.mkdir(parents=True, exist_ok=True)
    (feat_dir / "class_index.json").write_text(json.dumps(c2i, indent=2))

    hist = {"head_epochs": len(h1.history["loss"]),
            "head_best_val_acc": float(max(h1.history.get("val_acc", [0]))),
            "ft_epochs": len(h2.history["loss"]),
            "ft_best_val_acc": float(max(h2.history.get("val_acc", [0]))),
            "head_seconds": head_s, "finetune_seconds": ft_s}
    (EXPERIMENTS / "train_history.json").write_text(json.dumps(hist, indent=2))
    log.info("done: %s", hist)
    return hist


def main():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    train()


if __name__ == "__main__":
    main()
