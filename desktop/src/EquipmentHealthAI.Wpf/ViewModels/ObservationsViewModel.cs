using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using EquipmentHealthAI.Wpf.Models;
using EquipmentHealthAI.Wpf.Services;
using Microsoft.Extensions.Logging;

namespace EquipmentHealthAI.Wpf.ViewModels;

public sealed partial class ObservationsViewModel : ObservableObject
{
    private readonly IBackendApiClient _apiClient;
    private readonly ILogger<ObservationsViewModel> _logger;
    private CancellationTokenSource? _loadCts;
    private long _requestSequence;

    public const int PageSize = 50;
    public Action<int>? OnInspectRequested { get; set; }

    public IReadOnlyList<string> ProductTypeOptions { get; } = ["All", "L", "M", "H"];
    public IReadOnlyList<string> RiskTierOptions { get; } = ["All", "Low", "Moderate", "High", "Critical"];
    public IReadOnlyList<string> SortOptions { get; } =
        ["ID (Ascending)", "Probability (Highest First)", "Tool Wear (Highest First)"];

    [ObservableProperty] private ContentState _state = ContentState.Empty;
    [ObservableProperty] private string _statusMessage = "No observations loaded.";
    [ObservableProperty] private string _selectedProductType = "All";
    [ObservableProperty] private string _selectedRiskTier = "All";
    [ObservableProperty] private string _batchIdText = string.Empty;
    [ObservableProperty] private string _selectedSort = "ID (Ascending)";

    [ObservableProperty] private int _currentPage = 1;
    [ObservableProperty] private int _totalCount;
    [ObservableProperty] private ObservationListItemDto? _selectedObservation;

    public ObservableCollection<ObservationListItemDto> Observations { get; } = [];

    public int TotalPages => TotalCount == 0 ? 1 : (int)Math.Ceiling(TotalCount / (double)PageSize);
    public bool CanGoPrevious => CurrentPage > 1 && State != ContentState.Loading;
    public bool CanGoNext => CurrentPage < TotalPages && State != ContentState.Loading;
    public bool IsLoading => State == ContentState.Loading;
    public bool IsReady => State == ContentState.Ready;
    public bool IsEmpty => State == ContentState.Empty;
    public bool IsError => State == ContentState.Error;
    public bool IsDisconnected => State == ContentState.Disconnected;

    public ObservationsViewModel(IBackendApiClient apiClient, ILogger<ObservationsViewModel> logger)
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
        PreviousPageCommand.NotifyCanExecuteChanged();
        NextPageCommand.NotifyCanExecuteChanged();
    }

    partial void OnTotalCountChanged(int value)
    {
        OnPropertyChanged(nameof(TotalPages));
        NextPageCommand.NotifyCanExecuteChanged();
    }

    partial void OnCurrentPageChanged(int value)
    {
        PreviousPageCommand.NotifyCanExecuteChanged();
        NextPageCommand.NotifyCanExecuteChanged();
    }

    partial void OnSelectedProductTypeChanged(string value)
    {
        CurrentPage = 1;
        _ = LoadPageAsync();
    }

    partial void OnSelectedRiskTierChanged(string value)
    {
        CurrentPage = 1;
        _ = LoadPageAsync();
    }

    partial void OnSelectedSortChanged(string value) => ApplyPageSort();

    partial void OnSelectedObservationChanged(ObservationListItemDto? value) =>
        InspectSelectedCommand.NotifyCanExecuteChanged();

    [RelayCommand]
    public async Task ApplyFiltersAsync()
    {
        CurrentPage = 1;
        await LoadPageAsync();
    }

    [RelayCommand]
    public async Task LoadPageAsync()
    {
        _loadCts?.Cancel();
        _loadCts?.Dispose();
        _loadCts = new CancellationTokenSource();
        var token = _loadCts.Token;
        var requestId = Interlocked.Increment(ref _requestSequence);

        int? batchId = int.TryParse(BatchIdText, out var parsed) && parsed > 0 ? parsed : null;
        var productType = SelectedProductType == "All" ? null : SelectedProductType;
        var riskTier = SelectedRiskTier == "All" ? null : SelectedRiskTier;
        var offset = (CurrentPage - 1) * PageSize;

        State = ContentState.Loading;
        StatusMessage = $"Loading page {CurrentPage}...";

        try
        {
            var resp = await _apiClient.GetObservationsAsync(
                batchId, productType, riskTier, PageSize, offset, token);
            if (token.IsCancellationRequested || requestId != Interlocked.Read(ref _requestSequence)) return;

            TotalCount = resp.TotalCount;
            Observations.Clear();
            foreach (var item in SortItems(resp.Items))
            {
                Observations.Add(item);
            }

            if (resp.TotalCount == 0)
            {
                State = ContentState.Empty;
                StatusMessage = "No observations match the active filters.";
                return;
            }

            State = ContentState.Ready;
            StatusMessage = $"Page {CurrentPage} of {TotalPages} ({TotalCount:N0} total matching observations).";
        }
        catch (OperationCanceledException)
        {
            // Superseded by newer filter or page request
        }
        catch (BackendApiException ex)
        {
            if (token.IsCancellationRequested || requestId != Interlocked.Read(ref _requestSequence)) return;
            _logger.LogWarning(ex, "Observation explorer load failed ({ErrorCode}).", ex.ErrorCode);
            State = ex.IsConnectivityFailure ? ContentState.Disconnected : ContentState.Error;
            StatusMessage = ex.Message;
        }
    }

    [RelayCommand(CanExecute = nameof(CanGoPrevious))]
    private async Task PreviousPageAsync()
    {
        if (CurrentPage <= 1) return;
        CurrentPage--;
        await LoadPageAsync();
    }

    [RelayCommand(CanExecute = nameof(CanGoNext))]
    private async Task NextPageAsync()
    {
        if (CurrentPage >= TotalPages) return;
        CurrentPage++;
        await LoadPageAsync();
    }

    [RelayCommand(CanExecute = nameof(CanInspectSelected))]
    private void InspectSelected()
    {
        if (SelectedObservation is not null)
        {
            OnInspectRequested?.Invoke(SelectedObservation.Id);
        }
    }

    private bool CanInspectSelected() => SelectedObservation is not null;

    private void ApplyPageSort()
    {
        if (Observations.Count == 0) return;
        var sorted = SortItems(Observations.ToList()).ToList();
        Observations.Clear();
        foreach (var item in sorted) Observations.Add(item);
    }

    private IEnumerable<ObservationListItemDto> SortItems(IEnumerable<ObservationListItemDto> items) =>
        SelectedSort switch
        {
            "Probability (Highest First)" => items.OrderByDescending(i => i.FailureProbability).ThenBy(i => i.Id),
            "Tool Wear (Highest First)" => items.OrderByDescending(i => i.ToolWearMin).ThenBy(i => i.Id),
            _ => items.OrderBy(i => i.Id)
        };
}
