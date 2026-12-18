using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using EquipmentHealthAI.Wpf.Models;
using EquipmentHealthAI.Wpf.Services;
using Microsoft.Extensions.Logging;

namespace EquipmentHealthAI.Wpf.ViewModels;

public sealed partial class ObservationDetailViewModel : ObservableObject
{
    private readonly IBackendApiClient _apiClient;
    private readonly ILogger<ObservationDetailViewModel> _logger;
    private CancellationTokenSource? _loadCts;
    private long _requestSequence;

    [ObservableProperty] private ContentState _state = ContentState.Empty;
    [ObservableProperty] private string _statusMessage = "Select an observation in the Explorer tab to inspect.";
    [ObservableProperty] private ObservationDetailResponseDto? _detail;

    public ObservableCollection<RecommendationDto> Recommendations { get; } = [];

    public bool IsLoading => State == ContentState.Loading;
    public bool IsReady => State == ContentState.Ready;
    public bool IsEmpty => State == ContentState.Empty;
    public bool IsError => State == ContentState.Error;
    public bool IsDisconnected => State == ContentState.Disconnected;

    public ObservationDetailViewModel(IBackendApiClient apiClient, ILogger<ObservationDetailViewModel> logger)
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

    [RelayCommand]
    public async Task LoadObservationAsync(int observationId)
    {
        _loadCts?.Cancel();
        _loadCts?.Dispose();
        _loadCts = new CancellationTokenSource();
        var token = _loadCts.Token;
        var requestId = Interlocked.Increment(ref _requestSequence);

        State = ContentState.Loading;
        StatusMessage = $"Loading observation #{observationId}...";

        try
        {
            var resp = await _apiClient.GetObservationDetailAsync(observationId, token);
            if (token.IsCancellationRequested || requestId != Interlocked.Read(ref _requestSequence)) return;

            Detail = resp;
            Recommendations.Clear();
            foreach (var rec in resp.Recommendations)
            {
                Recommendations.Add(rec);
            }

            State = ContentState.Ready;
            StatusMessage = $"Inspecting Observation #{resp.Observation.Id} ({resp.Observation.ProductId}).";
        }
        catch (OperationCanceledException)
        {
            // Superseded by newer selection
        }
        catch (BackendApiException ex)
        {
            if (token.IsCancellationRequested || requestId != Interlocked.Read(ref _requestSequence)) return;
            _logger.LogWarning(ex, "Observation detail load failed ({ErrorCode}).", ex.ErrorCode);
            State = ex.IsConnectivityFailure ? ContentState.Disconnected : ContentState.Error;
            StatusMessage = ex.Message;
        }
    }
}
