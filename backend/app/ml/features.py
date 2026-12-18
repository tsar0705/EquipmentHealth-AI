"""Leak-free feature allow-list, input validation, and domain feature engineering."""

from __future__ import annotations

import math
from typing import Final

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ALLOWED_FEATURES: Final[list[str]] = [
    "Type",
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
]

FORBIDDEN_COLUMNS: Final[list[str]] = [
    "UDI",
    "Product ID",
    "Machine failure",
    "TWF",
    "HDF",
    "PWF",
    "OSF",
    "RNF",
]

NUMERIC_BASE_FEATURES: Final[list[str]] = [
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
]

DERIVED_FEATURES: Final[list[str]] = [
    "temp_diff_k",
    "mechanical_power_w",
    "overstrain_index",
]

ALL_NUMERIC_MODEL_FEATURES: Final[list[str]] = NUMERIC_BASE_FEATURES + DERIVED_FEATURES
VALID_PRODUCT_TYPES: Final[tuple[str, ...]] = ("L", "M", "H")


class FeatureValidationError(ValueError):
    """Raised when input sensor data fails schema, finiteness, or domain checks."""


def validate_feature_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Validate and return a clean copy containing strictly ALLOWED_FEATURES."""
    if not isinstance(df, pd.DataFrame):
        raise FeatureValidationError("Input must be a pandas DataFrame.")
    if df.empty:
        raise FeatureValidationError("Input DataFrame is empty.")

    missing = [col for col in ALLOWED_FEATURES if col not in df.columns]
    if missing:
        raise FeatureValidationError(f"Missing required feature columns: {missing}")

    clean = df[ALLOWED_FEATURES].copy()

    # Validate product quality variant Type
    clean["Type"] = clean["Type"].astype(str).str.strip()
    invalid_types = sorted(set(clean["Type"]) - set(VALID_PRODUCT_TYPES))
    if invalid_types:
        raise FeatureValidationError(
            f"Unknown product quality variant(s) in 'Type': {invalid_types}. "
            f"Expected one of {list(VALID_PRODUCT_TYPES)}."
        )

    # Validate numeric sensor columns: reject non-numeric, NaN, and Infinity
    for col in NUMERIC_BASE_FEATURES:
        converted = pd.to_numeric(clean[col], errors="coerce")
        if converted.isna().any():
            raise FeatureValidationError(
                f"Column '{col}' contains missing or non-numeric values."
            )
        values = converted.to_numpy(dtype=float)
        if not np.isfinite(values).all():
            raise FeatureValidationError(
                f"Column '{col}' contains non-finite values (NaN or Infinity)."
            )
        clean[col] = values

    # Physical / domain sanity checks
    if (clean["Air temperature [K]"] <= 0).any():
        raise FeatureValidationError("Air temperature [K] must be > 0 K.")
    if (clean["Process temperature [K]"] <= 0).any():
        raise FeatureValidationError("Process temperature [K] must be > 0 K.")
    if (clean["Rotational speed [rpm]"] <= 0).any():
        raise FeatureValidationError("Rotational speed [rpm] must be > 0 rpm.")
    if (clean["Torque [Nm]"] < 0).any():
        raise FeatureValidationError("Torque [Nm] must be >= 0 Nm.")
    if (clean["Tool wear [min]"] < 0).any():
        raise FeatureValidationError("Tool wear [min] must be >= 0 min.")

    return clean


class FeatureEngineer(BaseEstimator, TransformerMixin):
    """Computes physics-inspired derived features identically for training and inference."""

    def fit(self, X: pd.DataFrame, y: object = None) -> "FeatureEngineer":
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = X[ALLOWED_FEATURES].copy()
        df["temp_diff_k"] = df["Process temperature [K]"] - df["Air temperature [K]"]
        df["mechanical_power_w"] = (
            df["Torque [Nm]"] * df["Rotational speed [rpm]"] * (2.0 * math.pi / 60.0)
        )
        df["overstrain_index"] = df["Tool wear [min]"] * df["Torque [Nm]"]
        return df


def build_preprocessor() -> Pipeline:
    """Create a serializable scikit-learn preprocessing pipeline."""
    column_transformer = ColumnTransformer(
        transformers=[
            (
                "product_type",
                OneHotEncoder(
                    categories=[list(VALID_PRODUCT_TYPES)],
                    handle_unknown="ignore",
                    sparse_output=False,
                ),
                ["Type"],
            ),
            ("numeric", StandardScaler(), ALL_NUMERIC_MODEL_FEATURES),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )
    return Pipeline(
        steps=[
            ("feature_engineer", FeatureEngineer()),
            ("column_transformer", column_transformer),
        ]
    )
