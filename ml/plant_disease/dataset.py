"""Dataset loading: frozen split manifest -> tf.data pipelines."""
from __future__ import annotations

import pandas as pd
import tensorflow as tf

from .config import IMAGE_SIZE, SPLIT_CSV


def load_split() -> pd.DataFrame:
    df = pd.read_csv(SPLIT_CSV)
    required = {"path", "class", "partition"}
    if not required <= set(df.columns):
        raise ValueError(f"split manifest missing columns: {required - set(df.columns)}")
    return df


def class_index(df: pd.DataFrame) -> dict[str, int]:
    classes = sorted(df["class"].unique())
    return {c: i for i, c in enumerate(classes)}


def make_dataset(df: pd.DataFrame, c2i: dict[str, int],
                 batch_size: int, augment: bool, seed: int = 42,
                 num_classes: int = 38) -> tf.data.Dataset:
    """Batched tf.data.Dataset of (image, label). Paths only — lazy decode."""
    paths = df["path"].tolist()
    labels = df["class"].map(c2i).astype(int).tolist()
    ds = tf.data.Dataset.from_tensor_slices((paths, labels))
    ds = ds.shuffle(len(paths), seed=seed, reshuffle_each_iteration=augment)

    def load(path, label):
        img = tf.io.read_file(path)
        img = tf.image.decode_jpeg(img, channels=3)
        img = tf.image.convert_image_dtype(img, tf.float32)  # [0,1]
        img = tf.image.resize(img, [IMAGE_SIZE, IMAGE_SIZE])
        img = img * 2.0 - 1.0  # MobileNetV3 pretrained range [-1,1]
        return img, label

    ds = ds.map(load, num_parallel_calls=tf.data.AUTOTUNE)
    if augment:
        ds = ds.map(_augment, num_parallel_calls=tf.data.AUTOTUNE)
    ds = ds.batch(batch_size).prefetch(tf.data.AUTOTUNE)
    return ds


def _augment(img, label):
    """Conservative augmentation: horizontal flip + photometric jitter.
    Inputs are in [-1,1]; brightness delta scaled accordingly."""
    img = tf.image.random_flip_left_right(img)
    img = tf.image.random_brightness(img, max_delta=0.10)
    img = tf.image.random_contrast(img, lower=0.85, upper=1.15)
    img = tf.clip_by_value(img, -1.0, 1.0)
    return img, label


def resize_ds(ds: tf.data.Dataset, size: int = IMAGE_SIZE) -> tf.data.Dataset:
    def r(img, label):
        img = tf.image.resize(img, [size, size])
        return img, label
    return ds.map(r, num_parallel_calls=tf.data.AUTOTUNE)
