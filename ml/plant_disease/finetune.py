"""Stage-2 fine-tune: resume from head checkpoint, unfreeze last N backbone
layers at low LR. Conservative recipe after full-layer unfreeze at 1e-4
collapsed validation (documented in report 24)."""
from __future__ import annotations

import json
import logging
import time

import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow import keras

from ml.common.reproducibility import set_seed

from .config import (ARTIFACTS, BATCH_SIZE, EXPERIMENTS, IMAGE_SIZE,
                     NUM_CLASSES, SEED)
from .dataset import class_index, load_split, make_dataset

log = logging.getLogger("disease.finetune")

HEAD_CKPT = ARTIFACTS / "head_only_checkpoint.keras"
FINAL = ARTIFACTS / "plant_disease_mnv3small.keras"
N_UNFREEZE = 15
LR = 1e-5
EPOCHS = 4


def main():
    set_seed(SEED)
    EXPERIMENTS.mkdir(parents=True, exist_ok=True)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)

    split = load_split()
    c2i = class_index(split)
    tr = split[split.partition == "train"]
    va = split[split.partition == "val"]

    ds_tr = make_dataset(tr, c2i, BATCH_SIZE, augment=True, seed=SEED)
    ds_va = make_dataset(va, c2i, BATCH_SIZE, augment=False, seed=SEED + 1)

    model = keras.models.load_model(HEAD_CKPT)
    # locate backbone submodel (first layer that is a Model)
    base = next(l for l in model.layers if isinstance(l, keras.Model))
    n = len(base.layers)
    for layer in base.layers[:-N_UNFREEZE]:
        layer.trainable = False
    # keep BN affine frozen too? leave as-is; low LR protects stats
    log.info("unfroze last %d of %d backbone layers", N_UNFREEZE, n)

    model.compile(optimizer=keras.optimizers.AdamW(learning_rate=LR,
                                                    weight_decay=1e-5),
                  loss=keras.losses.SparseCategoricalCrossentropy(),
                  metrics=[keras.metrics.SparseCategoricalAccuracy(name="acc")])

    es = keras.callbacks.EarlyStopping(monitor="val_loss", patience=2,
                                       restore_best_weights=True, verbose=1)
    csvlog = keras.callbacks.CSVLogger(str(EXPERIMENTS / "finetune_v2_log.csv"))
    t0 = time.time()
    h = model.fit(ds_tr, validation_data=ds_va, epochs=EPOCHS,
                  callbacks=[es, csvlog], verbose=1)
    log.info("finetune done in %.0fs", time.time() - t0)

    # evaluate val acc of fine-tuned vs head checkpoint; keep better
    def val_acc(m):
        return float(max(m.history.get("val_acc", [0.0]) or [0.0]))

    ft_best = val_acc(h)
    head_model = keras.models.load_model(HEAD_CKPT)
    # head val acc from head log
    head_log = pd.read_csv(EXPERIMENTS / "head_only_log.csv")
    head_best = float(head_log["val_acc"].max())
    log.info("head_best_val_acc=%.4f  finetune_best_val_acc=%.4f",
             head_best, ft_best)

    chosen = model if ft_best >= head_best else head_model
    chosen.save(FINAL)
    (ARTIFACTS / "finetune_v2_history.json").write_text(json.dumps(
        {"head_best_val_acc": head_best, "finetune_best_val_acc": ft_best,
         "chosen": "finetuned" if ft_best >= head_best else "head_only",
         "n_unfrozen": N_UNFREEZE, "lr": LR, "epochs": EPOCHS}, indent=2))
    print(json.dumps({"head": head_best, "ft": ft_best,
                      "chosen": "ft" if ft_best >= head_best else "head"}))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    main()
