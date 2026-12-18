# EquipmentHealth AI – MVP Requirements & Acceptance Criteria

## 1. Functional Requirements (MVP)

### FR-1: Data Ingestion & Validation
- **FR-1.1**: Import CSV files matching the AI4I 2020 sensor schema (`Product ID`, `Type`, `Air temperature [K]`, `Process temperature [K]`, `Rotational speed [rpm]`, `Torque [Nm]`, `Tool wear [min]`, and optional `UDI` / `Machine failure`).
- **FR-1.2**: Reject files missing required columns with a structured `422` error listing missing column names.
- **FR-1.3**: Reject `NaN`, `Infinity`, `-Infinity`, invalid `Type` labels (anything other than `L`, `M`, `H`), malformed numeric strings, and physically invalid bounds (`Rotational speed [rpm] <= 0`, `Torque [Nm] < 0`, `Tool wear [min] < 0`, `Air temperature [K] <= 0`, `Process temperature [K] <= 0`).
- **FR-1.4**: Persist valid observations and predictions in an **atomic SQLite transaction** and report accepted vs. rejected row counts with row-level validation messages.

### FR-2: Machine Learning & Failure-Risk Assessment
- **FR-2.1**: Exclude `UDI`, `Product ID`, `Machine failure`, and `TWF/HDF/PWF/OSF/RNF` from model input features to prevent data leakage.
- **FR-2.2**: Maintain a strictly isolated held-out test set; perform preprocessing, tuning, probability calibration, and threshold selection exclusively on training/validation data.
- **FR-2.3**: Compare Logistic Regression (baseline), Random Forest, and Gradient Boosting; evaluate Precision, Recall, F1-score, PR-AUC, ROC-AUC, **Brier Score**, **Reliability Diagram**, and Confusion Matrix, plus a **contiguous-block holdout sensitivity analysis**.
- **FR-2.4**: Load only trusted locally trained artifacts from `backend/artifacts/`; return `503 MODEL_NOT_LOADED` if missing.
- **FR-2.5**: Return calibrated `failure_probability` ($0.0\text{–}1.0$) and configurable demonstration `risk_tier` (`Low`, `Moderate`, `High`, `Critical`), explicitly labeled as statistical risk—not future failure prediction or RUL estimation.

### FR-3: Windows Desktop Dashboard (WPF / .NET 10 LTS / MVVM)
- **FR-3.1**: Native Windows WPF (`net10.0-windows`) desktop application displaying KPI summary cards (Total Observations, High/Critical Risk Count, Average Failure Probability, Active Model Version).
- **FR-3.2**: Display all 5 core operational sensors (`Air temperature [K]`, `Process temperature [K]`, `Rotational speed [rpm]`, `Torque [Nm]`, `Tool wear [min]`) and `Type` (product quality variant `L`/`M`/`H`).
- **FR-3.3**: Provide interactive `OxyPlot.Wpf` charts using consistent filters across summaries, charts, observation lists, and reports—without misrepresenting row order as timestamped history.
- **FR-3.4**: Explicitly render **Loading**, **Empty**, **Error**, **Backend Disconnected**, and **Ready** states with a Retry action.

### FR-4: Maintenance Recommendations
- **FR-4.1**: Generate transparent, rule-based recommendations inspired by the synthetic AI4I dataset.
- **FR-4.2**: Categorize each recommendation by severity (`Info`, `Advisory`, `Warning`, `Critical`) and cite exact observed sensor evidence.
- **FR-4.3**: Clearly label all recommendations as **Advisory Only** (not validated real-world maintenance or safety thresholds).

### FR-5: Reporting & Local History
- **FR-5.1**: Export filtered or batch equipment assessments to **CSV** and **PDF**, honoring the same active filters as the dashboard.
- **FR-5.2**: Include model version, evaluation disclaimer, dataset attribution (UCI AI4I 2020, CC BY 4.0, synthetic data notice), and advisory disclaimer in PDF reports.
- **FR-5.3**: Record each export in SQLite (`report_history`) and display history in the WPF Reports view.

---

## 2. Non-Functional Requirements (NFR)

- **NFR-1 (Architecture & Clean Code)**: Strict MVVM separation in WPF; DI via `Microsoft.Extensions.DependencyInjection`.
- **NFR-2 (Responsiveness & Timeouts)**: Async HTTP calls with `CancellationToken` and separate timeouts for health checks (`3s`), queries (`10s`), CSV ingestion (`60s`), and report export (`30s`).
- **NFR-3 (Reproducibility & Security)**: Fixed seeds (`random_state=42`), pinned Python/NuGet dependencies, localhost-only FastAPI binding (`127.0.0.1`), trusted local artifact loading only.
- **NFR-4 (Local Operation)**: 100% offline/local operation without cloud services, LLMs, auth servers, or microservices.

---

## 3. Measurable MVP Acceptance Criteria

| ID | Criterion | Verification Method |
|---|---|---|
| **AC-1** | Importing `ai4i2020.csv` (10,000 rows) completes validation, atomic SQLite persistence, and batch inference locally and returns `accepted_rows = 10000`, `rejected_rows = 0`. | Integration test + timed run. |
| **AC-2** | Uploading a malformed CSV (missing column, `NaN`, `Infinity`, invalid `Type`, or negative torque) returns structured validation errors without crashing or partially committing to SQLite. | `pytest` negative API & transaction rollback tests. |
| **AC-3** | ML pipeline tests assert `TWF`, `HDF`, `PWF`, `OSF`, `RNF`, `UDI`, and `Product ID` are absent from model inputs and held-out test data is isolated from tuning/calibration. | `pytest` ML leakage & isolation tests. |
| **AC-4** | Aspirational targets on held-out test split: `PR-AUC >= 0.70` and `ROC-AUC >= 0.90` (actual measured PR-AUC, ROC-AUC, Brier score, and contiguous-block sensitivity results reported honestly). | Phase 2 evaluation script output. |
| **AC-5** | Stopping FastAPI causes the WPF app to transition cleanly to **Backend Disconnected** within the 3s health-check timeout without unhandled exceptions. | Manual test + C# `BackendApiClientTests`. |
| **AC-6** | Exporting a PDF report produces a valid non-empty `.pdf` with dataset attribution, model version, and advisory disclaimer, and adds 1 row to `report_history`. | `pytest` report export test + manual inspection. |
| **AC-7** | All `pytest` and `dotnet test` (xUnit) suites pass with zero failures and zero skipped assertions. | Local test runner output. |
