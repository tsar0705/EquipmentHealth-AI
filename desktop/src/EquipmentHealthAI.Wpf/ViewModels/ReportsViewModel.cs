using System.Collections.ObjectModel;
using System.IO;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using EquipmentHealthAI.Wpf.Models;
using EquipmentHealthAI.Wpf.Services;
using Microsoft.Extensions.Logging;

namespace EquipmentHealthAI.Wpf.ViewModels;

public sealed partial class ReportsViewModel : ObservableObject
{
    private readonly IBackendApiClient _apiClient;
    private readonly IDialogService _dialogService;
    private readonly ILogger<ReportsViewModel> _logger;

    public IReadOnlyList<string> ProductTypeOptions { get; } = ["All", "L", "M", "H"];
    public IReadOnlyList<string> RiskTierOptions { get; } = ["All", "Low", "Moderate", "High", "Critical"];

    [ObservableProperty] private string _selectedProductType = "All";
    [ObservableProperty] private string _selectedRiskTier = "All";
    [ObservableProperty] private string _batchIdText = string.Empty;
    [ObservableProperty] private bool _isBusy;
    [ObservableProperty] private bool _hasError;
    [ObservableProperty] private string _statusMessage = "Export filtered equipment assessments to CSV or PDF.";

    public ObservableCollection<ReportHistoryItemDto> HistoryItems { get; } = [];

    public ReportsViewModel(
        IBackendApiClient apiClient,
        IDialogService dialogService,
        ILogger<ReportsViewModel> logger)
    {
        _apiClient = apiClient;
        _dialogService = dialogService;
        _logger = logger;
    }

    partial void OnIsBusyChanged(bool value)
    {
        ExportCsvCommand.NotifyCanExecuteChanged();
        ExportPdfCommand.NotifyCanExecuteChanged();
    }

    [RelayCommand]
    public async Task LoadHistoryAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var resp = await _apiClient.GetReportHistoryAsync(50, 0, cancellationToken);
            HistoryItems.Clear();
            foreach (var item in resp.Items)
            {
                HistoryItems.Add(item);
            }
        }
        catch (BackendApiException ex)
        {
            HasError = true;
            StatusMessage = $"Unable to load report history: {ex.Message}";
            _logger.LogWarning(ex, "Failed loading report history.");
        }
    }

    [RelayCommand(CanExecute = nameof(CanExport))]
    private Task ExportCsvAsync() => ExportAsync("CSV");

    [RelayCommand(CanExecute = nameof(CanExport))]
    private Task ExportPdfAsync() => ExportAsync("PDF");

    public async Task ExportAsync(string format, CancellationToken cancellationToken = default)
    {
        int? batchId = int.TryParse(BatchIdText, out var parsed) && parsed > 0 ? parsed : null;
        var productType = SelectedProductType == "All" ? null : SelectedProductType;
        var riskTier = SelectedRiskTier == "All" ? null : SelectedRiskTier;

        var defaultName = $"equipment_health_report_{DateTime.UtcNow:yyyyMMdd_HHmmss}.{format.ToLowerInvariant()}";
        var savePath = _dialogService.ShowSaveReportDialog(defaultName, format);
        if (string.IsNullOrWhiteSpace(savePath)) return;

        IsBusy = true;
        HasError = false;
        StatusMessage = $"Generating {format} report...";

        try
        {
            var exported = await _apiClient.ExportReportAsync(
                new ReportExportRequestDto(format, batchId, productType, riskTier),
                cancellationToken);

            await File.WriteAllBytesAsync(savePath, exported.Content, cancellationToken);
            StatusMessage = $"Saved {format} report ({exported.Content.Length / 1024.0:N1} KB) to {savePath}.";
            await LoadHistoryAsync(cancellationToken);
        }
        catch (BackendApiException ex)
        {
            HasError = true;
            StatusMessage = $"Report export failed ({ex.ErrorCode}): {ex.Message}";
            _logger.LogWarning(ex, "Report export failed.");
        }
        catch (IOException ex)
        {
            HasError = true;
            StatusMessage = $"Failed writing report file: {ex.Message}";
            _logger.LogError(ex, "Disk write error during report export.");
        }
        finally
        {
            IsBusy = false;
        }
    }

    private bool CanExport() => !IsBusy;
}
