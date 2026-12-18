# EquipmentHealth AI – Phased Implementation Tasks

## Phase 1: Requirements, Architecture & Environment Setup
**Goal:** Prepare a clean, reproducible local development environment and minimal connected solution skeleton.
- [x] **1.1** Update all five planning documents with `.NET 10 LTS`, improved ML evaluation strategy, corrected dataset terminology, and strengthened API/persistence design.
- [x] **1.2** Verify `.NET 10 LTS SDK` availability (`.NET SDK 10.0.405` and `Microsoft.WindowsDesktop.App 10.0.16` verified).
- [x] **1.3** Create `global.json` pinning `.NET 10 LTS` (`10.0.100`, `latestFeature`) and `.gitignore`.
- [x] **1.4** Verify Python 3.14.0 compatibility with all required packages (`python -m pip check` clean), create `backend\.venv`, verify all imports, and pin versions in `backend/pyproject.toml` and `backend/requirements.txt`.
- [x] **1.5** Create minimal FastAPI backend (`127.0.0.1:8000`) with `/api/health`, structured logging, and `pytest` smoke tests (`1 passed` in `backend\.venv`).
- [x] **1.6** Create `.NET 10` (`net10.0-windows`) WPF solution (`EquipmentHealthAI.sln`), MVVM + DI + typed `HttpClient` + structured logging + minimal window with `Connected`, `Disconnected`, `Loading`, and `Retry` states, plus `xUnit` smoke test project.
- [ ] **1.7** Run `dotnet restore`, `dotnet build`, `dotnet test`, and launch WPF app against live FastAPI (`dotnet restore` and `dotnet build` passed with 0 warnings/0 errors; `dotnet test` and WPF launch blocked by Windows Smart App Control `0x800711C7` / Event ID `3077` on unsigned local binaries).
- [x] **1.8** Initialize Git repository and record verified Phase 1 results in `PHASE_1_REPORT.md` and `README.md`.

---

## Phase 2: Dataset Exploration & ML Experimentation
- [x] **2.1** Download `ai4i2020.csv` from UCI (#601) into `data/raw/` (`acquire_data.py`), compute SHA-256 (`dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e`), and document CC BY 4.0 attribution.
- [x] **2.2** Run EDA script (`eda.py`) verifying row count (`10,000`), null counts (`0`), class distribution (`3.39%` failure), product quality variant (`L`/`M`/`H`) breakdown, and label inconsistencies (`18` `mode=1, failure=0`; `9` `mode=0, failure=1`).
- [x] **2.3** Create strictly isolated 80/20 stratified train-dev / held-out test split before any preprocessing or tuning.
- [x] **2.4** Implement leak-free feature engineering (`features.py`: `temp_diff_k`, `mechanical_power_w`, `overstrain_index`) and explicit column allow-list.
- [x] **2.5** Compare `DummyClassifier`, `LogisticRegression`, `RandomForest`, and `HistGradientBoosting` with 5-fold `StratifiedKFold` CV, probability calibration (`sigmoid`), and F1-optimal threshold selection on train-dev OOF predictions.
- [x] **2.6** Evaluate on held-out test set (Precision, Recall, F1, PR-AUC, ROC-AUC, Brier Score, Reliability Diagram, Confusion Matrix) + contiguous-block holdout sensitivity analysis; save `model_bundle.joblib`, `model_metadata.json`, and evaluation charts.
- [x] **2.7** Write `test_ml_pipeline.py` verifying zero leakage, feature math, validation, calibration/probability bounds, serialization consistency, and missing/incompatible artifact errors (`31 passed`).
- [x] **2.8** Create `.github/workflows/ci.yml` for independent Windows C# (`dotnet test`) and Python (`pytest`) CI verification (not pushed to remote; awaiting user review).

---

## Phase 3: FastAPI Prediction Service & SQLite Persistence
- [x] **3.1** Implement SQLite initialization (`WAL`, `foreign_keys=ON`, atomic transaction helper) in `backend/app/db/database.py`.
- [x] **3.2** Implement `repository.py` with parameterized SQL queries and consistent filter support (`batch_id`, `product_type`, `risk_tier`).
- [x] **3.3** Implement strict CSV validator (`csv_validator.py`) rejecting missing columns, `NaN`, `Infinity`, invalid `Type` labels, invalid `Machine failure` labels, duplicates, and malformed/out-of-bounds numbers while preserving valid rows for partial imports.
- [x] **3.4** Implement `AppContainer` startup loading trusted local `model_bundle.joblib` (`RandomForest (Calibrated: sigmoid)` v1.0.0, threshold `0.2993`) with `503 MODEL_NOT_LOADED` if missing.
- [x] **3.5** Implement transparent rule-based advisory engine (`rules.py`) inspired by AI4I 2020 (`is_advisory = True`).
- [x] **3.6** Implement CSV and ReportLab PDF export (`exporter.py`) + `report_history` persistence and all 8 REST API endpoints.
- [x] **3.7** Write `conftest.py`, `test_database.py`, `test_validation.py`, `test_recommendations.py`, and `test_api_contracts.py` (`42 passed` in CI-safe `pytest` suite) and verify 10-step live FastAPI E2E flow.

---

## Phase 4: C# WPF Desktop Application (MVVM)
- [x] **4.1** Expand C# DTO `record` types (`ApiDtos.cs`) and `BackendApiClient` for all 8 FastAPI endpoints with per-operation timeouts (`3s` health, `10s` query, `60s` ingest, `30s` report), structured `ErrorResponse` parsing, and configurable `BackendOptions`.
- [x] **4.2** Implement `MainViewModel`, `DashboardViewModel` (with `OxyPlot.Wpf` charts), `ImportViewModel`, `ObservationsViewModel` (server-side pagination + virtualization), `ObservationDetailViewModel`, and `ReportsViewModel` with stale-request cancellation.
- [x] **4.3** Build native WPF XAML views (`DashboardView`, `ImportView`, `ExplorerView`, `InspectionView`, `ReportsView`, `MainWindow`) with navy/slate/white theme and `Loading`/`Empty`/`Error`/`Disconnected`/`Ready` states.
- [x] **4.4** Expand C# `xUnit` + `Moq` test suite (`BackendApiClientTests`, `DashboardViewModelTests`, `FeatureViewModelTests`, `MainViewModelTests`) and verify `Debug` & `Release` builds (`0 Warning(s)`, `0 Error(s)`).
- [ ] **4.5** Execute `dotnet test` and interactive WPF UI verification in an authorized environment (Blocked on this host by Windows Smart App Control `0x800711C7`; `.github/workflows/ci.yml` configured for Windows CI `dotnet test`).

---

## Phase 5: End-to-End Integration, Runtime Verification & Refinement
- [x] **5.1** Audit `.gitignore`, secrets/personal paths, and `.github/workflows/ci.yml` for clean CI execution; prepare initial local Git commit.
- [x] **5.2** Refine ViewModels (`DashboardViewModel`, `ObservationsViewModel`, `ObservationDetailViewModel`) with monotonic `_requestSequence` stale-response guards and clarify full-dataset vs. 500-observation chart titles.
- [x] **5.3** Close Phase 3 verification gaps: verify standalone `POST /api/predict/single` (positive & negative `422` tests) and inspect extracted PDF text via `pypdf.PdfReader` (`43 passed` in `pytest`, `0` warnings/errors in Debug & Release builds).
- [ ] **5.4** Push to private GitHub repo `EquipmentHealth-AI` and verify GitHub Actions CI run (`windows-wpf-verification` + `python-backend-verification`) — *Awaiting user authorization to push*.
- [ ] **5.5** Execute interactive WPF runtime verification (15 workflows) and capture `docs/screenshots/` in an authorized Windows environment — *Blocked on this host by Windows Smart App Control (`0x800711C7`)*.

---

## Phase 6: Comprehensive Testing, Documentation & Packaging
- [ ] **6.1** Execute full `pytest` and `dotnet test` suites and manual end-to-end verification checklist.
- [ ] **6.2** Finalize `README.md` with model metrics, reliability diagram, attribution, and clean Git history.
