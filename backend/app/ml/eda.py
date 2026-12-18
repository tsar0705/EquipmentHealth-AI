"""Exploratory Data Analysis (EDA) for the UCI AI4I 2020 Predictive Maintenance Dataset."""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd

from app.ml.acquire_data import DEFAULT_RAW_DIR, TARGET_CSV_NAME, compute_sha256

FAILURE_MODES = ["TWF", "HDF", "PWF", "OSF", "RNF"]
SENSOR_COLUMNS = [
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
]


def run_eda(csv_path: Path, output_json_path: Path) -> dict:
    """Calculate exact dataset schema, distributions, overlaps, and data quality stats."""
    df = pd.read_csv(csv_path)
    sha256 = compute_sha256(csv_path)

    # Class distribution
    target_counts = df["Machine failure"].value_counts().to_dict()
    n_total = int(len(df))
    n_fail = int(target_counts.get(1, 0))
    n_normal = int(target_counts.get(0, 0))

    # Product quality variant distribution
    type_counts = {str(k): int(v) for k, v in df["Type"].value_counts().items()}
    type_failure_rates = {
        str(k): round(float(v), 4)
        for k, v in df.groupby("Type")["Machine failure"].mean().items()
    }

    # Failure mode counts, overlaps, and inconsistencies
    mode_counts = {col: int(df[col].sum()) for col in FAILURE_MODES}
    mode_sum_per_row = df[FAILURE_MODES].sum(axis=1)
    overlapping_failure_rows = int((mode_sum_per_row > 1).sum())
    any_mode_flag = mode_sum_per_row > 0
    mode_true_but_target_zero = int(((any_mode_flag) & (df["Machine failure"] == 0)).sum())
    target_one_but_no_mode = int(((~any_mode_flag) & (df["Machine failure"] == 1)).sum())

    # Sensor stats, correlations, and IQR outlier counts
    sensor_stats: dict[str, dict[str, float | int]] = {}
    for col in SENSOR_COLUMNS:
        series = df[col]
        q1 = float(series.quantile(0.25))
        q3 = float(series.quantile(0.75))
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        iqr_outliers = int(((series < lower) | (series > upper)).sum())
        sensor_stats[col] = {
            "mean": round(float(series.mean()), 4),
            "std": round(float(series.std()), 4),
            "min": round(float(series.min()), 4),
            "q25": round(q1, 4),
            "median": round(float(series.median()), 4),
            "q75": round(q3, 4),
            "max": round(float(series.max()), 4),
            "iqr_outliers": iqr_outliers,
        }

    corr_with_target = {
        col: round(float(df[col].corr(df["Machine failure"])), 4)
        for col in SENSOR_COLUMNS
    }

    summary = {
        "source": "UCI Machine Learning Repository #601 (ai4i2020.csv)",
        "license": "CC BY 4.0 (Stephan Matzka, HTW Berlin, 2020)",
        "sha256": sha256,
        "shape": {"rows": n_total, "columns": int(df.shape[1])},
        "columns": list(df.columns),
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "missing_values": {col: int(cnt) for col, cnt in df.isna().sum().items()},
        "duplicate_rows": int(df.duplicated().sum()),
        "duplicate_udi": int(df["UDI"].duplicated().sum()),
        "duplicate_product_id": int(df["Product ID"].duplicated().sum()),
        "class_distribution": {
            "normal_0": n_normal,
            "failure_1": n_fail,
            "failure_rate": round(n_fail / n_total, 6),
        },
        "product_quality_variants": {
            "counts": type_counts,
            "failure_rates": type_failure_rates,
        },
        "failure_modes": {
            "counts": mode_counts,
            "overlapping_rows_gt_1_mode": overlapping_failure_rows,
            "mode_flag_1_but_machine_failure_0": mode_true_but_target_zero,
            "machine_failure_1_but_no_mode_flag": target_one_but_no_mode,
        },
        "sensor_stats": sensor_stats,
        "sensor_corr_with_machine_failure": corr_with_target,
    }

    output_json_path.parent.mkdir(parents=True, exist_ok=True)
    output_json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    raw_csv = DEFAULT_RAW_DIR / TARGET_CSV_NAME
    artifacts_dir = Path(__file__).resolve().parents[2] / "artifacts"
    result = run_eda(raw_csv, artifacts_dir / "eda_summary.json")
    print(json.dumps(result, indent=2))
