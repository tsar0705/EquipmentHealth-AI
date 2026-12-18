# Changelog

## [0.6.0-rc.1] – Phase 6: Final Testing, Documentation & Packaging (2026-12-18)
- Added reproducible setup and launch scripts (`scripts/setup_backend.ps1`, `scripts/start_backend.ps1`, `scripts/start_desktop.ps1`).
- Updated `backend/tests/test_health.py` to use `with TestClient(app) as client:` context manager.
- Added `USER_GUIDE.md`, `INTERVIEW_GUIDE.md`, `CHANGELOG.md`, `PHASE_6_REPORT.md`, and expanded `README.md`.
- Verified Release build (`0` warnings/errors), `pytest` (`43 passed`), and documented remaining host Smart App Control restriction on interactive WPF launch.

## [0.5.0] – Phase 5: Integration, CI Verification & Refinements (2026-12-18)
- Added monotonic `_requestSequence` stale-response guards in `DashboardViewModel`, `ObservationsViewModel`, and `ObservationDetailViewModel`.
- Clarified full-dataset vs. 500-observation chart titles in `DashboardViewModel`.
- Added `POST /api/predict/single` negative/disclaimer tests and `pypdf` PDF content verification.
- Pushed `master` (`ff28177`) to GitHub and verified CI Run `50359999942` (`15/15` xUnit passed on `windows-latest`, `43/43` pytest passed on `ubuntu-latest`).

## [0.4.0] – Phase 4: Native C# .NET 10 WPF Desktop Application (2026-12-18)
- Implemented full 8-endpoint `BackendApiClient`, 5 MVVM views (`Dashboard`, `Import`, `Explorer`, `Inspection`, `Reports`), `OxyPlot.Wpf` charts, navy/slate/white theme, and 15 `xUnit` + `Moq` tests.

## [0.3.0] – Phase 3: FastAPI Prediction Service & SQLite Persistence (2026-12-18)
- Implemented 5-table SQLite schema, atomic transactions, strict CSV validator, deterministic rule-based advisory engine, CSV/ReportLab PDF export, and 42 `pytest` tests.

## [0.2.0] – Phase 2: Dataset Exploration & ML Experimentation (2026-12-18)
- Acquired UCI AI4I 2020 dataset, built leak-free `FeatureEngineer` pipeline, compared 4 models, calibrated `RandomForest` (`sigmoid`, threshold `0.2993`), and generated evaluation charts.

## [0.1.0] – Phase 1: Environment Setup & Solution Skeleton (2026-12-18)
- Established planning documents, `global.json` (`.NET 10`), `backend/` FastAPI skeleton, `desktop/` WPF skeleton, and diagnosed Windows Smart App Control (`0x800711C7`).
