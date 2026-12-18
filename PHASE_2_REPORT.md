# Phase 2 Report – CI Workflow, Dataset Exploration & ML Experimentation

## 1. Continuous Integration (`.github/workflows/ci.yml`)

- Created `.github/workflows/ci.yml` with `push`, `pull_request`, and `workflow_dispatch` triggers and two independent jobs:
  1. **`windows-wpf-verification`** (`windows-latest`): installs `.NET 10.0.x` SDK, restores, builds (`Release`), executes `dotnet test`, and uploads `wpf-test-results.trx`.
  2. **`python-backend-verification`** (`ubuntu-latest`): sets up Python `3.14`, installs pinned `backend/requirements.txt`, runs `python -m pip check`, executes `pytest`, and uploads `pytest-results.xml`.
- **Important Notes**:
  - Code has **not** been pushed to any remote repository; CI execution has **not** yet run on GitHub Actions.
  - Manual interactive WPF UI verification still requires an authorized interactive Windows environment (Phase 1 runtime verification remains explicitly open due to Windows Smart App Control on this host).

---

## 2. Dataset Acquisition & EDA Findings (`ai4i2020.csv`)

- **Source & Attribution**: UCI Machine Learning Repository #601 (`https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset`), **CC BY 4.0**, *Stephan Matzka, HTW Berlin (2020)*.
- **Reproducibility Checksum (SHA-256)**: `dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e`
- **Dimensions & Data Quality**: `10,000` rows × `14` columns; `0` missing values; `0` duplicate rows, `UDI`s, or `Product ID`s.
- **Class Distribution (`Machine failure`)**: `9,661` normal (`96.61%`), `339` failure (`3.39%`).
- **Product Quality Variants (`Type`)**:
  - `L`: `6,000` rows (`3.92%` failure rate)
  - `M`: `2,997` rows (`2.77%` failure rate)
  - `H`: `1,003` rows (`2.09%` failure rate)
- **Failure Mode Counts & Inconsistencies**:
  - `TWF`: `46`, `HDF`: `115`, `PWF`: `95`, `OSF`: `98`, `RNF`: `19` (`24` rows have >1 concurrent mode).
  - `18` rows have a failure mode flag `= 1` while `Machine failure = 0`; `9` rows have `Machine failure = 1` with all 5 failure mode flags `= 0`.
- **Sensor Summary & IQR Outliers**:
  - `Air temperature [K]`: mean `300.00`, std `2.00`, range `[295.3, 304.5]`, `0` IQR outliers (`r = 0.0826`).
  - `Process temperature [K]`: mean `310.01`, std `1.48`, range `[305.7, 313.8]`, `0` IQR outliers (`r = 0.0359`).
  - `Rotational speed [rpm]`: mean `1538.78`, std `179.28`, range `[1168, 2886]`, `418` IQR outliers (`r = -0.0442`).
  - `Torque [Nm]`: mean `39.99`, std `9.97`, range `[3.8, 76.6]`, `69` IQR outliers (`r = 0.1913`).
  - `Tool wear [min]`: mean `107.95`, std `63.65`, range `[0, 253]`, `0` IQR outliers (`r = 0.1054`).

---

## 3. Leak-Free Feature Engineering (`backend/app/ml/features.py`)

- **Strict Allow-List**: `Type`, `Air temperature [K]`, `Process temperature [K]`, `Rotational speed [rpm]`, `Torque [Nm]`, `Tool wear [min]`.
- **Excluded**: `UDI`, `Product ID`, `Machine failure`, `TWF`, `HDF`, `PWF`, `OSF`, `RNF`.
- **Derived Features** (computed identically in `FeatureEngineer` for training and inference):
  - `temp_diff_k` = `Process temperature [K] - Air temperature [K]`
  - `mechanical_power_w` = `Torque [Nm] * Rotational speed [rpm] * (2 * pi / 60)`
  - `overstrain_index` = `Tool wear [min] * Torque [Nm]`

---

## 4. Model Comparison, Calibration & Sensitivity Analysis

All model selection, calibration (`sigmoid` vs `isotonic`), and F1-optimal threshold selection (`0.2993`) were performed strictly on the `8,000`-row train-dev split (`5`-fold `StratifiedKFold`, `random_state=42`). The `2,000`-row held-out test set (`68` failures) was evaluated once.

### Held-Out Test Set Comparison (`n = 2,000`, `68` positives)

| Model | Threshold | Precision | Recall | F1 | PR-AUC | ROC-AUC | Brier Score | Confusion Matrix (`TN/FP/FN/TP`) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `DummyClassifier` (Baseline) | `0.0000` | `0.0340` | `1.0000` | `0.0658` | `0.0338` | `0.4966` | `0.06800` | `0 / 1932 / 0 / 68` |
| `LogisticRegression` | `0.9218` | `0.5319` | `0.3676` | `0.4348` | `0.4297` | `0.9385` | `0.10416` | `1910 / 22 / 43 / 25` |
| `RandomForest` (Raw) | `0.3850` | `0.9655` | `0.8235` | `0.8889` | `0.8735` | `0.9726` | `0.00921` | `1930 / 2 / 12 / 56` |
| `HistGradientBoosting` | `0.7161` | `0.9828` | `0.8382` | `0.9048` | `0.8998` | `0.9770` | `0.00630` | `1931 / 1 / 11 / 57` |
| **`RandomForest` (Calibrated: sigmoid)** *(Selected via CV PR-AUC `0.8903`)* | `0.2993` | `0.9333` | `0.8235` | `0.8750` | `0.8733` | `0.9768` | **`0.00776`** | `1928 / 4 / 12 / 56` |

- **Calibration Impact**: Sigmoid calibration reduced held-out Brier score from `0.00921` to `0.00776` and increased ROC-AUC from `0.9726` to `0.9768`.
- **Contiguous-Block Sensitivity Analysis** (first 8,000 rows train → last 2,000 rows holdout): Precision `0.9333`, Recall `0.7179`, F1 `0.8116`, PR-AUC `0.7772`, ROC-AUC `0.9656`, Brier `0.00612` (`TN=1959, FP=2, FN=11, TP=28`). The drop in recall/PR-AUC reflects sensitivity to the synthetic random-walk temperature drift across row order.
- **False-Positive vs. Missed-Failure Trade-off**: Lowering the decision threshold increases recall (fewer missed failures `FN`) at the cost of more false-positive maintenance alerts (`FP`). At `0.2993`, the calibrated model catches `56/68` (`82.35%`) failures with only `4` false alarms out of `1,932` normal observations.

### Saved Artifacts & Evaluation Charts
- `backend/artifacts/model_bundle.joblib`
- `backend/artifacts/model_metadata.json`
- `backend/artifacts/eda_summary.json`
- `backend/artifacts/charts/pr_curves.png`
- `backend/artifacts/charts/roc_curves.png`
- `backend/artifacts/charts/reliability_diagram.png`

---

## 5. Automated Test Results (`pytest`)

Executed via `backend\.venv\Scripts\python.exe -m pytest backend/tests -v`:
- **`31 passed in 4.65s`** (`0` failed, `0` skipped):
  - `1` health endpoint smoke test (`test_health.py`)
  - `30` ML/validation/serialization/leakage/boundary tests (`test_ml_pipeline.py`)

---

## 6. Key Limitations

1. **Synthetic Data**: Trained on synthetic UCI AI4I 2020 data; not validated on real industrial machinery.
2. **Current-State Risk vs. Forecasting**: Probabilities reflect failure risk associated with current sensor readings—not future failure forecasting or remaining useful life (RUL).
3. **Configurable Demonstration Risk Tiers**: `Low < 0.25`, `Moderate 0.25–0.50`, `High 0.50–0.75`, `Critical >= 0.75` are demonstration thresholds, not validated industrial safety limits.
4. **Irreducible Random Failures**: `RNF` occurs independently of sensor values, creating an irreducible error floor.
