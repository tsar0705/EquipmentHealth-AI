using System.Collections.ObjectModel;
using System.IO;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using EquipmentHealthAI.Wpf.Models;
using EquipmentHealthAI.Wpf.Services;
using Microsoft.Extensions.Logging;

namespace EquipmentHealthAI.Wpf.ViewModels;

public sealed partial class ImportViewModel : ObservableObject
{
    private readonly IBackendApiClient _apiClient;
    private readonly IDialogService _dialogService;
    private readonly ILogger<ImportViewModel> _logger;
    private CancellationTokenSource? _uploadCts;

    public Func<Task>? OnImportSucceededAsync { get; set; }

    [ObservableProperty] private string _selectedFilePath = string.Empty;
    [ObservableProperty] private string _selectedFileInfo = "No CSV file selected.";
    [ObservableProperty] private bool _isUploading;
    [ObservableProperty] private string _statusMessage = "Select an AI4I-compatible CSV file to import.";
    [ObservableProperty] private bool _hasError;
    [ObservableProperty] private IngestCsvResponseDto? _lastResult;

    public ObservableCollection<RowValidationErrorDto> ValidationErrors { get; } = [];

    public bool HasSelectedFile => !string.IsNullOrWhiteSpace(SelectedFilePath);
    public bool HasResult => LastResult is not null;

    public ImportViewModel(
        IBackendApiClient apiClient,
        IDialogService dialogService,
        ILogger<ImportViewModel> logger)
    {
        _apiClient = apiClient;
        _dialogService = dialogService;
        _logger = logger;
    }

    partial void OnSelectedFilePathChanged(string value)
    {
        OnPropertyChanged(nameof(HasSelectedFile));
        UploadCommand.NotifyCanExecuteChanged();
    }

    partial void OnIsUploadingChanged(bool value)
    {
        UploadCommand.NotifyCanExecuteChanged();
        CancelUploadCommand.NotifyCanExecuteChanged();
    }

    partial void OnLastResultChanged(IngestCsvResponseDto? value) => OnPropertyChanged(nameof(HasResult));

    [RelayCommand]
    private void SelectFile()
    {
        var path = _dialogService.ShowOpenCsvDialog();
        if (string.IsNullOrWhiteSpace(path)) return;

        SelectedFilePath = path;
        if (File.Exists(path))
        {
            var info = new FileInfo(path);
            SelectedFileInfo = $"{info.Name} ({info.Length / 1024.0:N1} KB)";
        }
        else
        {
            SelectedFileInfo = path;
        }
        HasError = false;
        StatusMessage = "Ready to upload. Repeated imports create a new batch without overwriting prior batches.";
    }

    [RelayCommand(CanExecute = nameof(CanUpload))]
    public async Task UploadAsync()
    {
        _uploadCts?.Dispose();
        _uploadCts = new CancellationTokenSource();

        IsUploading = true;
        HasError = false;
        ValidationErrors.Clear();
        StatusMessage = "Uploading CSV and running calibrated risk assessment...";

        try
        {
            var result = await _apiClient.IngestCsvAsync(SelectedFilePath, _uploadCts.Token);
            LastResult = result;
            foreach (var err in result.ValidationErrors)
            {
                ValidationErrors.Add(err);
            }

            StatusMessage =
                $"Batch #{result.BatchId} complete: {result.AcceptedRows:N0} accepted, " +
                $"{result.RejectedRows:N0} rejected (out of {result.TotalRows:N0} rows).";

            if (OnImportSucceededAsync is not null)
            {
                await OnImportSucceededAsync();
            }
        }
        catch (OperationCanceledException)
        {
            HasError = true;
            StatusMessage =
                "Upload cancelled on client. Note: if the backend already received the file and committed the " +
                "atomic SQLite transaction, that batch remains persisted on the server.";
        }
        catch (BackendApiException ex)
        {
            HasError = true;
            StatusMessage = $"Import failed ({ex.ErrorCode}): {ex.Message}";
            _logger.LogWarning(ex, "CSV ingestion failed.");
        }
        finally
        {
            IsUploading = false;
        }
    }

    [RelayCommand(CanExecute = nameof(IsUploading))]
    private void CancelUpload()
    {
        _uploadCts?.Cancel();
    }

    private bool CanUpload() => HasSelectedFile && !IsUploading;
}
