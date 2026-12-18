using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using EquipmentHealthAI.Wpf.Services;
using Microsoft.Extensions.Logging;

namespace EquipmentHealthAI.Wpf.ViewModels;

/// <summary>
/// Shell ViewModel coordinating navigation, backend health, model readiness, and cross-view refreshes.
/// </summary>
public sealed partial class MainViewModel : ObservableObject
{
    private readonly IBackendApiClient _apiClient;
    private readonly ILogger<MainViewModel> _logger;

    public DashboardViewModel Dashboard { get; }
    public ImportViewModel Import { get; }
    public ObservationsViewModel Explorer { get; }
    public ObservationDetailViewModel Inspection { get; }
    public ReportsViewModel Reports { get; }

    [ObservableProperty] private ConnectionState _connectionState = ConnectionState.Loading;
    [ObservableProperty] private bool _isModelLoaded;
    [ObservableProperty] private string _statusHeadline = "Checking local backend...";
    [ObservableProperty] private string _statusDetail = "Connecting to http://127.0.0.1:8000/api/health";
    [ObservableProperty] private string _datasetAttribution =
        "UCI AI4I 2020 Predictive Maintenance Dataset (Synthetic, CC BY 4.0)";

    [ObservableProperty] private NavigationSection _activeSection = NavigationSection.Dashboard;

    public bool IsLoading => ConnectionState == ConnectionState.Loading;
    public bool IsConnected => ConnectionState == ConnectionState.Connected;
    public bool IsDisconnected => ConnectionState == ConnectionState.Disconnected;

    public bool IsDashboardActive => ActiveSection == NavigationSection.Dashboard;
    public bool IsImportActive => ActiveSection == NavigationSection.Import;
    public bool IsExplorerActive => ActiveSection == NavigationSection.Explorer;
    public bool IsInspectionActive => ActiveSection == NavigationSection.Inspection;
    public bool IsReportsActive => ActiveSection == NavigationSection.Reports;

    public MainViewModel(
        IBackendApiClient apiClient,
        DashboardViewModel dashboard,
        ImportViewModel import,
        ObservationsViewModel explorer,
        ObservationDetailViewModel inspection,
        ReportsViewModel reports,
        ILogger<MainViewModel> logger)
    {
        _apiClient = apiClient;
        Dashboard = dashboard;
        Import = import;
        Explorer = explorer;
        Inspection = inspection;
        Reports = reports;
        _logger = logger;

        Import.OnImportSucceededAsync = async () =>
        {
            await Dashboard.LoadAsync();
            await Explorer.ApplyFiltersAsync();
        };

        Explorer.OnInspectRequested = observationId =>
        {
            ActiveSection = NavigationSection.Inspection;
            _ = Inspection.LoadObservationAsync(observationId);
        };
    }

    partial void OnConnectionStateChanged(ConnectionState value)
    {
        OnPropertyChanged(nameof(IsLoading));
        OnPropertyChanged(nameof(IsConnected));
        OnPropertyChanged(nameof(IsDisconnected));
        CheckHealthCommand.NotifyCanExecuteChanged();
    }

    partial void OnActiveSectionChanged(NavigationSection value)
    {
        OnPropertyChanged(nameof(IsDashboardActive));
        OnPropertyChanged(nameof(IsImportActive));
        OnPropertyChanged(nameof(IsExplorerActive));
        OnPropertyChanged(nameof(IsInspectionActive));
        OnPropertyChanged(nameof(IsReportsActive));
    }

    [RelayCommand]
    private void Navigate(NavigationSection section)
    {
        ActiveSection = section;
        if (section == NavigationSection.Reports)
        {
            _ = Reports.LoadHistoryAsync();
        }
        else if (section == NavigationSection.Explorer && Explorer.Observations.Count == 0)
        {
            _ = Explorer.LoadPageAsync();
        }
    }

    [RelayCommand(CanExecute = nameof(CanCheckHealth))]
    public async Task CheckHealthAsync(CancellationToken cancellationToken = default)
    {
        ConnectionState = ConnectionState.Loading;
        IsModelLoaded = false;
        StatusHeadline = "Connecting to local backend...";
        StatusDetail = "Sending health check to /api/health";

        var health = await _apiClient.GetHealthAsync(cancellationToken);
        if (health is null)
        {
            ConnectionState = ConnectionState.Disconnected;
            StatusHeadline = "Backend Disconnected";
            StatusDetail = "Local FastAPI service is not reachable. Start the backend and click Retry.";
            _logger.LogWarning("Desktop shell entered Disconnected state.");
            return;
        }

        ConnectionState = ConnectionState.Connected;
        IsModelLoaded = health.ModelLoaded;
        StatusHeadline = health.ModelLoaded
            ? $"Connected ({health.Service} v{health.Version})"
            : $"Connected – Degraded ({health.Service} v{health.Version})";
        StatusDetail = health.ModelLoaded
            ? $"Model Ready: {health.ModelName} (v{health.ModelVersion})"
            : $"Model Unavailable: {health.ModelError ?? "No trained model bundle loaded."}";
        DatasetAttribution = health.DatasetAttribution;

        await Dashboard.LoadAsync();
        await Explorer.LoadPageAsync();
        await Reports.LoadHistoryAsync(cancellationToken);
    }

    private bool CanCheckHealth() => ConnectionState != ConnectionState.Loading;
}
