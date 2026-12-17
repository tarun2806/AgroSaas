"""Plant disease evaluation: metrics, confusion matrix, per-class report, plots."""
from __future__ import annotations

import json
from pathlib import Path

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

from .config import ARTIFACTS, IMAGE_SIZE, NUM_CLASSES
from .dataset import class_index, load_split, make_dataset


def evaluate_partition(partition: str, model_path: Path = None,
                       out_prefix: str = None) -> dict:
    model_path = model_path or ARTIFACTS / "plant_disease_mnv3small.keras"
    out_prefix = out_prefix or partition
    model = tf.keras.models.load_model(model_path)
    split = load_split()
    c2i = class_index(split)
    i2c = {v: k for k, v in c2i.items()}
    df = split[split.partition == partition]
    ds = make_dataset(df, c2i, batch_size=64, augment=False, seed=99)

    proba = model.predict(ds, verbose=1)
    y_true = df["class"].map(c2i).values
    y_pred = proba.argmax(axis=1)

    labels = list(range(NUM_CLASSES))
    acc = accuracy_score(y_true, y_pred)
    macro_f1 = f1_score(y_true, y_pred, average="macro")
    w_f1 = f1_score(y_true, y_pred, average="weighted")
    prec = precision_score(y_true, y_pred, average="macro", zero_division=0)
    rec = recall_score(y_true, y_pred, average="macro", zero_division=0)
    report = classification_report(y_true, y_pred, target_names=[i2c[i] for i in labels],
                                   zero_division=0, output_dict=True)
    cm = confusion_matrix(y_true, y_pred, labels=labels)

    metrics = {"partition": partition, "n": int(len(df)), "accuracy": float(acc),
               "macro_f1": float(macro_f1), "weighted_f1": float(w_f1),
               "macro_precision": float(prec), "macro_recall": float(rec)}

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(report).T.to_csv(ARTIFACTS / f"{out_prefix}_classification_report.csv")
    pd.DataFrame(cm, index=[i2c[i] for i in labels],
                 columns=[i2c[i] for i in labels]).to_csv(
        ARTIFACTS / f"{out_prefix}_confusion_matrix.csv")
    (ARTIFACTS / f"{out_prefix}_metrics.json").write_text(json.dumps(metrics, indent=2))

    # plots
    fig, axes = plt.subplots(1, 2, figsize=(18, 7))
    sns.heatmap(cm, annot=False, cmap="Blues", ax=axes[0],
                xticklabels=[i2c[i] for i in labels],
                yticklabels=[i2c[i] for i in labels])
    axes[0].set_title(f"{partition} confusion matrix (acc={acc:.3f})")
    axes[0].set_xlabel("predicted"); axes[0].set_ylabel("true")
    per_class_f1 = [report[i2c[i]]["f1-score"] for i in labels]
    axes[1].barh([i2c[i] for i in labels], per_class_f1, color="seagreen")
    axes[1].set_xlabel("F1"); axes[1].set_title(f"{partition} per-class F1")
    plt.tight_layout()
    fig.savefig(ARTIFACTS / f"{out_prefix}_diagnostics.png", dpi=110)
    plt.close(fig)

    # worst classes
    rows = [{"class": i2c[i], "precision": report[i2c[i]]["precision"],
             "recall": report[i2c[i]]["recall"], "f1": report[i2c[i]]["f1-score"],
             "support": int(report[i2c[i]]["support"])} for i in labels]
    pd.DataFrame(rows).sort_values("f1").to_csv(
        ARTIFACTS / f"{out_prefix}_per_class.csv", index=False)
    return metrics


if __name__ == "__main__":
    import sys
    part = sys.argv[1] if len(sys.argv) > 1 else "val"
    print(json.dumps(evaluate_partition(part), indent=2))
