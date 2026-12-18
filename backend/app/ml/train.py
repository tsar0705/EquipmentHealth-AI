"""Reproducible ML training, calibration, and held-out evaluation pipeline."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline

from app.ml.acquire_data import DEFAULT_RAW_DIR, TARGET_CSV_NAME, compute_sha256
from app.ml.evaluate import (
    compute_classification_metrics,
    save_pr_and_roc_curves,
    save_reliability_diagram,
    select_optimal_f1_threshold,
)
from app.ml.features import (
    ALLOWED_FEATURES,
    FORBIDDEN_COLUMNS,
    build_preprocessor,
    validate_feature_dataframe,
)

RANDOM_SEED = 42
MODEL_VERSION = "1.0.0"
DEFAULT_RISK_TIER_THRESHOLDS = {
    "Low": [0.0, 0.25],
    "Moderate": [0.25, 0.50],
    "High": [0.50, 0.75],
    "Critical": [0.75, 1.0],
}


def build_candidate_pipelines(seed: int = RANDOM_SEED) -> dict[str, Pipeline]:
    """Construct candidate leak-free pipelines for comparison."""
    return {
        "DummyClassifier": Pipeline(
            [
                ("preprocessor", build_preprocessor()),
                ("classifier", DummyClassifier(strategy="stratified", random_state=seed)),
            ]
        ),
        "LogisticRegression": Pipeline(
            [
                ("preprocessor", build_preprocessor()),
                (
                    "classifier",
                    LogisticRegression(
                        class_weight="balanced",
                        max_iter=1000,
                        random_state=seed,
                    ),
                ),
            ]
        ),
        "RandomForest": Pipeline(
            [
                ("preprocessor", build_preprocessor()),
                (
                    "classifier",
                    RandomForestClassifier(
                        n_estimators=200,
                        class_weight="balanced_subsample",
                        random_state=seed,
                        n_jobs=-1,
                    ),
                ),
            ]
        ),
        "HistGradientBoosting": Pipeline(
            [
                ("preprocessor", build_preprocessor()),
                (
                    "classifier",
                    HistGradientBoostingClassifier(
                        class_weight="balanced",
                        max_iter=200,
                        random_state=seed,
                    ),
                ),
            ]
        ),
    }


def train_and_evaluate(
    csv_path: Path | None = None,
    artifacts_dir: Path | None = None,
) -> dict:
    """Run leak-free training, CV selection, calibration, and isolated held-out evaluation."""
    csv_path = csv_path or (DEFAULT_RAW_DIR / TARGET_CSV_NAME)
    artifacts_dir = artifacts_dir or (Path(__file__).resolve().parents[2] / "artifacts")
    charts_dir = artifacts_dir / "charts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(csv_path)
    dataset_sha256 = compute_sha256(csv_path)

    # Strictly separate allowed features from target & forbidden columns
    X = validate_feature_dataframe(df)
    y = df["Machine failure"].astype(int).to_numpy()

    # Strictly isolated 80/20 stratified split; X_test/y_test untouched until final evaluation
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=RANDOM_SEED
    )

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_SEED)
    candidates = build_candidate_pipelines(RANDOM_SEED)

    cv_comparison: dict[str, dict] = {}
    oof_probs_by_model: dict[str, np.ndarray] = {}

    for name, pipeline in candidates.items():
        oof_probs = cross_val_predict(
            pipeline, X_train, y_train, cv=cv, method="predict_proba"
        )[:, 1]
        oof_probs_by_model[name] = oof_probs
        cv_threshold = select_optimal_f1_threshold(y_train, oof_probs)
        cv_comparison[name] = compute_classification_metrics(
            y_train, oof_probs, threshold=cv_threshold
        )

    # Select winning non-dummy model strictly by train-dev CV PR-AUC
    real_models = [m for m in cv_comparison if m != "DummyClassifier"]
    best_model_name = max(real_models, key=lambda m: cv_comparison[m]["pr_auc"])

    # Compare raw vs isotonic vs sigmoid calibration strictly on train-dev CV
    calibration_candidates = {}
    for cal_method in ("isotonic", "sigmoid"):
        cal_clf = CalibratedClassifierCV(
            estimator=build_candidate_pipelines(RANDOM_SEED)[best_model_name],
            method=cal_method,
            cv=cv,
        )
        cal_oof = cross_val_predict(
            cal_clf, X_train, y_train, cv=cv, method="predict_proba"
        )[:, 1]
        cal_thresh = select_optimal_f1_threshold(y_train, cal_oof)
        calibration_candidates[cal_method] = {
            "oof_probs": cal_oof,
            "threshold": cal_thresh,
            "metrics": compute_classification_metrics(y_train, cal_oof, threshold=cal_thresh),
        }

    best_cal_method = min(
        calibration_candidates,
        key=lambda m: calibration_candidates[m]["metrics"]["brier_score"],
    )
    selected_threshold = calibration_candidates[best_cal_method]["threshold"]

    # Fit final raw and calibrated models on full X_train
    raw_winner = build_candidate_pipelines(RANDOM_SEED)[best_model_name]
    raw_winner.fit(X_train, y_train)

    calibrated_winner = CalibratedClassifierCV(
        estimator=build_candidate_pipelines(RANDOM_SEED)[best_model_name],
        method=best_cal_method,
        cv=cv,
    )
    calibrated_winner.fit(X_train, y_train)

    # Fit all candidates on X_train solely for held-out comparison curves
    test_probs_comparison: dict[str, np.ndarray] = {}
    test_comparison: dict[str, dict] = {}
    for name in candidates:
        fitted = build_candidate_pipelines(RANDOM_SEED)[name]
        fitted.fit(X_train, y_train)
        probs = fitted.predict_proba(X_test)[:, 1]
        test_probs_comparison[name] = probs
        test_comparison[name] = compute_classification_metrics(
            y_test, probs, threshold=cv_comparison[name]["threshold"]
        )

    raw_test_probs = raw_winner.predict_proba(X_test)[:, 1]
    cal_test_probs = calibrated_winner.predict_proba(X_test)[:, 1]
    test_probs_comparison[f"{best_model_name} (Calibrated)"] = cal_test_probs

    raw_test_metrics = compute_classification_metrics(
        y_test, raw_test_probs, threshold=cv_comparison[best_model_name]["threshold"]
    )
    calibrated_test_metrics = compute_classification_metrics(
        y_test, cal_test_probs, threshold=selected_threshold
    )

    # Contiguous-block holdout sensitivity analysis (first 80% rows vs last 20% rows)
    split_idx = int(len(df) * 0.80)
    X_block_train, X_block_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_block_train, y_block_test = y[:split_idx], y[split_idx:]
    block_model = CalibratedClassifierCV(
        estimator=build_candidate_pipelines(RANDOM_SEED)[best_model_name],
        method=best_cal_method,
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_SEED),
    )
    block_model.fit(X_block_train, y_block_train)
    block_probs = block_model.predict_proba(X_block_test)[:, 1]
    contiguous_block_metrics = compute_classification_metrics(
        y_block_test, block_probs, threshold=selected_threshold
    )

    # Generate evaluation charts
    save_pr_and_roc_curves(y_test, test_probs_comparison, charts_dir)
    save_reliability_diagram(y_test, raw_test_probs, cal_test_probs, best_model_name, charts_dir)

    metadata = {
        "model_name": f"{best_model_name} (Calibrated: {best_cal_method})",
        "base_estimator": best_model_name,
        "model_version": MODEL_VERSION,
        "training_date_utc": datetime.now(timezone.utc).isoformat(),
        "random_seed": RANDOM_SEED,
        "dataset_source": "UCI AI4I 2020 Predictive Maintenance Dataset (Synthetic, CC BY 4.0)",
        "dataset_sha256": dataset_sha256,
        "dependency_versions": {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__,
        },
        "feature_schema": {
            "allowed_features": ALLOWED_FEATURES,
            "excluded_features": FORBIDDEN_COLUMNS,
            "derived_features": ["temp_diff_k", "mechanical_power_w", "overstrain_index"],
        },
        "evaluation_methodology": (
            "80/20 stratified train-dev / held-out test split; 5-fold StratifiedKFold CV on train-dev "
            "for model selection, calibration, and F1-optimal threshold selection; single evaluation on "
            "held-out test set plus contiguous-block (80/20 row order) sensitivity analysis."
        ),
        "calibration_method": best_cal_method,
        "selected_classification_threshold": round(float(selected_threshold), 4),
        "risk_tier_thresholds_demonstration": DEFAULT_RISK_TIER_THRESHOLDS,
        "cv_comparison_train_dev": cv_comparison,
        "held_out_test_comparison": test_comparison,
        "winner_raw_held_out_test": raw_test_metrics,
        "winner_calibrated_held_out_test": calibrated_test_metrics,
        "contiguous_block_sensitivity_test": contiguous_block_metrics,
        "known_limitations": [
            "Trained on synthetic UCI AI4I 2020 data; not validated on real industrial machinery.",
            "Outputs represent statistical failure risk for current sensor readings, not future failure forecasting or RUL.",
            "Risk-tier thresholds are configurable demonstration values, not industrial safety limits.",
            "Random failures (RNF) occur independently of sensor inputs (~0.1% rate), creating an irreducible error floor.",
        ],
    }

    bundle = {
        "model": calibrated_winner,
        "model_name": metadata["model_name"],
        "model_version": MODEL_VERSION,
        "allowed_features": ALLOWED_FEATURES,
        "selected_threshold": float(selected_threshold),
        "risk_tier_thresholds": DEFAULT_RISK_TIER_THRESHOLDS,
    }

    joblib.dump(bundle, artifacts_dir / "model_bundle.joblib")
    (artifacts_dir / "model_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    return metadata


if __name__ == "__main__":
    meta = train_and_evaluate()
    print(json.dumps(meta, indent=2))
