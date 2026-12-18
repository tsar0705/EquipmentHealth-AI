"""Shared pytest fixtures for isolated DB, CI-safe model artifacts, and FastAPI TestClient."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline

from app.config import Settings
from app.main import create_app
from app.ml.features import ALLOWED_FEATURES, build_preprocessor


@pytest.fixture(scope="session")
def ci_model_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create a deterministic, CI-safe synthetic model bundle and metadata in a temp directory."""
    artifacts_dir = tmp_path_factory.mktemp("ci_artifacts")
    rng = np.random.default_rng(42)
    n_rows = 80
    df = pd.DataFrame(
        {
            "Type": rng.choice(["L", "M", "H"], size=n_rows),
            "Air temperature [K]": rng.uniform(296.0, 304.0, size=n_rows),
            "Process temperature [K]": rng.uniform(306.0, 313.0, size=n_rows),
            "Rotational speed [rpm]": rng.uniform(1200.0, 2200.0, size=n_rows),
            "Torque [Nm]": rng.uniform(20.0, 65.0, size=n_rows),
            "Tool wear [min]": rng.uniform(0.0, 240.0, size=n_rows),
        }
    )
    y = ((df["Torque [Nm]"] * df["Tool wear [min]"] > 10500) | (df["Tool wear [min]"] > 215)).astype(int).to_numpy()
    # Ensure both classes have enough samples for 3-fold CV
    y[:15] = 1
    y[15:35] = 0

    base = Pipeline(
        [
            ("preprocessor", build_preprocessor()),
            ("classifier", RandomForestClassifier(n_estimators=20, class_weight="balanced", random_state=42)),
        ]
    )
    calibrated = CalibratedClassifierCV(estimator=base, method="sigmoid", cv=3)
    calibrated.fit(df, y)

    bundle = {
        "model": calibrated,
        "model_name": "RandomForest (Calibrated: sigmoid)",
        "model_version": "1.0.0",
        "allowed_features": ALLOWED_FEATURES,
        "selected_threshold": 0.2993,
    }
    joblib.dump(bundle, artifacts_dir / "model_bundle.joblib")
    (artifacts_dir / "model_metadata.json").write_text(
        json.dumps({"model_version": "1.0.0", "model_name": bundle["model_name"]}),
        encoding="utf-8",
    )
    return artifacts_dir


@pytest.fixture()
def api_client(tmp_path: Path, ci_model_dir: Path) -> TestClient:
    """FastAPI TestClient backed by an isolated temporary SQLite database and CI model."""
    test_settings = Settings(
        artifacts_dir=ci_model_dir,
        database_path=tmp_path / "test_equipment.db",
    )
    app = create_app(test_settings)
    with TestClient(app) as client:
        yield client


@pytest.fixture()
def missing_model_client(tmp_path: Path) -> TestClient:
    """FastAPI TestClient configured with a missing model artifact."""
    empty_artifacts = tmp_path / "no_artifacts"
    empty_artifacts.mkdir()
    test_settings = Settings(
        artifacts_dir=empty_artifacts,
        database_path=tmp_path / "test_missing_model.db",
    )
    app = create_app(test_settings)
    with TestClient(app) as client:
        yield client
