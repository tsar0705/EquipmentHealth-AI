# EquipmentHealth AI – Software Architecture

## 1. Architectural Style & Design Principles

EquipmentHealth AI uses a **local two-tier client–service architecture**:
1. **Presentation & Desktop Client Tier (C# / .NET 10 LTS WPF, `net10.0-windows`, MVVM)**: Native Windows desktop application handling user interaction, file selection, interactive charts, filtering, asynchronous HTTP communication with per-operation timeouts, and explicit UI state management (`Loading`, `Empty`, `Error`, `Disconnected`, `Ready`).
2. **Application, ML & Persistence Tier (Python / FastAPI + scikit-learn + SQLite)**: Bound strictly to `127.0.0.1` (localhost). Handles CSV schema/domain validation, ML inference from trusted local artifacts, rule-based advisory generation, atomic SQLite persistence, and CSV/PDF report generation.

### Scope Boundaries
- 100% local execution; no cloud services, LLMs, authentication systems, microservices, or real-time IoT infrastructure.

```
┌──────────────────────────────────────────────────────────────────────┐
│               Windows Desktop Client (WPF / .NET 10 LTS)             │
│  ┌──────────────┐   ┌──────────────────┐   ┌──────────────────────┐  │
│  │ XAML Views   │◄─►│ ViewModels       │◄─►│ Services             │  │
│  │ (Dashboard,  │   │ (CommunityToolkit│   │ - IBackendApiClient  │  │
│  │  Import,     │   │  .Mvvm, OxyPlot) │   │ - IDialogService     │  │
│  │  Reports)    │   │                  │   │ - ILogger<T>         │  │
│  └──────────────┘   └──────────────────┘   └──────────┬───────────┘  │
└─────────────────────────────────────────────────────────┼─────────────┘
                                                         │ HTTP / JSON (REST)
                                                         │ http://127.0.0.1:8000
┌────────────────────────────────────────────────────────▼─────────────┐
│               Local Backend Service (Python / FastAPI)               │
│  ┌──────────────────┐   ┌──────────────────┐   ┌──────────────────┐  │
│  │ API Routers      │   │ Core Services    │   │ ML & Reporting   │  │
│  │ (Pydantic DTOs,  │──►│ - IngestionSvc   │──►│ - Trusted joblib │  │
│  │  Error Handlers) │   │ - PredictionSvc  │   │ - RuleEngine     │  │
│  └──────────────────┘   │ - ReportSvc      │   │ - ReportLab PDF  │  │
│                         └────────┬─────────┘   └──────────────────┘  │
│                                  ▼                                   │
│                         ┌──────────────────┐                         │
│                         │ SQLite Database  │                         │
│                         │ (equipment.db)   │                         │
│                         └──────────────────┘                         │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 2. Repository Structure

```text
EquipmentHealth AI/
├── global.json                              # Pin .NET 10 LTS SDK
├── .gitignore
├── README.md
├── PROJECT_PLAN.md
├── ARCHITECTURE.md
├── REQUIREMENTS.md
├── IMPLEMENTATION_TASKS.md
├── TEST_STRATEGY.md
├── PHASE_1_REPORT.md
│
├── data/
│   ├── raw/                                 # ai4i2020.csv (gitignored)
│   └── sample/                              # Small synthetic sample CSVs for demos & tests
│
├── backend/                                 # Python FastAPI + ML + SQLite
│   ├── pyproject.toml                       # Pinned dependencies & pytest config
│   ├── requirements.txt                     # Exact pinned versions for reproducibility
│   ├── app/
│   │   ├── main.py                          # FastAPI entrypoint (127.0.0.1), exception handlers
│   │   ├── config.py                        # Settings (DB path, trusted artifact path, thresholds)
│   │   ├── logging_config.py                # Structured logging
│   │   ├── api/
│   │   │   ├── routes_health.py
│   │   │   ├── routes_ingestion.py
│   │   │   ├── routes_predictions.py
│   │   │   └── routes_reports.py
│   │   ├── schemas/                         # Pydantic request/response models
│   │   ├── db/
│   │   │   ├── database.py                  # SQLite WAL + FK + atomic transaction helper
│   │   │   └── repository.py                # Parameterized SQL queries
│   │   ├── ml/                              # Phase 2+
│   │   ├── recommendations/                 # Phase 3+
│   │   └── reporting/                       # Phase 3+
│   ├── artifacts/                           # Trusted locally trained model_bundle.joblib
│   └── tests/
│       └── test_health.py                   # Phase 1 smoke tests (+ Phase 2–3 suites)
│
└── desktop/                                 # C# .NET 10 LTS WPF Solution
    ├── EquipmentHealthAI.sln
    ├── src/
    │   └── EquipmentHealthAI.Wpf/
    │       ├── EquipmentHealthAI.Wpf.csproj # net10.0-windows
    │       ├── App.xaml / App.xaml.cs       # DI container, typed HttpClient, logging
    │       ├── Models/                      # C# DTO records matching FastAPI JSON
    │       ├── Services/
    │       │   ├── IBackendApiClient.cs
    │       │   ├── BackendApiClient.cs
    │       │   ├── ApiTimeouts.cs           # Separate timeouts: health, ingest, report
    │       │   └── ...
    │       ├── ViewModels/
    │       │   └── MainViewModel.cs         # Connected/Disconnected/Loading/Retry states
    │       ├── Converters/
    │       └── Views/
    │           └── MainWindow.xaml
    └── tests/
        └── EquipmentHealthAI.Wpf.Tests/
            ├── EquipmentHealthAI.Wpf.Tests.csproj
            └── MainViewModelTests.cs        # Phase 1 smoke tests (+ Phase 4–6 suites)
```

---

## 3. SQLite Database Schema

SQLite operates in WAL mode (`PRAGMA journal_mode=WAL;`) with foreign keys enabled (`PRAGMA foreign_keys=ON;`). All multi-table writes (such as CSV ingestion + batch predictions + recommendations) execute inside a **single atomic transaction** (`BEGIN` ... `COMMIT` / `ROLLBACK` on error).

```sql
CREATE TABLE IF NOT EXISTS import_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    imported_at_utc TEXT NOT NULL,
    total_rows INTEGER NOT NULL,
    accepted_rows INTEGER NOT NULL,
    rejected_rows INTEGER NOT NULL,
    source_note TEXT NOT NULL DEFAULT 'UCI AI4I 2020 Synthetic Dataset'
);

CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL,
    udi INTEGER,
    product_id TEXT NOT NULL,
    product_type TEXT NOT NULL CHECK (product_type IN ('L', 'M', 'H')),
    air_temp_k REAL NOT NULL,
    process_temp_k REAL NOT NULL,
    rotational_speed_rpm REAL NOT NULL,
    torque_nm REAL NOT NULL,
    tool_wear_min REAL NOT NULL,
    actual_failure INTEGER,
    created_at_utc TEXT NOT NULL,
    FOREIGN KEY (batch_id) REFERENCES import_batches(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    observation_id INTEGER NOT NULL,
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL,
    failure_probability REAL NOT NULL CHECK (failure_probability >= 0.0 AND failure_probability <= 1.0),
    predicted_failure INTEGER NOT NULL CHECK (predicted_failure IN (0, 1)),
    risk_tier TEXT NOT NULL CHECK (risk_tier IN ('Low', 'Moderate', 'High', 'Critical')),
    predicted_at_utc TEXT NOT NULL,
    FOREIGN KEY (observation_id) REFERENCES observations(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prediction_id INTEGER NOT NULL,
    rule_code TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('Info', 'Advisory', 'Warning', 'Critical')),
    title TEXT NOT NULL,
    evidence TEXT NOT NULL,
    advisory_action TEXT NOT NULL,
    is_advisory INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (prediction_id) REFERENCES predictions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS report_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_format TEXT NOT NULL CHECK (report_format IN ('CSV', 'PDF')),
    filename TEXT NOT NULL,
    observation_count INTEGER NOT NULL,
    model_version TEXT NOT NULL,
    generated_at_utc TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_observations_batch ON observations(batch_id);
CREATE INDEX IF NOT EXISTS idx_observations_type ON observations(product_type);
CREATE INDEX IF NOT EXISTS idx_predictions_obs ON predictions(observation_id);
CREATE INDEX IF NOT EXISTS idx_predictions_risk ON predictions(risk_tier);
```

---

## 4. REST API Contracts (`http://127.0.0.1:8000/api`)

### Structured Error Envelope & Missing-Model Behavior
- All errors return a uniform JSON envelope:
  ```json
  {
    "error_code": "VALIDATION_ERROR",
    "message": "CSV missing required column: Torque [Nm]",
    "details": { "missing_columns": ["Torque [Nm]"] }
  }
  ```
- **Missing-Model Behavior**:
  - `GET /api/health` returns `200 OK` with `"status": "degraded"` and `"model_loaded": false` so the desktop client can distinguish "backend reachable, model missing" from "backend offline".
  - Inference/ingestion endpoints return `503 Service Unavailable` with `"error_code": "MODEL_NOT_LOADED"` when no trusted local model artifact is loaded.
- **Trusted Artifact Loading**: FastAPI only loads `model_bundle.joblib` from the configured local `backend/artifacts/` directory (never arbitrary user-supplied pickle/joblib paths).
- **Per-Operation Client Timeouts (WPF)**:
  - Health check (`/api/health`): `3 seconds`
  - Standard queries (`/api/observations`, `/api/dashboard/summary`): `10 seconds`
  - CSV ingestion (`/api/ingest/csv`): `60 seconds`
  - Report export (`/api/reports/export`): `30 seconds`

### Consistent Filtering
`GET /api/observations`, `GET /api/dashboard/summary`, and `POST /api/reports/export` share the exact same filter parameters: `batch_id`, `product_type` (`L`/`M`/`H`), and `risk_tier` (`Low`/`Moderate`/`High`/`Critical`), ensuring KPIs, charts, tables, and exported reports always reflect the same filtered subset.

---

## 5. ML Evaluation & Advisory Design

### Leak-Free & Isolated Evaluation Pipeline
- **Allowed Input Features (`X`)**: `Type` (product quality variant), `Air temperature [K]`, `Process temperature [K]`, `Rotational speed [rpm]`, `Torque [Nm]`, `Tool wear [min]`.
- **Excluded Features**: `UDI`, `Product ID`, `Machine failure`, `TWF`, `HDF`, `PWF`, `OSF`, `RNF`.
- **Strict Test Isolation**: Split `ai4i2020.csv` into an **isolated held-out test set (20%)** and development set (80%) before any preprocessing, feature scaling, tuning, calibration, or threshold selection.
- **Model Comparison & Calibration**: Compare Logistic Regression (baseline), Random Forest, and Gradient Boosting using `StratifiedKFold` CV on the development set; apply probability calibration (`CalibratedClassifierCV`); select classification threshold on validation folds; evaluate **Precision, Recall, F1-score, PR-AUC, ROC-AUC, Brier Score, Reliability Diagram, and Confusion Matrix** on the held-out test set once.
- **Sensitivity Analysis**: Run a **contiguous-block holdout** sensitivity check alongside the stratified split to assess robustness against the synthetic random-walk temperature drift.
- **Configurable Demonstration Risk Tiers**: `Low < 0.25`, `Moderate 0.25–0.50`, `High 0.50–0.75`, `Critical >= 0.75` are documented as configurable demonstration thresholds, not validated industrial safety limits.

### Rule-Based Advisory Engine
Advisory rules are **inspired by the synthetic AI4I dataset** (e.g., $\Delta T < 8.6\text{ K}$ with speed $< 1380\text{ rpm}$; power outside $3500\text{–}9000\text{ W}$; tool wear $\ge 200\text{ min}$) and are explicitly labeled as non-binding engineering advisories, not validated real-world maintenance or safety thresholds.
