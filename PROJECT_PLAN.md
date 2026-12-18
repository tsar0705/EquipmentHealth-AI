# EquipmentHealth AI – Project Plan

## 1. Executive Summary

**EquipmentHealth AI – Intelligent Equipment Health Monitoring and Predictive Maintenance** is a local-first Windows desktop application designed to demonstrate production-grade software engineering, machine learning rigor, and clean desktop architecture. It ingests synthetic industrial sensor observations (modeled on the UCI AI4I 2020 Predictive Maintenance Dataset), validates data quality, estimates failure risk using a calibrated scikit-learn pipeline, visualizes operational conditions in a C# WPF (MVVM) dashboard, generates transparent rule-based advisory recommendations, and exports assessment reports to CSV and PDF.

### Important Domain & Ethical Disclaimers
- **Synthetic Dataset**: The UCI AI4I 2020 Predictive Maintenance Dataset (Stephan Matzka, HTW Berlin, CC BY 4.0) is **synthetic**. This application must never represent the data as real industrial telemetry or claim affiliation with Rolls-Royce or any proprietary equipment.
- **Product Quality Variants**: `Type` values `L` (Low), `M` (Medium), and `H` (High) represent **product quality variants**, not physical equipment categories or machine models.
- **No Future Failure, RUL, or Time-Series Claims**: Model outputs represent calibrated statistical failure probability for an observed operating point—not a guarantee of future failure, remaining useful life (RUL) estimation, or safety certification. Dataset rows (`UDI` 1–10,000) do not represent timestamped equipment history.
- **Advisory Recommendations**: Maintenance recommendations are rule-based advisories **inspired by the synthetic AI4I dataset**, not validated maintenance or safety thresholds for real-world equipment.

---

## 2. Environment & Compatibility Audit

Observed on the target development machine (`c:\Users\Dell\Downloads\EquipmentHealth AI`):

| Component | Observed State | Compatibility & Action Required |
|---|---|---|
| **Operating System** | Windows 11 (`Microsoft Windows NT 10.0.26300.0`, x64) | Fully compatible with WPF (.NET Windows Desktop). |
| **.NET Runtimes** | `Microsoft.NETCore.App` & `Microsoft.WindowsDesktop.App` `6.0.35`, `8.0.22`, `10.0.11` | `.NET 10` Windows Desktop runtime (`10.0.11`) is present. |
| **.NET 10 LTS SDK** | **Not installed** (`dotnet --info` reports 0 SDKs) | **Blocker for C# build/test:** Install official **.NET 10 LTS SDK** (x64) from Microsoft (`https://dotnet.microsoft.com/en-us/download/dotnet/10.0`) and pin via `global.json`. (`winget.exe` is also inaccessible on this machine.) |
| **Python** | `Python 3.14.0` (`py -V:3.14`) | Installed. `pip.exe` is blocked by Windows Application Control policy; `python -m pip` works (`pip 26.2.1`). |
| **Python Packages** | `fastapi 0.136.1`, `uvicorn 0.46.0`, `pydantic 2.13.3`, `pandas 2.3.3`, `numpy 2.4.1`, `scikit-learn 1.9.1`, `joblib 1.6.0`, `reportlab 5.1.0`, `pytest 8.4.2`, `httpx 0.28.1` | Verified compatible on Python 3.14.0 (`python -m pip check` reports no broken requirements). |
| **Git** | `git version 2.55.0.windows.3` | Ready for version control. |

---

## 3. Dataset Audit: UCI AI4I 2020 Predictive Maintenance

- **Source**: [UCI Machine Learning Repository #601](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset)
- **License**: Creative Commons Attribution 4.0 International (**CC BY 4.0**), Attribution: *Stephan Matzka, HTW Berlin (2020)*.
- **Dimensions**: 10,000 rows × 14 columns.

### Schema Overview
1. `UDI` (int, 1–10,000): Unique row identifier.
2. `Product ID` (string): Quality variant prefix (`L`, `M`, `H`) + serial number.
3. `Type` (categorical: `L` 50%, `M` 30%, `H` 20%): **Product quality variant**.
4. `Air temperature [K]` (float): ~300 K (random walk).
5. `Process temperature [K]` (float): Air temp + ~10 K offset (random walk).
6. `Rotational speed [rpm]` (int/float): Calculated from power layout + noise.
7. `Torque [Nm]` (float): Normally distributed around 40 Nm ($\ge 0$).
8. `Tool wear [min]` (int): Cumulative tool wear minutes by product quality variant.
9. `Machine failure` (binary `0`/`1`): **Primary target** (`9,661` normal [96.61%], `339` failure [3.39%]).
10–14. `TWF`, `HDF`, `PWF`, `OSF`, `RNF` (binary `0`/`1`): Failure mode sub-indicators.

### Critical Data Leakage & Modeling Risks
1. **Target-Derived Leakage (`TWF`, `HDF`, `PWF`, `OSF`, `RNF`)**: These 5 columns are post-hoc failure mode flags that directly compose `Machine failure`. They **must be excluded** from model input features (`X`).
2. **Identifier Leakage (`UDI`, `Product ID`)**: `UDI` is a synthetic row index and `Product ID` encodes `Type` + serial number. Both **must be excluded** from `X`.
3. **Held-Out Test Isolation**: All preprocessing, feature scaling, model selection, hyperparameter tuning, probability calibration, and classification threshold selection must occur **exclusively** on training/validation splits without touching the held-out test set.
4. **Severe Class Imbalance (~3.39% positive)**: Accuracy is misleading. Models must be evaluated with **Precision, Recall, F1-score, PR-AUC (Average Precision), ROC-AUC, Brier Score, Reliability Diagram, and Confusion Matrices**.
5. **Random-Walk Temperature Structure**: Because `Air temperature [K]` and `Process temperature [K]` follow a synthetic random walk, a **contiguous-block holdout sensitivity analysis** will be run alongside stratified evaluation.
6. **Irreducible Noise (`RNF`)**: Random failures occur with 0.1% probability independent of sensor values, creating a natural ceiling on recall/precision.

---

## 4. Phased Development Roadmap

| Phase | Name | Primary Deliverables | Exit Gate |
|---|---|---|---|
| **Phase 1** | Requirements, Architecture & Environment Setup | Planning docs, `global.json` (.NET 10 LTS), Git repo, `backend/` FastAPI `/api/health` + `pytest` smoke test, `desktop/` WPF (`net10.0-windows`) + `xUnit` skeleton | Python `pytest` & `/api/health` pass; `.NET 10 SDK` installed & `dotnet build`/`test` pass. |
| **Phase 2** | Dataset Exploration & ML Experimentation | `ai4i2020.csv` EDA, leak-free pipeline, strictly isolated test split, Baseline vs RF vs GB comparison, calibration + Brier score + reliability diagram, contiguous-block sensitivity analysis, `model_bundle.joblib` | Reproducible training script; ML leakage & calibration tests pass; honest metrics logged. |
| **Phase 3** | FastAPI Prediction Service & SQLite Persistence | Atomic SQLite transactions, strict CSV validation (rejecting `NaN`/`Infinity`/malformed inputs), consistent filters, missing-model `503` handling, rule-based advisories, CSV/PDF export | All `pytest` unit, DB, and REST contract tests pass. |
| **Phase 4** | C# WPF Desktop Application (MVVM) | WPF shell (`net10.0-windows`), DI container, typed `HttpClient` with per-operation timeouts, ViewModels, loading/empty/error/disconnected states | WPF builds cleanly; C# `xUnit` ViewModel & client tests pass. |
| **Phase 5** | Backend Integration, Visualization & Reporting | Live FastAPI ↔ WPF integration, `OxyPlot.Wpf` interactive charts, consistent filters, advisory panel, CSV/PDF export | End-to-end user workflow verified locally from CSV import to PDF export. |
| **Phase 6** | Comprehensive Testing, Documentation & Packaging | Full regression run (`xUnit` + `pytest`), negative/edge-case tests, `README.md`, user guide, clean Git history | 100% of MVP acceptance criteria verified and documented. |

---

## 5. C# & .NET Learning Guide by Phase

- **Phase 1 (Project Structure & Tooling)**:
  - *Concepts*: `.csproj` SDK-style project files targeting `net10.0-windows`, `.sln` solutions, `global.json` SDK pinning, NuGet package management, `Debug` vs `Release` builds.
- **Phase 3–4 (Modern C# & MVVM Architecture)**:
  - *Concepts*: `async`/`await` and `Task<T>`, `CancellationToken` with per-operation `HttpClient` timeouts, `record` types for immutable DTOs, nullable reference types (`string?`), Dependency Injection (`IServiceCollection`, `AddHttpClient<T>`), `INotifyPropertyChanged` and `ICommand` via `CommunityToolkit.Mvvm` (`[ObservableProperty]`, `[RelayCommand]`).
- **Phase 5 (WPF UI, Data Binding & Error Handling)**:
  - *Concepts*: XAML layout panels (`Grid`, `StackPanel`, `DockPanel`), `{Binding}` modes, `ObservableCollection<T>`, `IValueConverter`, `DataTemplate`, UI thread marshaling (`Dispatcher`), `OpenFileDialog` / `SaveFileDialog`.
- **Phase 6 (C# Testing & Quality)**:
  - *Concepts*: `xUnit` (`[Fact]`, `[Theory]`, `[InlineData]`), mocking `HttpMessageHandler` or service interfaces (`Moq`), testing `async Task` ViewModel commands, structured logging with `ILogger<T>`.
