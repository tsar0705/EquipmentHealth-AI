# EquipmentHealth AI – Intelligent Equipment Health Monitoring and Predictive Maintenance

**EquipmentHealth AI** is a local-first Windows desktop application (**C# 14 / .NET 10 LTS WPF, MVVM**) paired with a **Python FastAPI + scikit-learn + SQLite** backend. It ingests synthetic industrial sensor observations, validates schema and physical bounds, estimates failure risk using a calibrated machine learning pipeline, visualizes operating conditions, generates transparent rule-based maintenance advisories, and exports assessment reports to CSV and PDF.

> **Synthetic Dataset & Safety Disclaimer:** This project uses the synthetic **UCI AI4I 2020 Predictive Maintenance Dataset** (*Stephan Matzka, HTW Berlin, 2020*, **CC BY 4.0**). It does **not** represent real industrial telemetry, Rolls-Royce equipment, remaining useful life (RUL) estimation, future failure forecasting, or validated real-world maintenance/safety limits.

---

## Key Capabilities

- **Validated CSV Ingestion**: Rejects missing headers, `NaN`, `Infinity`, malformed numbers, unknown product quality variants (`L`/`M`/`H`), invalid optional labels, and intra-batch duplicate identifiers while preserving valid rows for partial imports.
- **Leak-Free Calibrated ML**: Strictly excludes `UDI`, `Product ID`, `Machine failure`, and `TWF/HDF/PWF/OSF/RNF` from inputs; compares `DummyClassifier`, `LogisticRegression`, `RandomForest`, and `HistGradientBoosting` on an isolated 80/20 split; serves `RandomForest (Calibrated: sigmoid)` (`threshold = 0.2993`).
- **Native Windows WPF Dashboard (MVVM)**: Navy/slate/white engineering UI with `OxyPlot.Wpf` charts, server-side pagination (`limit=50`), virtualized `DataGrid`, stale-response cancellation, and explicit `Loading`, `Empty`, `Error`, `Disconnected`, and `Degraded` states.
- **Transparent Rule-Based Advisories**: Deterministic rules inspired by AI4I 2020 (`HEAT_DISSIPATION_ADVISORY`, `POWER_ENVELOPE_ADVISORY`, `TOOL_WEAR_INSPECTION`, `OVERSTRAIN_ADVISORY`, `ELEVATED_MODEL_RISK`, `NOMINAL_SYNTHETIC_RANGE`), explicitly labeled **Advisory Only**.
- **CSV & PDF Reporting**: Exports filtered assessments with dataset attribution, model version, and disclaimers, logging exports in SQLite `report_history`.

---

## Technology Stack

- **Desktop Client**: C# 14, .NET 10 LTS (`net10.0-windows`), WPF, XAML, `CommunityToolkit.Mvvm 8.4.0`, `Microsoft.Extensions.DependencyInjection 10.0.0`, `Microsoft.Extensions.Http 10.0.0`, `OxyPlot.Wpf 2.2.0`
- **Backend & ML**: Python 3.14, FastAPI `0.136.1`, Pydantic `2.13.3`, pandas `2.3.3`, NumPy `2.4.1`, scikit-learn `1.9.1`, joblib `1.6.0`, ReportLab `5.1.0`, SQLite (WAL + FK)
- **Testing & CI**: `pytest 8.4.2`, `httpx 0.28.1`, `xUnit 2.9.3`, `Moq 4.20.72`, GitHub Actions (`.github/workflows/ci.yml`)

---

## Architecture Overview

```text
WPF Desktop Client (.NET 10, MVVM)  ── HTTP/JSON (127.0.0.1:8000) ──►  FastAPI Backend (Python 3.14)
  ├── Views (XAML, OxyPlot.Wpf)                                           ├── CSV Validator & Rules
  ├── ViewModels (CommunityToolkit.Mvvm)                                  ├── Calibrated RandomForest (.joblib)
  └── BackendApiClient (Typed HttpClient)                                 └── SQLite (5 tables, atomic tx)
```

- **SQLite Tables**: `import_batches`, `observations`, `predictions`, `recommendations`, `report_history` (with `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = WAL`).
- **REST Endpoints**: `GET /api/health`, `POST /api/ingest/csv`, `GET /api/observations`, `GET /api/observations/{id}`, `GET /api/dashboard/summary`, `POST /api/predict/single`, `POST /api/reports/export`, `GET /api/reports/history`.

---

## ML Model Evaluation (Held-Out Test Set, `n = 2,000`, `68` Failures)

| Model | Threshold | Precision | Recall | F1 | PR-AUC | ROC-AUC | Brier Score |
|---|---:|---:|---:|---:|---:|---:|---:|
| `DummyClassifier` | `0.0000` | `0.0340` | `1.0000` | `0.0658` | `0.0338` | `0.4966` | `0.06800` |
| `LogisticRegression` | `0.9218` | `0.5319` | `0.3676` | `0.4348` | `0.4297` | `0.9385` | `0.10416` |
| `RandomForest` (Raw) | `0.3850` | `0.9655` | `0.8235` | `0.8889` | `0.8735` | `0.9726` | `0.00921` |
| `HistGradientBoosting` | `0.7161` | `0.9828` | `0.8382` | `0.9048` | `0.8998` | `0.9770` | `0.00630` |
| **`RandomForest` (Calibrated: sigmoid)** *(Selected via CV)* | `0.2993` | `0.9333` | `0.8235` | `0.8750` | `0.8733` | `0.9768` | **`0.00776`** |

- **Contiguous-Block Sensitivity (first 80% train → last 20% test)**: PR-AUC `0.7772`, ROC-AUC `0.9656`, Recall `0.7179` (reflects sensitivity to synthetic random-walk temperature drift).

---

## Reproducible Setup & Execution (From Fresh Clone)

Raw data (`data/raw/ai4i2020.csv`), trained `.joblib` artifacts, and `.db` files are excluded from Git.

### Option A: Automated Setup Script
```powershell
.\scripts\setup_backend.ps1
.\scripts\start_backend.ps1
# In a second terminal:
.\scripts\start_desktop.ps1
```

### Option B: Manual Step-by-Step Commands
1. **Python environment & dependencies**:
   ```powershell
   python -m venv backend\.venv
   backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   backend\.venv\Scripts\python.exe -m pip check
   ```
2. **Acquire UCI dataset & train model**:
   ```powershell
   cd backend
   .venv\Scripts\python.exe -m app.ml.acquire_data
   .venv\Scripts\python.exe -m app.ml.train
   .venv\Scripts\python.exe -c "from pathlib import Path; from app.db.database import init_db; init_db(Path('equipment_health.db'))"
   ```
3. **Start local FastAPI backend (`127.0.0.1:8000`)**:
   ```powershell
   .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
4. **Restore, build & run WPF desktop client (`.NET 10 LTS`)**:
   ```powershell
   dotnet restore desktop\EquipmentHealthAI.sln
   dotnet build desktop\EquipmentHealthAI.sln --no-restore -c Release
   dotnet run --project desktop\src\EquipmentHealthAI.Wpf\EquipmentHealthAI.Wpf.csproj -c Release --no-build
   ```
5. **Run automated test suites**:
   ```powershell
   backend\.venv\Scripts\python.exe -m pytest backend\tests -v
   dotnet test desktop\EquipmentHealthAI.sln --no-build -c Release
   ```

---

## Automated Testing & CI Status

- **Python (`pytest`)**: `43 passed, 0 failed, 0 skipped` locally and in GitHub Actions (`ubuntu-latest`, Python `3.14`).
- **C# (`xUnit`)**: `15 passed, 0 failed, 0 skipped` in GitHub Actions (`windows-latest`, `.NET 10.0.x`), `0` build warnings/errors.
- **Interactive WPF Verification**: Pending an authorized interactive Windows environment without Smart App Control blocking unsigned local `.NET` assemblies (`0x800711C7`). No screenshots are included until captured from a live run.

---

## Additional Documentation

- [USER_GUIDE.md](USER_GUIDE.md) — End-user guide for all 5 desktop views
- [INTERVIEW_GUIDE.md](INTERVIEW_GUIDE.md) — Architecture, ML trade-offs, Python-to-C#/.NET concepts, and interview Q&A
- [CHANGELOG.md](CHANGELOG.md) — Phase-by-phase development history
- [PROJECT_PLAN.md](PROJECT_PLAN.md) · [ARCHITECTURE.md](ARCHITECTURE.md) · [REQUIREMENTS.md](REQUIREMENTS.md) · [TEST_STRATEGY.md](TEST_STRATEGY.md)
- Phase Reports: [Phase 1](PHASE_1_REPORT.md) · [Phase 2](PHASE_2_REPORT.md) · [Phase 3](PHASE_3_REPORT.md) · [Phase 4](PHASE_4_REPORT.md) · [Phase 5](PHASE_5_REPORT.md) · [Phase 6](PHASE_6_REPORT.md)
