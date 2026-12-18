using System.Net;
using System.Net.Http;
using System.Text;
using EquipmentHealthAI.Wpf.Models;
using EquipmentHealthAI.Wpf.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace EquipmentHealthAI.Wpf.Tests;

public sealed class BackendApiClientTests
{
    private sealed class StubHttpMessageHandler : HttpMessageHandler
    {
        private readonly Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> _handler;
        public Uri? LastRequestUri { get; private set; }
        public HttpMethod? LastMethod { get; private set; }

        public StubHttpMessageHandler(Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> handler)
        {
            _handler = handler;
        }

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            LastRequestUri = request.RequestUri;
            LastMethod = request.Method;
            return _handler(request, cancellationToken);
        }
    }

    private static BackendApiClient CreateClient(StubHttpMessageHandler handler)
    {
        var http = new HttpClient(handler) { BaseAddress = new Uri("http://127.0.0.1:8000/") };
        return new BackendApiClient(http, NullLogger<BackendApiClient>.Instance);
    }

    [Fact]
    public async Task GetHealthAsync_DeserializesSnakeCaseJson()
    {
        const string json = """
        {
          "status": "ok",
          "service": "EquipmentHealth AI Backend",
          "version": "0.2.0",
          "model_loaded": true,
          "model_name": "RandomForest (Calibrated: sigmoid)",
          "model_version": "1.0.0",
          "model_error": null,
          "dataset_attribution": "UCI AI4I 2020"
        }
        """;
        var handler = new StubHttpMessageHandler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(json, Encoding.UTF8, "application/json")
        }));
        var client = CreateClient(handler);

        var health = await client.GetHealthAsync();

        Assert.NotNull(health);
        Assert.Equal("ok", health!.Status);
        Assert.True(health.ModelLoaded);
        Assert.Equal("RandomForest (Calibrated: sigmoid)", health.ModelName);
        Assert.Null(health.ModelError);
        Assert.Equal("/api/health", handler.LastRequestUri!.AbsolutePath);
    }

    [Fact]
    public async Task GetObservationsAsync_ConstructsFilterAndPaginationQuery()
    {
        const string json = """{"total_count":0,"limit":50,"offset":50,"items":[]}""";
        var handler = new StubHttpMessageHandler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(json, Encoding.UTF8, "application/json")
        }));
        var client = CreateClient(handler);

        var res = await client.GetObservationsAsync(batchId: 2, productType: "L", riskTier: "Critical", limit: 50, offset: 50);

        Assert.Equal(0, res.TotalCount);
        Assert.Equal("?batch_id=2&product_type=L&risk_tier=Critical&limit=50&offset=50", handler.LastRequestUri!.Query);
    }

    [Fact]
    public async Task PredictSingleAsync_ParsesStructured503ModelNotLoadedError()
    {
        const string errJson = """{"error_code":"MODEL_NOT_LOADED","message":"No model loaded","details":{}}""";
        var handler = new StubHttpMessageHandler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.ServiceUnavailable)
        {
            Content = new StringContent(errJson, Encoding.UTF8, "application/json")
        }));
        var client = CreateClient(handler);

        var ex = await Assert.ThrowsAsync<BackendApiException>(() =>
            client.PredictSingleAsync(new SinglePredictRequestDto("L", 300, 310, 1500, 40, 50)));

        Assert.Equal(503, ex.StatusCode);
        Assert.Equal("MODEL_NOT_LOADED", ex.ErrorCode);
    }

    [Fact]
    public async Task GetDashboardSummaryAsync_ThrowsConnectivityErrorOnHttpRequestException()
    {
        var handler = new StubHttpMessageHandler((_, _) =>
            throw new HttpRequestException("Connection refused"));
        var client = CreateClient(handler);

        var ex = await Assert.ThrowsAsync<BackendApiException>(() => client.GetDashboardSummaryAsync());

        Assert.True(ex.IsConnectivityFailure);
        Assert.Equal("BACKEND_DISCONNECTED", ex.ErrorCode);
    }

    [Fact]
    public async Task GetHealthAsync_ReturnsNullOnMalformedJson()
    {
        var handler = new StubHttpMessageHandler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent("not-json", Encoding.UTF8, "application/json")
        }));
        var client = CreateClient(handler);

        var health = await client.GetHealthAsync();

        Assert.Null(health);
    }

    [Fact]
    public async Task ExportReportAsync_ReturnsBytesAndFilename()
    {
        var handler = new StubHttpMessageHandler((_, _) =>
        {
            var resp = new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new ByteArrayContent("%PDF-1.4"u8.ToArray())
            };
            resp.Content.Headers.ContentType = new System.Net.Http.Headers.MediaTypeHeaderValue("application/pdf");
            resp.Content.Headers.ContentDisposition = new System.Net.Http.Headers.ContentDispositionHeaderValue("attachment")
            {
                FileName = "report.pdf"
            };
            return Task.FromResult(resp);
        });
        var client = CreateClient(handler);

        var file = await client.ExportReportAsync(new ReportExportRequestDto("PDF", null, null, "Critical"));

        Assert.Equal("report.pdf", file.FileName);
        Assert.Equal("application/pdf", file.ContentType);
        Assert.True(file.Content.Length > 0);
    }
}
