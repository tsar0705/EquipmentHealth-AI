# Phase 4 Report – Native C# WPF Desktop Application (MVVM)

## 1. Summary

Phase 4 implemented the full native **C# 14 / .NET 10 LTS (`net10.0-windows`) WPF** desktop application using **MVVM (`CommunityToolkit.Mvvm`)**, **Dependency Injection**, **Typed `HttpClient` (`IHttpClientFactory`)**, **`System.Text.Json`**, and **`OxyPlot.Wpf`**. Both `Debug` and `Release` configurations compiled with **0 warnings and 0 errors**, and all **42 Python tests** continue to pass. Execution of `dotnet test` and interactive WPF launch remain blocked on this host by Windows Smart App Control (`0x800711C7`).

---

## 2. Implemented Components

- **REST API Integration (`Models/ApiDtos.cs`, `Models/BackendApiException.cs`, `Services/BackendApiClient.cs`, `Services/BackendOptions.cs`)**:
  - Strongly typed `record` DTOs matching all 8 FastAPI endpoints (`snake_case` → PascalCase via `[JsonPropertyName]`).
  - Per-operation timeouts (`HealthCheck=3s`, `StandardQuery=10s`, `CsvIngestion=60s`, `ReportExport=30s`), `CancellationToken` propagation, structured `ErrorResponse` parsing into `BackendApiException`, malformed JSON handling, and configurable localhost URL (`EQUIPMENTHEALTH_API_URL`).
  - Backend enhancement: added `derived_features` (`temp_diff_k`, `mechanical_power_w`, `overstrain_index`) and `classification_threshold` (`0.2993`) to `GET /api/observations/{id}`.
- **ViewModels (`ViewModels/`)**:
  - `MainViewModel`: Navigation across 5 sections, backend health & model readiness indicators, `Retry`, and automatic Dashboard/Explorer refresh after CSV import.
  - `DashboardViewModel`: KPIs, consistent `ProductType`/`RiskTier`/`BatchId` filters, cancel-and-replace stale-response prevention, and 3 `OxyPlot.Wpf` charts (Risk Tier Bar Chart, Torque vs. Rotational Speed Scatter Plot on bounded 500-row sample, Tool Wear Histogram).
  - `ImportViewModel`: Native `OpenFileDialog`, file info, async upload, `CancelUploadCommand` (with explicit note that client cancellation does not undo an already-committed backend transaction), accepted/rejected counts, and row-level validation grid.
  - `ObservationsViewModel`: Server-side pagination (`PageSize=50`), consistent filtering, deterministic sorting, and `InspectSelectedCommand`.
  - `ObservationDetailViewModel`: Observation IDs, product quality variant (`L`/`M`/`H`), 5 sensors with units, derived features, failure probability, binary threshold (`0.2993`) visually distinct from demonstration risk tier, evidence-backed advisories, and disclaimers.
  - `ReportsViewModel`: Filtered CSV & PDF export, native `SaveFileDialog`, async file write, and report history table.
- **Native WPF Views & Theme (`Styles/Theme.xaml`, `Converters/UiConverters.cs`, `Views/`)**:
  - Navy (`#0F172A` / `#1E3A8A`), slate (`#475569` / `#CBD5E1`), and white (`#FFFFFF` / `#F8FAFC`) engineering theme.
  - `DataGrid` row and column virtualization (`EnableRowVirtualization="True"`, `VirtualizationMode="Recycling"`).
- **Expanded C# `xUnit` + `Moq` Tests (`desktop/tests/EquipmentHealthAI.Wpf.Tests/`)**:
  - `BackendApiClientTests.cs` (6 tests: snake_case deserialization, query string construction, `503 MODEL_NOT_LOADED` parsing, `HttpRequestException`, malformed JSON, PDF byte/filename export).
  - `DashboardViewModelTests.cs` (3 tests: `Ready` + charts, `Empty`, rapid filter cancellation).
  - `FeatureViewModelTests.cs` (4 tests: Import + refresh, Explorer pagination + inspection, Detail derived features, Reports CSV export + history).
  - `MainViewModelTests.cs` (2 tests: `Connected – Degraded`, `Disconnected`).

---

## 3. NuGet Dependency Versions (`net10.0-windows`)

- `CommunityToolkit.Mvvm` `8.4.0`
- `Microsoft.Extensions.DependencyInjection` `10.0.0`
- `Microsoft.Extensions.Http` `10.0.0`
- `Microsoft.Extensions.Logging` `10.0.0`
- `Microsoft.Extensions.Logging.Console` `10.0.0`
- `OxyPlot.Wpf` `2.2.0`
- `Microsoft.NET.Test.Sdk` `17.13.0`, `Moq` `4.20.72`, `xunit` `2.9.3`, `xunit.runner.visualstudio` `3.0.2`

---

## 4. Build & Test Verification Results

| Check | Command | Outcome | Notes |
|---|---|---|---|
| **NuGet Restore** | `dotnet restore desktop\EquipmentHealthAI.sln` | **PASSED** | `OxyPlot.Wpf 2.2.0` and all `.NET 10` packages restored cleanly. |
| **Debug Build** | `dotnet build desktop\EquipmentHealthAI.sln --no-restore -c Debug` | **PASSED** | `0 Warning(s)`, `0 Error(s)`. |
| **Release Build** | `dotnet build desktop\EquipmentHealthAI.sln --no-restore -c Release` | **PASSED** | `0 Warning(s)`, `0 Error(s)`. |
| **Python Suite** | `backend\.venv\Scripts\python.exe -m pytest backend/tests -v` | **PASSED** | `42 passed in 2.96s`. |
| **C# `xUnit` Tests** | `dotnet test desktop\EquipmentHealthAI.sln --no-build -c Debug` | **BLOCKED (SAC)** | Windows Smart App Control `0x800711C7` blocked loading unsigned `EquipmentHealthAI.Wpf.Tests.dll`. |
| **Interactive WPF Launch** | — | **NOT VERIFIED (BLOCKED)** | Blocked by Windows Smart App Control on unsigned local `.NET` binaries. |

---

## 5. C# & .NET Concepts Introduced in Phase 4

1. **Cancel-and-Replace Async Pattern (`CancellationTokenSource`)**: Cancelling superseded in-flight API requests during rapid filter changes so stale responses never overwrite newer UI state.
2. **Typed `HttpClient` Error Envelope Parsing**: Translating FastAPI `ErrorResponse` JSON into strongly typed `BackendApiException` instances while separating connectivity/timeout failures from HTTP 4xx/5xx validation errors.
3. **WPF Data Virtualization**: `VirtualizingPanel.IsVirtualizing="True"` and `VirtualizationMode="Recycling"` paired with server-side pagination (`limit=50`) to keep memory and visual-tree overhead flat.
4. **Value Converters (`IValueConverter`)**: Mapping `RiskTier` strings to semantic brushes and binary `0/1` predictions to human-readable labels without code-behind logic.
5. **Custom `HttpMessageHandler` Stubbing**: Testing `BackendApiClient` HTTP request construction, headers, and error responses deterministically in `xUnit` without live sockets.

---

## 6. Remaining Limitations

- No runtime screenshots or interactive UI verification could be captured on this host because Windows Smart App Control (`VerifiedAndReputablePolicyState = 1`) blocks unsigned locally compiled `.NET` binaries. Executing `dotnet test` in GitHub Actions CI (`windows-latest`) or an authorized interactive Windows developer environment is required before final delivery.
