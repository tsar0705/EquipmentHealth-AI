# EquipmentHealth AI – Technical & Interview Guide

## 1. Key Architectural Decisions & Trade-Offs

1. **Two-Tier Local Client–Service (WPF + FastAPI) vs. Python.NET / ONNX**:
   - *Decision*: Keep C#/.NET 10 WPF for native Windows UX and Python FastAPI for `pandas`/`scikit-learn`/`ReportLab`, communicating over `http://127.0.0.1:8000`.
   - *Trade-off*: Requires running a local backend process alongside the desktop app, but avoids brittle Python-in-C# embedding or ONNX export issues for custom scikit-learn `ColumnTransformer` + `CalibratedClassifierCV` pipelines.
2. **Leak-Free ML Pipeline & Strict Held-Out Test Isolation**:
   - Excluded `UDI`, `Product ID`, `Machine failure`, and `TWF/HDF/PWF/OSF/RNF` via an explicit allow-list (`ALLOWED_FEATURES`).
   - Selected `RandomForest` strictly on 5-fold `StratifiedKFold` train-dev CV PR-AUC (`0.8903`) without peeking at the 20% held-out test set—even though `HistGradientBoosting` later scored slightly higher (`0.8998` vs `0.8733`) on the test set.
   - Applied `sigmoid` calibration (reducing held-out Brier score from `0.00921` to `0.00776`) and ran a contiguous-block holdout sensitivity check (showing PR-AUC `0.7772` under synthetic random-walk temperature drift).
3. **Stale-Response Prevention in WPF**:
   - Rapidly changing filters in `DashboardViewModel` or `ObservationsViewModel` uses both `CancellationTokenSource` cancel-and-replace **and** a monotonic `Interlocked.Increment(ref _requestSequence)` check so delayed responses never overwrite newer UI state.

---

## 2. C# & .NET Concepts for Python Developers

- **`record` DTOs (`ApiDtos.cs`)**: Similar to Python `@dataclass(frozen=True)` + Pydantic `BaseModel`; provides immutable value-based equality and concise `[property: JsonPropertyName("...")]` mapping for `System.Text.Json`.
- **Dependency Injection (`IServiceCollection` in `App.xaml.cs`)**: Centralizes object wiring (`AddHttpClient<IBackendApiClient, BackendApiClient>`, `AddSingleton<MainViewModel>`) instead of manual global imports, making ViewModels trivial to unit-test with `Moq`.
- **`async`/`await` + `CancellationToken` + `IHttpClientFactory`**: Prevents blocking the WPF UI thread during network I/O and avoids socket exhaustion by letting `IHttpClientFactory` pool underlying `HttpMessageHandler` instances.
- **MVVM (`CommunityToolkit.Mvvm`)**: `[ObservableProperty]` and `[RelayCommand]` source-generate `INotifyPropertyChanged` and `ICommand` boilerplate so XAML views bind declaratively with zero business logic in `.xaml.cs` code-behind.
- **UI Virtualization**: `VirtualizingPanel.IsVirtualizing="True"` on `DataGrid` renders only visible rows in the visual tree, keeping memory flat alongside server-side pagination (`limit=50`).

---

## 3. Likely Interview Questions & Concise Answers

- **Q: How did you prevent data leakage in the AI4I 2020 dataset?**
  - *A*: I used an explicit 6-column allow-list (`Type` + 5 sensors), stripped `UDI`, `Product ID`, `Machine failure`, and all 5 failure-mode flags (`TWF/HDF/PWF/OSF/RNF`), and isolated a 20% stratified test set before any scaling, CV, calibration, or threshold tuning.
- **Q: Why evaluate with PR-AUC and Brier score instead of accuracy?**
  - *A*: Failures are only `3.39%` (`339/10,000`), so a naive classifier gets `96.6%` accuracy. PR-AUC focuses on precision/recall of the rare failure class, while Brier score verifies that predicted probabilities are well-calibrated (`0.00776`).
- **Q: What happens if the backend goes offline or the model file is missing?**
  - *A*: `BackendApiClient` uses a 3s health-check timeout and transitions `MainViewModel` to `Disconnected` with a Retry button. If the backend is online without `model_bundle.joblib`, `/api/health` returns `status: "degraded"` (`model_loaded: false`) and inference endpoints return `503 MODEL_NOT_LOADED`.
