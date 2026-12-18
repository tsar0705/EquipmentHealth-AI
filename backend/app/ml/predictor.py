"""Trusted local model artifact loader and inference wrapper."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.ml.features import ALLOWED_FEATURES, validate_feature_dataframe


class ModelArtifactError(RuntimeError):
    """Raised when the local model bundle is missing, corrupt, or incompatible."""


@dataclass(frozen=True)
class PredictionResult:
    """Single-observation risk assessment output."""

    failure_probability: float
    predicted_failure: int
    risk_tier: str


def assign_risk_tier(probability: float) -> str:
    """Map calibrated probability to configurable demonstration risk tiers."""
    if probability < 0.0 or probability > 1.0 or not np.isfinite(probability):
        raise ValueError(f"Probability must be finite in [0, 1], got {probability}")
    if probability < 0.25:
        return "Low"
    if probability < 0.50:
        return "Moderate"
    if probability < 0.75:
        return "High"
    return "Critical"


class ModelPredictor:
    """Loads a trusted local joblib bundle and runs validated risk inference."""

    def __init__(self, bundle: dict[str, Any]) -> None:
        required_keys = {"model", "model_name", "model_version", "allowed_features", "selected_threshold"}
        if not isinstance(bundle, dict) or not required_keys.issubset(bundle.keys()):
            raise ModelArtifactError("Incompatible model bundle structure.")
        if list(bundle["allowed_features"]) != ALLOWED_FEATURES:
            raise ModelArtifactError("Model bundle feature schema does not match ALLOWED_FEATURES.")

        self.model = bundle["model"]
        self.model_name: str = str(bundle["model_name"])
        self.model_version: str = str(bundle["model_version"])
        self.selected_threshold: float = float(bundle["selected_threshold"])

    @classmethod
    def load(cls, model_path: Path) -> "ModelPredictor":
        """Load a trusted local model bundle from disk."""
        resolved = model_path.resolve()
        if not resolved.is_file():
            raise ModelArtifactError(f"Model artifact not found at {resolved}")
        try:
            bundle = joblib.load(resolved)
        except Exception as exc:
            raise ModelArtifactError(f"Failed to deserialize model artifact: {exc}") from exc
        return cls(bundle)

    def predict_dataframe(self, df: pd.DataFrame) -> list[PredictionResult]:
        """Validate inputs and return calibrated failure-risk assessments."""
        clean_df = validate_feature_dataframe(df)
        probs = self.model.predict_proba(clean_df)[:, 1]
        if not np.isfinite(probs).all() or (probs < 0.0).any() or (probs > 1.0).any():
            raise ModelArtifactError("Model produced invalid probabilities outside [0, 1].")

        results: list[PredictionResult] = []
        for prob in probs:
            p = float(prob)
            results.append(
                PredictionResult(
                    failure_probability=p,
                    predicted_failure=int(p >= self.selected_threshold),
                    risk_tier=assign_risk_tier(p),
                )
            )
        return results
