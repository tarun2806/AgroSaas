"""Preprocessing pipeline: train-only fitting, leakage-safe features."""
from __future__ import annotations

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .config import CATEGORICAL, NUMERIC_BASE, LAG_FEATURES


def feature_columns(with_lags: bool = True) -> list[str]:
    cols = CATEGORICAL + NUMERIC_BASE
    if with_lags:
        cols += LAG_FEATURES
    return cols


def make_preprocessor(with_lags: bool = True) -> ColumnTransformer:
    """One-hot categoricals; median-impute + scale numerics.

    Median imputation is fit on TRAIN ONLY via pipeline.fit(X_train, y_train).
    Missing lag values get a companion indicator via SimpleImputer(add_indicator=True).
    """
    num = NUMERIC_BASE + (LAG_FEATURES if with_lags else [])
    cat = CATEGORICAL
    num_pipe = Pipeline([
        ("impute", SimpleImputer(strategy="median", add_indicator=True)),
        ("scale", StandardScaler()),
    ])
    cat_pipe = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    return ColumnTransformer([
        ("num", num_pipe, num),
        ("cat", cat_pipe, cat),
    ], remainder="drop")


def feature_names(preprocessor: ColumnTransformer) -> list[str]:
    names = preprocessor.get_feature_names_out()
    return [str(n) for n in names]
