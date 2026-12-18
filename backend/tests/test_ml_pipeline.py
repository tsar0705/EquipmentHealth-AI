"""Comprehensive tests for leak-free feature engineering, validation, and ML inference."""

from __future__ import annotations

import math
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from app.ml.features import (
    ALLOWED_FEATURES,
    FORBIDDEN_COLUMNS,
    FeatureEngineer,
    FeatureValidationError,
    validate_feature_dataframe,
)
from app.ml.predictor import ModelArtifactError, ModelPredictor, assign_risk_tier


def _sample_df(extra_cols: bool = False) -> pd.DataFrame:
    data = {
        "Type": ["L", "M", "H"],
        "Air temperature [K]": [298.1, 300.0, 302.5],
        "Process temperature [K]": [308.6, 310.5, 311.0],
        "Rotational speed [rpm]": [1551, 1400, 1300],
        "Torque [Nm]": [42.8, 50.0, 60.0],
        "Tool wear [min]": [0, 120, 220],
    }
    if extra_cols:
        data["UDI"] = [1, 2, 3]
        data["Product ID"] = ["L47181", "M12345", "H99999"]
        data["Machine failure"] = [0, 0, 1]
        data["TWF"] = [0, 0, 1]
        data["HDF"] = [0, 0, 0]
        data["PWF"] = [0, 0, 0]
        data["OSF"] = [0, 0, 0]
        data["RNF"] = [0, 0, 0]
    return pd.DataFrame(data)


def test_allow_list_strips_forbidden_leakage_columns() -> None:
    df_with_leakage = _sample_df(extra_cols=True)
    clean = validate_feature_dataframe(df_with_leakage)
    assert list(clean.columns) == ALLOWED_FEATURES
    for forbidden in FORBIDDEN_COLUMNS:
        assert forbidden not in clean.columns


def test_feature_engineering_calculations() -> None:
    df = _sample_df()
    engineered = FeatureEngineer().transform(df)
    assert np.isclose(engineered.loc[0, "temp_diff_k"], 308.6 - 298.1)
    expected_power = 42.8 * 1551 * (2.0 * math.pi / 60.0)
    assert np.isclose(engineered.loc[0, "mechanical_power_w"], expected_power)
    assert np.isclose(engineered.loc[1, "overstrain_index"], 120 * 50.0)


@pytest.mark.parametrize("missing_col", ALLOWED_FEATURES)
def test_validation_rejects_missing_required_column(missing_col: str) -> None:
    df = _sample_df().drop(columns=[missing_col])
    with pytest.raises(FeatureValidationError, match="Missing required"):
        validate_feature_dataframe(df)


def test_validation_rejects_empty_dataframe() -> None:
    df = _sample_df().iloc[0:0]
    with pytest.raises(FeatureValidationError, match="empty"):
        validate_feature_dataframe(df)


@pytest.mark.parametrize("bad_val", [np.nan, np.inf, -np.inf, "not-a-number"])
def test_validation_rejects_non_finite_and_malformed_inputs(bad_val: object) -> None:
    df = _sample_df().astype({"Torque [Nm]": object})
    df.loc[0, "Torque [Nm]"] = bad_val
    with pytest.raises(FeatureValidationError):
        validate_feature_dataframe(df)


def test_validation_rejects_unknown_product_quality_variant() -> None:
    df = _sample_df()
    df.loc[0, "Type"] = "X"
    with pytest.raises(FeatureValidationError, match="Unknown product quality variant"):
        validate_feature_dataframe(df)


@pytest.mark.parametrize(
    "col,bad_value",
    [
        ("Rotational speed [rpm]", 0),
        ("Rotational speed [rpm]", -100),
        ("Torque [Nm]", -0.1),
        ("Tool wear [min]", -1),
        ("Air temperature [K]", 0),
        ("Process temperature [K]", -5),
    ],
)
def test_validation_rejects_invalid_physical_bounds(col: str, bad_value: float) -> None:
    df = _sample_df()
    df.loc[0, col] = bad_value
    with pytest.raises(FeatureValidationError):
        validate_feature_dataframe(df)


@pytest.mark.parametrize(
    "prob,expected_tier",
    [
        (0.0, "Low"),
        (0.2499, "Low"),
        (0.25, "Moderate"),
        (0.4999, "Moderate"),
        (0.50, "High"),
        (0.7499, "High"),
        (0.75, "Critical"),
        (1.0, "Critical"),
    ],
)
def test_risk_tier_boundary_conditions(prob: float, expected_tier: str) -> None:
    assert assign_risk_tier(prob) == expected_tier


def test_saved_model_artifact_loads_reproducibly_and_matches_reserialized(
    tmp_path: Path,
    ci_model_dir: Path,
) -> None:
    local_artifact = Path(__file__).resolve().parents[1] / "artifacts" / "model_bundle.joblib"
    artifact_path = local_artifact if local_artifact.is_file() else (ci_model_dir / "model_bundle.joblib")
    predictor = ModelPredictor.load(artifact_path)

    df = _sample_df(extra_cols=True)
    preds_a = predictor.predict_dataframe(df)
    preds_b = predictor.predict_dataframe(df)
    assert preds_a == preds_b

    for pred in preds_a:
        assert 0.0 <= pred.failure_probability <= 1.0
        assert pred.predicted_failure in (0, 1)
        assert pred.risk_tier in ("Low", "Moderate", "High", "Critical")

    # Re-serialize and verify identical predictions after reload
    copy_path = tmp_path / "copy_bundle.joblib"
    raw_bundle = joblib.load(artifact_path)
    joblib.dump(raw_bundle, copy_path)
    reloaded = ModelPredictor.load(copy_path)
    assert reloaded.predict_dataframe(df) == preds_a


def test_missing_or_incompatible_model_artifact_raises_clear_error(tmp_path: Path) -> None:
    with pytest.raises(ModelArtifactError, match="not found"):
        ModelPredictor.load(tmp_path / "does_not_exist.joblib")

    bad_bundle_path = tmp_path / "bad_bundle.joblib"
    joblib.dump({"wrong_key": 123}, bad_bundle_path)
    with pytest.raises(ModelArtifactError, match="Incompatible"):
        ModelPredictor.load(bad_bundle_path)
