using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using EquipmentHealthAI.Wpf.Models;
using EquipmentHealthAI.Wpf.Services;
using Microsoft.Extensions.Logging;
using OxyPlot;
using OxyPlot.Axes;
using OxyPlot.Series;

namespace EquipmentHealthAI.Wpf.ViewModels;

public sealed partial class DashboardViewModel : ObservableObject
{
    private readonly IBackendApiClient _apiClient;
    private readonly ILogger<DashboardViewModel> _logger;
    private CancellationTokenSource? _loadCts;
    private long _requestSequence;

    public IReadOnlyList<string> ProductTypeOptions { get; } = ["All", "L", "M", "H"];
    public IReadOnlyList<string> RiskTierOptions { get; } = ["All", "Low", "Moderate", "High", "Critical"];

    [ObservableProperty] private ContentState _state = ContentState.Empty;
    [ObservableProperty] private string _statusMessage = "No observations loaded yet.";
    [ObservableProperty] private string _selectedProductType = "All";
    [ObservableProperty] private string _selectedRiskTier = "All";
    [ObservableProperty] private string _batchIdText = string.Empty;

    [ObservableProperty] private int _totalObservations;
    [ObservableProperty] private int _predictedFailureCount;
    [ObservableProperty] private int _highRiskCount;
    [ObservableProperty] private double _avgFailureProbability;
    [ObservableProperty] private string _activeModelText = "Not loaded";

    [ObservableProperty] private PlotModel _riskDistributionPlot = new();
    [ObservableProperty] private PlotModel _torqueSpeedPlot = new();
    [ObservableProperty] private PlotModel _toolWearPlot = new();

    public ObservableCollection<KeyValuePair<string, SensorStatRangeDto>> SensorStats { get; } = [];

    public bool IsLoading => State == ContentState.Loading;
    public bool IsReady => State == ContentState.Ready;
    public bool IsEmpty => State == ContentState.Empty;
    public bool IsError => State == ContentState.Error;
    public bool IsDisconnected => State == ContentState.Disconnected;

    public DashboardViewModel(IBackendApiClient apiClient, ILogger<DashboardViewModel> logger)
    {
        _apiClient = apiClient;
        _logger = logger;
    }

    partial void OnStateChanged(ContentState value)
    {
        OnPropertyChanged(nameof(IsLoading));
        OnPropertyChanged(nameof(IsReady));
        OnPropertyChanged(nameof(IsEmpty));
        OnPropertyChanged(nameof(IsError));
        OnPropertyChanged(nameof(IsDisconnected));
    }

    partial void OnSelectedProductTypeChanged(string value) => _ = LoadAsync();
    partial void OnSelectedRiskTierChanged(string value) => _ = LoadAsync();

    [RelayCommand]
    public async Task LoadAsync()
    {
        _loadCts?.Cancel();
        _loadCts?.Dispose();
        _loadCts = new CancellationTokenSource();
        var token = _loadCts.Token;
        var requestId = Interlocked.Increment(ref _requestSequence);

        int? batchId = int.TryParse(BatchIdText, out var parsed) && parsed > 0 ? parsed : null;
        var productType = SelectedProductType == "All" ? null : SelectedProductType;
        var riskTier = SelectedRiskTier == "All" ? null : SelectedRiskTier;

        State = ContentState.Loading;
        StatusMessage = "Loading dashboard summary...";

        try
        {
            var summaryTask = _apiClient.GetDashboardSummaryAsync(batchId, productType, riskTier, token);
            // Fetch bounded sample (500 rows) for scatter/histogram without loading 10k rows into memory
            var sampleTask = _apiClient.GetObservationsAsync(batchId, productType, riskTier, limit: 500, offset: 0, token);

            await Task.WhenAll(summaryTask, sampleTask);
            if (token.IsCancellationRequested || requestId != Interlocked.Read(ref _requestSequence)) return;

            var summary = summaryTask.Result;
            var sample = sampleTask.Result;

            TotalObservations = summary.TotalObservations;
            PredictedFailureCount = summary.PredictedFailureCount;
            HighRiskCount = summary.HighRiskCount;
            AvgFailureProbability = summary.AvgFailureProbability;
            ActiveModelText = summary.ModelName is not null
                ? $"{summary.ModelName} (v{summary.ModelVersion})"
                : "Model not loaded";

            SensorStats.Clear();
            foreach (var kv in summary.SensorStats)
            {
                SensorStats.Add(kv);
            }

            if (summary.TotalObservations == 0)
            {
                State = ContentState.Empty;
                StatusMessage = "No observations match the selected filters. Import a CSV file to begin.";
                RiskDistributionPlot = new PlotModel { Title = "Risk Tier Distribution (No Data)" };
                TorqueSpeedPlot = new PlotModel { Title = "Torque vs Rotational Speed (No Data)" };
                ToolWearPlot = new PlotModel { Title = "Tool Wear Distribution (No Data)" };
                return;
            }

            BuildRiskDistributionChart(summary.RiskDistribution);
            BuildTorqueSpeedScatterChart(sample.Items);
            BuildToolWearHistogram(sample.Items);

            State = ContentState.Ready;
            StatusMessage = $"Showing {summary.TotalObservations:N0} observations.";
        }
        catch (OperationCanceledException)
        {
            // Superseded by a newer filter change
        }
        catch (BackendApiException ex)
        {
            if (token.IsCancellationRequested || requestId != Interlocked.Read(ref _requestSequence)) return;
            _logger.LogWarning(ex, "Dashboard load failed ({ErrorCode}).", ex.ErrorCode);
            State = ex.IsConnectivityFailure ? ContentState.Disconnected : ContentState.Error;
            StatusMessage = ex.Message;
        }
    }

    private void BuildRiskDistributionChart(IReadOnlyDictionary<string, int> distribution)
    {
        var model = new PlotModel { Title = "Demonstration Risk Tier Distribution (Full Filtered Dataset)" };
        var categoryAxis = new CategoryAxis { Position = AxisPosition.Left };
        var valueAxis = new LinearAxis { Position = AxisPosition.Bottom, Minimum = 0, Title = "Observations" };

        var tiers = new[] { "Low", "Moderate", "High", "Critical" };
        var series = new BarSeries { LabelPlacement = LabelPlacement.Inside, LabelFormatString = "{0}" };

        foreach (var tier in tiers)
        {
            categoryAxis.Labels.Add(tier);
            distribution.TryGetValue(tier, out var count);
            series.Items.Add(new BarItem { Value = count, Color = GetTierOxyColor(tier) });
        }

        model.Axes.Add(categoryAxis);
        model.Axes.Add(valueAxis);
        model.Series.Add(series);
        RiskDistributionPlot = model;
    }

    private void BuildTorqueSpeedScatterChart(IReadOnlyList<ObservationListItemDto> items)
    {
        var model = new PlotModel
        {
            Title = $"Torque vs Rotational Speed (First {items.Count} Filtered Observations)"
        };
        model.Axes.Add(new LinearAxis { Position = AxisPosition.Bottom, Title = "Rotational Speed [rpm]" });
        model.Axes.Add(new LinearAxis { Position = AxisPosition.Left, Title = "Torque [Nm]" });

        foreach (var tier in new[] { "Low", "Moderate", "High", "Critical" })
        {
            var scatter = new ScatterSeries
            {
                Title = tier,
                MarkerType = MarkerType.Circle,
                MarkerSize = tier is "High" or "Critical" ? 4.5 : 3.0,
                MarkerFill = GetTierOxyColor(tier)
            };
            foreach (var item in items.Where(i => i.RiskTier == tier))
            {
                scatter.Points.Add(new ScatterPoint(item.RotationalSpeedRpm, item.TorqueNm));
            }
            if (scatter.Points.Count > 0)
            {
                model.Series.Add(scatter);
            }
        }
        TorqueSpeedPlot = model;
    }

    private void BuildToolWearHistogram(IReadOnlyList<ObservationListItemDto> items)
    {
        var model = new PlotModel
        {
            Title = $"Tool Wear Distribution (First {items.Count} Filtered Observations)"
        };
        var bins = new[] { "0–50", "50–100", "100–150", "150–200", "200+" };
        var counts = new int[5];
        foreach (var item in items)
        {
            var idx = item.ToolWearMin switch
            {
                < 50 => 0,
                < 100 => 1,
                < 150 => 2,
                < 200 => 3,
                _ => 4
            };
            counts[idx]++;
        }

        var categoryAxis = new CategoryAxis { Position = AxisPosition.Bottom, Title = "Tool Wear [min]" };
        foreach (var b in bins) categoryAxis.Labels.Add(b);

        var valueAxis = new LinearAxis { Position = AxisPosition.Left, Minimum = 0, Title = "Count" };
        var barSeries = new BarSeries
        {
            FillColor = OxyColor.FromRgb(30, 58, 138),
            LabelFormatString = "{0}",
            LabelPlacement = LabelPlacement.Outside
        };
        // Note: OxyPlot.Wpf BarSeries is horizontal by default; use CategoryAxis on Left for vertical-safe layout
        categoryAxis.Position = AxisPosition.Left;
        valueAxis.Position = AxisPosition.Bottom;
        foreach (var c in counts) barSeries.Items.Add(new BarItem { Value = c });

        model.Axes.Add(categoryAxis);
        model.Axes.Add(valueAxis);
        model.Series.Add(barSeries);
        ToolWearPlot = model;
    }

    private static OxyColor GetTierOxyColor(string tier) => tier switch
    {
        "Low" => OxyColor.FromRgb(22, 163, 74),
        "Moderate" => OxyColor.FromRgb(217, 119, 6),
        "High" => OxyColor.FromRgb(234, 88, 12),
        "Critical" => OxyColor.FromRgb(220, 38, 38),
        _ => OxyColor.FromRgb(71, 85, 105)
    };
}
