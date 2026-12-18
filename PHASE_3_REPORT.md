# Phase 3 Report – FastAPI Prediction Service & SQLite Persistence

## 1. Summary

Phase 3 implemented the complete local FastAPI backend (`127.0.0.1:8000`), five-table SQLite persistence layer, strict CSV ingestion/validation pipeline, integrated Phase 2 `RandomForest (Calibrated: sigmoid)` model (`threshold = 0.2993`), deterministic rule-based advisory engine, dashboard aggregation, and CSV/PDF report export. Phase 1 desktop runtime verification remains open due to Windows Smart App Control on this host.

---

## 2. Implemented Components

- **Model Integration (`backend/app/state.py`, `backend/app/ml/predictor.py`)**:
  - Loads trusted local `model_bundle.joblib` + `model_metadata.json` at startup without retraining.
  - Preserves `RandomForest (Calibrated: sigmoid)` v`1.0.0` and `selected_threshold = 0.2993`.
  - Returns `200 OK` (`status: "degraded"`, `model_loaded: false`) on `/api/health` and `503 MODEL_NOT_LOADED` on inference/ingestion when model artifacts are absent or invalid.
- **SQLite Persistence (`backend/app/db/database.py`, `backend/app/db/repository.py`)**:
  - 5 tables: `import_batches`, `observations`, `predictions`, `recommendations`, `report_history` with `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL`, and 4 indexes.
  - Atomic `atomic_transaction()` context manager for batch inserts; deterministic `ORDER BY o.id ASC` pagination; UTC timestamps for application operations only.
- **CSV Ingestion & Validation (`backend/app/ingestion/csv_validator.py`)**:
  - Enforces required headers, UTF-8, file size (`20 MB`), and row limits (`50,000`).
  - Rejects `NaN`, `Infinity`, `-Infinity`, malformed numbers, unknown `Type` (`L`/`M`/`H` only), invalid optional `Machine failure` labels, physical bound violations, and duplicate `UDI`/`Product ID` within an import while preserving valid rows for partial imports.
- **Rule-Based Advisory Engine (`backend/app/recommendations/rules.py`)**:
  - Deterministic rules inspired by synthetic AI4I 2020 thresholds: `HEAT_DISSIPATION_ADVISORY`, `POWER_ENVELOPE_ADVISORY`, `TOOL_WEAR_INSPECTION`, `OVERSTRAIN_ADVISORY`, `ELEVATED_MODEL_RISK`, and `NOMINAL_SYNTHETIC_RANGE`. Every item sets `is_advisory = True` and cites observed values.
- **REST API & Reporting (`backend/app/api/*`, `backend/app/schemas/api_models.py`, `backend/app/reporting/exporter.py`)**:
  - All 8 endpoints implemented with uniform `ErrorResponse` envelopes, consistent `batch_id`/`product_type`/`risk_tier` filtering, and CSV/ReportLab PDF export with attribution and disclaimers.
  - **Contract refinement note**: `POST /api/reports/export` uses `product_type` (matching `/api/observations` and `/api/dashboard/summary` terminology for product quality variants `L`/`M`/`H`).

---

## 3. Automated Test Results (`pytest`)

Executed via `backend\.venv\Scripts\python.exe -m pytest backend/tests -v` using CI-safe fixtures (`conftest.py` generates an isolated temporary model bundle and SQLite DB):
- **`42 passed in 2.70s`** (`0` failed, `0` skipped):
  - `test_health.py` (1)
  - `test_ml_pipeline.py` (30)
  - `test_validation.py` (4)
  - `test_database.py` (2 — atomic rollback + FK cascade)
  - `test_recommendations.py` (3)
  - `test_api_contracts.py` (2 — missing-model 503 + full ingest/filter/detail/export/history flow)

---

## 4. Live FastAPI End-to-End Verification & Performance

Verified against a live `uvicorn app.main:app --host 127.0.0.1 --port 8000` process using the full `10,000`-row `data/raw/ai4i2020.csv`:

| Step | Operation | Measured Time | Verified Outcome |
|---|---|---:|---|
| 1 | `GET /api/health` | `20.59 ms` | `status="ok"`, `model_loaded=true`, `RandomForest (Calibrated: sigmoid)` v`1.0.0` |
| 2–4 | `POST /api/ingest/csv` (10,000 rows) | `989.76 ms` | `batch_id=1`, `total_rows=10000`, `accepted_rows=10000`, `rejected_rows=0` |
| 5 | `GET /api/dashboard/summary` | `26.93 ms` | `total_observations=10000`, `predicted_failure_count=331`, `high_risk_count=329`, `avg_failure_probability=0.036894` (`Low=9666, Moderate=5, High=14, Critical=315`) |
| 6 | `GET /api/observations?product_type=L&risk_tier=Critical` | `19.53 ms` | `total_count=224` |
| 7 | `GET /api/observations/{id}` | `20.26 ms` | Returned full sensor readings, prediction, disclaimers, and `1` recommendation |
| 8a | `POST /api/reports/export` (CSV, `Critical`) | `34.02 ms` | `49,777` bytes (`text/csv`) |
| 8b | `POST /api/reports/export` (PDF, `Critical`) | `102.92 ms` | `27,759` bytes (`%PDF` header verified) |
| 9 | `GET /api/reports/history` | — | `total_count=2` (`CSV` and `PDF`) |
| 10 | Restart `uvicorn` & re-query | — | SQLite persisted `total_observations=10000`, `report_history_count=2` |

---

## 5. Limitations

- Phase 1 C# `dotnet test` and WPF runtime launch remain blocked on this host by Windows Smart App Control (`0x800711C7`); full desktop integration will be verified in Phase 4–5 / CI.
- Demonstration risk-tier thresholds and synthetic AI4I-inspired advisory rules are not validated real-world industrial safety limits.
