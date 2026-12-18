"""Evaluation metrics and diagnostic plot generation for EquipmentHealth AI."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


def compute_classification_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.5,
) -> dict:
    """Compute imbalance-aware classification, calibration, and confusion matrix metrics."""
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))
    return {
        "threshold": round(float(threshold), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 5),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
    }


def select_optimal_f1_threshold(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    """Select decision threshold maximizing F1 on validation/OOF probabilities."""
    precisions, recalls, thresholds = precision_recall_curve(y_true, y_prob)
    if len(thresholds) == 0:
        return 0.5
    f1_scores = (2 * precisions[:-1] * recalls[:-1]) / np.maximum(
        precisions[:-1] + recalls[:-1], 1e-12
    )
    best_idx = int(np.argmax(f1_scores))
    return float(thresholds[best_idx])


def save_pr_and_roc_curves(
    y_true: np.ndarray,
    model_probs: dict[str, np.ndarray],
    charts_dir: Path,
) -> None:
    """Save Precision-Recall and ROC curves comparing candidate models."""
    charts_dir.mkdir(parents=True, exist_ok=True)

    # Precision-Recall Curve
    plt.figure(figsize=(7, 5))
    for name, probs in model_probs.items():
        precision, recall, _ = precision_recall_curve(y_true, probs)
        ap = average_precision_score(y_true, probs)
        plt.plot(recall, precision, label=f"{name} (PR-AUC={ap:.3f})")
    baseline = float(np.mean(y_true))
    plt.axhline(baseline, linestyle="--", color="gray", label=f"Prevalence ({baseline:.3f})")
    plt.xlabel("Recall")
    plt.ylabel("Precision")
    plt.title("Precision-Recall Curves (Held-Out Test Set)")
    plt.legend(loc="best")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(charts_dir / "pr_curves.png", dpi=150)
    plt.close()

    # ROC Curve
    plt.figure(figsize=(7, 5))
    for name, probs in model_probs.items():
        fpr, tpr, _ = roc_curve(y_true, probs)
        auc = roc_auc_score(y_true, probs)
        plt.plot(fpr, tpr, label=f"{name} (ROC-AUC={auc:.3f})")
    plt.plot([0, 1], [0, 1], linestyle="--", color="gray", label="Random (0.500)")
    plt.xlabel("False Positive Rate")
    plt.ylabel("True Positive Rate")
    plt.title("ROC Curves (Held-Out Test Set)")
    plt.legend(loc="lower right")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(charts_dir / "roc_curves.png", dpi=150)
    plt.close()


def save_reliability_diagram(
    y_true: np.ndarray,
    raw_probs: np.ndarray,
    calibrated_probs: np.ndarray,
    model_label: str,
    charts_dir: Path,
) -> None:
    """Save reliability diagram comparing raw vs. calibrated predicted probabilities."""
    charts_dir.mkdir(parents=True, exist_ok=True)
    plt.figure(figsize=(6.5, 5.5))
    plt.plot([0, 1], [0, 1], "k--", label="Perfectly calibrated")

    for label, probs in [("Raw", raw_probs), ("Calibrated", calibrated_probs)]:
        frac_pos, mean_pred = calibration_curve(y_true, probs, n_bins=10, strategy="quantile")
        brier = brier_score_loss(y_true, probs)
        plt.plot(mean_pred, frac_pos, marker="o", label=f"{model_label} {label} (Brier={brier:.4f})")

    plt.xlabel("Mean Predicted Probability")
    plt.ylabel("Observed Failure Fraction")
    plt.title("Reliability Diagram (Held-Out Test Set)")
    plt.legend(loc="upper left")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(charts_dir / "reliability_diagram.png", dpi=150)
    plt.close()
