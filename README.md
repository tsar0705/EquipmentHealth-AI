# EquipmentHealth AI – Intelligent Equipment Health Monitoring and Predictive Maintenance

A local-first Windows desktop application (**C# / .NET 10 LTS WPF, MVVM**) paired with a **Python FastAPI + scikit-learn + SQLite** backend for industrial sensor validation, calibrated failure-risk estimation, transparent rule-based maintenance advisories, and CSV/PDF reporting.

> **Disclaimer:** This project uses the synthetic **UCI AI4I 2020 Predictive Maintenance Dataset** (Stephan Matzka, HTW Berlin, CC BY 4.0). It does not represent real industrial equipment, Rolls-Royce assets, remaining useful life (RUL), or validated real-world safety thresholds.

---

## Technology Stack

- **Desktop Client:** C# 14, .NET 10 LTS (`net10.0-windows`), WPF, XAML, `CommunityToolkit.Mvvm 8.4.0`, `Microsoft.Extensions.DependencyInjection 10.0.0`, `Microsoft.Extensions.Http 10.0.0`, `OxyPlot.Wpf 2.2.0`
- **Backend & ML:** Python 3.14, FastAPI `0.136.1`, Pydantic `2.13.3`, pandas `2.3.3`, NumPy `2.4.1`, scikit-learn `1.9.1`, ReportLab `5.1.0`, SQLite
- **Testing:** `pytest 8.4.2` (Python), `xUnit 2.9.3` + `Moq 4.20.72` (.NET 10)

---

## Local Setup & Execution Commands

### 1. Python Backend (`127.0.0.1:8000`)

Verify dependencies:
```powershell
python -m pip check
```

Run Python smoke tests:
```powershell
python -m pytest backend/tests -v
```

Start the local FastAPI server (bound to `127.0.0.1` only):
```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Verify health endpoint and interactive OpenAPI docs:
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health"
# OpenAPI / Swagger UI (local only): http://127.0.0.1:8000/docs
```

### REST API Endpoints (`http://127.0.0.1:8000/api`)
- `GET /api/health` — Backend availability and model readiness (`ok` vs `degraded`)
- `POST /api/ingest/csv` — Validate AI4I CSV, run vectorized batch inference, and persist atomically
- `GET /api/observations` — Paginated observations with `batch_id`, `product_type`, and `risk_tier` filters
- `GET /api/observations/{id}` — Observation detail, prediction, and rule-based advisories
- `GET /api/dashboard/summary` — Filtered KPIs, risk/variant distributions, and sensor stats
- `POST /api/predict/single` — Ad-hoc single-observation risk estimation
- `POST /api/reports/export` — Export filtered assessments to `CSV` or `PDF`
- `GET /api/reports/history` — Local report export history

### 2. C# WPF Desktop Client (`.NET 10 LTS`)

Restore, build, and run tests:
```powershell
dotnet restore desktop\EquipmentHealthAI.sln
dotnet build desktop\EquipmentHealthAI.sln --no-restore
dotnet test desktop\EquipmentHealthAI.sln --no-build
```

Run the WPF desktop application (optional `EQUIPMENTHEALTH_API_URL` overrides `http://127.0.0.1:8000/`):
```powershell
dotnet run --project desktop\src\EquipmentHealthAI.Wpf\EquipmentHealthAI.Wpf.csproj
```

---

## Planning & Architecture Documents

- [PROJECT_PLAN.md](PROJECT_PLAN.md)
- [ARCHITECTURE.md](ARCHITECTURE.md)
- [REQUIREMENTS.md](REQUIREMENTS.md)
- [IMPLEMENTATION_TASKS.md](IMPLEMENTATION_TASKS.md)
- [TEST_STRATEGY.md](TEST_STRATEGY.md)
- [PHASE_1_REPORT.md](PHASE_1_REPORT.md)
