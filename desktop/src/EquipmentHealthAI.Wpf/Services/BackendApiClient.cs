using System.IO;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using EquipmentHealthAI.Wpf.Models;
using Microsoft.Extensions.Logging;

namespace EquipmentHealthAI.Wpf.Services;

/// <summary>
/// Typed HTTP client bound to the configurable localhost FastAPI service.
/// </summary>
public sealed class BackendApiClient : IBackendApiClient
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<BackendApiClient> _logger;

    public BackendApiClient(HttpClient httpClient, ILogger<BackendApiClient> logger)
    {
        _httpClient = httpClient;
        _logger = logger;
    }

    public async Task<HealthStatusDto?> GetHealthAsync(CancellationToken cancellationToken = default)
    {
        using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeoutCts.CancelAfter(ApiTimeouts.HealthCheck);

        try
        {
            var response = await _httpClient.GetAsync("api/health", timeoutCts.Token);
            response.EnsureSuccessStatusCode();
            return await response.Content.ReadFromJsonAsync<HealthStatusDto>(cancellationToken: timeoutCts.Token);
        }
        catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
        {
            _logger.LogWarning("Health check timed out after {Seconds}s.", ApiTimeouts.HealthCheck.TotalSeconds);
            return null;
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "Local backend unreachable during health check.");
            return null;
        }
        catch (JsonException ex)
        {
            _logger.LogError(ex, "Malformed JSON returned by /api/health.");
            return null;
        }
    }

    public async Task<IngestCsvResponseDto> IngestCsvAsync(
        string filePath,
        CancellationToken cancellationToken = default)
    {
        if (!File.Exists(filePath))
            throw new FileNotFoundException("Selected CSV file does not exist.", filePath);

        using var form = new MultipartFormDataContent();
        await using var stream = File.OpenRead(filePath);
        using var fileContent = new StreamContent(stream);
        fileContent.Headers.ContentType = new MediaTypeHeaderValue("text/csv");
        form.Add(fileContent, "file", Path.GetFileName(filePath));

        return await SendJsonAsync<IngestCsvResponseDto>(
            () => new HttpRequestMessage(HttpMethod.Post, "api/ingest/csv") { Content = form },
            ApiTimeouts.CsvIngestion,
            cancellationToken);
    }

    public Task<ObservationListResponseDto> GetObservationsAsync(
        int? batchId = null,
        string? productType = null,
        string? riskTier = null,
        int limit = 50,
        int offset = 0,
        CancellationToken cancellationToken = default)
    {
        var query = BuildFilterQuery(batchId, productType, riskTier);
        query.Add($"limit={limit}");
        query.Add($"offset={offset}");
        var uri = $"api/observations?{string.Join("&", query)}";

        return SendJsonAsync<ObservationListResponseDto>(
            () => new HttpRequestMessage(HttpMethod.Get, uri),
            ApiTimeouts.StandardQuery,
            cancellationToken);
    }

    public Task<ObservationDetailResponseDto> GetObservationDetailAsync(
        int observationId,
        CancellationToken cancellationToken = default)
    {
        return SendJsonAsync<ObservationDetailResponseDto>(
            () => new HttpRequestMessage(HttpMethod.Get, $"api/observations/{observationId}"),
            ApiTimeouts.StandardQuery,
            cancellationToken);
    }

    public Task<DashboardSummaryResponseDto> GetDashboardSummaryAsync(
        int? batchId = null,
        string? productType = null,
        string? riskTier = null,
        CancellationToken cancellationToken = default)
    {
        var query = BuildFilterQuery(batchId, productType, riskTier);
        var uri = query.Count > 0
            ? $"api/dashboard/summary?{string.Join("&", query)}"
            : "api/dashboard/summary";

        return SendJsonAsync<DashboardSummaryResponseDto>(
            () => new HttpRequestMessage(HttpMethod.Get, uri),
            ApiTimeouts.StandardQuery,
            cancellationToken);
    }

    public Task<SinglePredictResponseDto> PredictSingleAsync(
        SinglePredictRequestDto request,
        CancellationToken cancellationToken = default)
    {
        return SendJsonAsync<SinglePredictResponseDto>(
            () => new HttpRequestMessage(HttpMethod.Post, "api/predict/single")
            {
                Content = JsonContent.Create(request)
            },
            ApiTimeouts.StandardQuery,
            cancellationToken);
    }

    public async Task<ExportedFileDto> ExportReportAsync(
        ReportExportRequestDto request,
        CancellationToken cancellationToken = default)
    {
        using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeoutCts.CancelAfter(ApiTimeouts.ReportExport);

        try
        {
            using var msg = new HttpRequestMessage(HttpMethod.Post, "api/reports/export")
            {
                Content = JsonContent.Create(request)
            };
            using var response = await _httpClient.SendAsync(msg, timeoutCts.Token);
            if (!response.IsSuccessStatusCode)
            {
                await ThrowStructuredApiErrorAsync(response, timeoutCts.Token);
            }

            var bytes = await response.Content.ReadAsByteArrayAsync(timeoutCts.Token);
            var fileName = response.Content.Headers.ContentDisposition?.FileNameStar
                ?? response.Content.Headers.ContentDisposition?.FileName?.Trim('"')
                ?? $"equipment_health_report.{request.Format.ToLowerInvariant()}";
            var contentType = response.Content.Headers.ContentType?.MediaType ?? "application/octet-stream";
            return new ExportedFileDto(bytes, fileName, contentType);
        }
        catch (OperationCanceledException ex) when (!cancellationToken.IsCancellationRequested)
        {
            throw new BackendApiException(
                $"Report export timed out after {ApiTimeouts.ReportExport.TotalSeconds}s.",
                errorCode: "TIMEOUT",
                isConnectivityFailure: true,
                innerException: ex);
        }
        catch (HttpRequestException ex)
        {
            throw new BackendApiException(
                "Unable to reach local backend while exporting report.",
                errorCode: "BACKEND_DISCONNECTED",
                isConnectivityFailure: true,
                innerException: ex);
        }
    }

    public Task<ReportHistoryResponseDto> GetReportHistoryAsync(
        int limit = 50,
        int offset = 0,
        CancellationToken cancellationToken = default)
    {
        return SendJsonAsync<ReportHistoryResponseDto>(
            () => new HttpRequestMessage(HttpMethod.Get, $"api/reports/history?limit={limit}&offset={offset}"),
            ApiTimeouts.StandardQuery,
            cancellationToken);
    }

    private async Task<T> SendJsonAsync<T>(
        Func<HttpRequestMessage> requestFactory,
        TimeSpan timeout,
        CancellationToken cancellationToken)
    {
        using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeoutCts.CancelAfter(timeout);

        try
        {
            using var request = requestFactory();
            using var response = await _httpClient.SendAsync(request, timeoutCts.Token);
            if (!response.IsSuccessStatusCode)
            {
                await ThrowStructuredApiErrorAsync(response, timeoutCts.Token);
            }

            var payload = await response.Content.ReadFromJsonAsync<T>(cancellationToken: timeoutCts.Token);
            if (payload is null)
            {
                throw new BackendApiException(
                    "Backend returned an empty JSON response.",
                    errorCode: "MALFORMED_RESPONSE",
                    statusCode: (int)response.StatusCode);
            }
            return payload;
        }
        catch (OperationCanceledException ex) when (!cancellationToken.IsCancellationRequested)
        {
            throw new BackendApiException(
                $"Request timed out after {timeout.TotalSeconds}s.",
                errorCode: "TIMEOUT",
                isConnectivityFailure: true,
                innerException: ex);
        }
        catch (HttpRequestException ex)
        {
            throw new BackendApiException(
                "Local FastAPI backend is unreachable.",
                errorCode: "BACKEND_DISCONNECTED",
                isConnectivityFailure: true,
                innerException: ex);
        }
        catch (JsonException ex)
        {
            throw new BackendApiException(
                "Received malformed JSON from local backend.",
                errorCode: "MALFORMED_RESPONSE",
                innerException: ex);
        }
    }

    private static async Task ThrowStructuredApiErrorAsync(
        HttpResponseMessage response,
        CancellationToken cancellationToken)
    {
        var status = (int)response.StatusCode;
        var raw = await response.Content.ReadAsStringAsync(cancellationToken);
        try
        {
            var err = JsonSerializer.Deserialize<ApiErrorDto>(raw);
            if (err is not null && !string.IsNullOrWhiteSpace(err.ErrorCode))
            {
                throw new BackendApiException(err.Message, err.ErrorCode, status);
            }
        }
        catch (JsonException)
        {
            // Fall through to generic HTTP error when body is not structured ErrorResponse
        }

        throw new BackendApiException(
            $"Backend returned HTTP {status} ({response.ReasonPhrase}).",
            errorCode: $"HTTP_{status}",
            statusCode: status);
    }

    private static List<string> BuildFilterQuery(int? batchId, string? productType, string? riskTier)
    {
        var parts = new List<string>();
        if (batchId.HasValue)
            parts.Add($"batch_id={batchId.Value}");
        if (!string.IsNullOrWhiteSpace(productType) && !string.Equals(productType, "All", StringComparison.OrdinalIgnoreCase))
            parts.Add($"product_type={Uri.EscapeDataString(productType)}");
        if (!string.IsNullOrWhiteSpace(riskTier) && !string.Equals(riskTier, "All", StringComparison.OrdinalIgnoreCase))
            parts.Add($"risk_tier={Uri.EscapeDataString(riskTier)}");
        return parts;
    }
}
