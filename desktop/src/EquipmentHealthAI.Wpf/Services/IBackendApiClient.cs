using EquipmentHealthAI.Wpf.Models;

namespace EquipmentHealthAI.Wpf.Services;

/// <summary>
/// Typed client interface covering all eight local FastAPI endpoints.
/// </summary>
public interface IBackendApiClient
{
    Task<HealthStatusDto?> GetHealthAsync(CancellationToken cancellationToken = default);

    Task<IngestCsvResponseDto> IngestCsvAsync(
        string filePath,
        CancellationToken cancellationToken = default);

    Task<ObservationListResponseDto> GetObservationsAsync(
        int? batchId = null,
        string? productType = null,
        string? riskTier = null,
        int limit = 50,
        int offset = 0,
        CancellationToken cancellationToken = default);

    Task<ObservationDetailResponseDto> GetObservationDetailAsync(
        int observationId,
        CancellationToken cancellationToken = default);

    Task<DashboardSummaryResponseDto> GetDashboardSummaryAsync(
        int? batchId = null,
        string? productType = null,
        string? riskTier = null,
        CancellationToken cancellationToken = default);

    Task<SinglePredictResponseDto> PredictSingleAsync(
        SinglePredictRequestDto request,
        CancellationToken cancellationToken = default);

    Task<ExportedFileDto> ExportReportAsync(
        ReportExportRequestDto request,
        CancellationToken cancellationToken = default);

    Task<ReportHistoryResponseDto> GetReportHistoryAsync(
        int limit = 50,
        int offset = 0,
        CancellationToken cancellationToken = default);
}
