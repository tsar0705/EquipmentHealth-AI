# EquipmentHealth AI – Test Strategy

## 1. Testing Philosophy

Quality is verified across four layers: **ML & Data Integrity**, **Python Backend & SQLite**, **REST API Contracts**, and **C# WPF MVVM Client**. All automated tests run locally without external network calls.

---

## 2. Python Test Suite (`pytest`)

Executed via `python -m pytest`:

### A. Smoke Tests (Phase 1: `test_health.py`)
- Verify `GET /api/health` returns `200 OK`, `status`, `model_loaded`, and dataset attribution.

### B. ML Pipeline, Isolation & Calibration Tests (Phase 2: `test_ml_pipeline.py`)
- **Leakage Prevention**: Assert `UDI`, `Product ID`, `Machine failure`, `TWF`, `HDF`, `PWF`, `OSF`, and `RNF` are absent from model inputs.
- **Calibration & Probability Bounds**: Assert `0.0 <= failure_probability <= 1.0`, valid Brier score, and deterministic inference.
- **Feature Engineering**: Verify `temp_diff_k`, `mechanical_power_w`, and `overstrain_index` against hand-calculated values.

### C. Validation & Ingestion Tests (Phase 3: `test_validation.py`)
- **Positive**: Valid sample CSV passes schema and physical bounds checks.
- **Negative / Edge Cases**: Empty file, missing required column, `NaN` / `Infinity` / `-Infinity`, invalid `Type` (`"X"`), non-numeric sensor string, negative `Torque [Nm]`, `Rotational speed [rpm] <= 0`, negative `Tool wear [min]`.

### D. Rule-Based Recommendation Tests (Phase 3: `test_recommendations.py`)
- Verify AI4I-inspired rules trigger at expected synthetic thresholds, include `is_advisory == True`, and cite exact sensor evidence.

### E. SQLite Persistence & Atomicity Tests (Phase 3: `test_database.py`)
- Verify foreign key cascades, consistent filter queries (`batch_id`, `product_type`, `risk_tier`), `report_history` persistence, and **atomic transaction rollback** on mid-batch failure.

### F. REST API Contract Tests (Phase 3: `test_api_contracts.py`)
- Verify all endpoints, consistent filtering across summary/list/export, uniform error envelopes, and `503 MODEL_NOT_LOADED` when the model artifact is absent.

---

## 3. C# / .NET 10 Test Suite (`xUnit`)

Executed via `dotnet test`:

- **Phase 1 Smoke Tests (`MainViewModelTests.cs`)**: Verify `MainViewModel` transitions cleanly between `Loading`, `Connected`, and `Disconnected` states using a mocked `IBackendApiClient`.
- **Phase 4–6 Suites**:
  - `BackendApiClientTests.cs`: Mock `HttpMessageHandler` for `200 OK`, `422`/`503` error envelopes, `HttpRequestException` (offline), and `TaskCanceledException` (per-operation timeouts).
  - `DashboardViewModelTests.cs` & `ImportViewModelTests.cs`: Verify state transitions (`Loading`/`Empty`/`Error`/`Disconnected`/`Ready`), filter propagation, and CSV upload error handling.

---

## 4. Manual End-to-End Verification Checklist (Phase 6)

1. Start WPF app with FastAPI stopped → verify `Disconnected` state within 3s health-check timeout.
2. Start FastAPI (`127.0.0.1:8000`) → click `Retry` → verify `Connected` / `Empty` state.
3. Import `ai4i2020.csv` (10,000 rows) → verify atomic persistence, KPIs, and `OxyPlot.Wpf` charts.
4. Import corrupted CSV (`NaN`, `Infinity`, bad `Type`) → verify rejection without partial DB writes.
5. Filter by `product_type` and `risk_tier` → verify dashboard summary, table, and PDF export match.
6. Export CSV and PDF → verify attribution, model version, and advisory disclaimer in PDF + `report_history` entry.
