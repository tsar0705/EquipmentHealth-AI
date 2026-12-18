using EquipmentHealthAI.Wpf.Models;
using EquipmentHealthAI.Wpf.Services;
using EquipmentHealthAI.Wpf.ViewModels;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace EquipmentHealthAI.Wpf.Tests;

public sealed class FeatureViewModelTests
{
    [Fact]
    public async Task ImportViewModel_UploadsAndRefreshesDashboard()
    {
        var api = new Mock<IBackendApiClient>();
        var dialog = new Mock<IDialogService>();
        dialog.Setup(d => d.ShowOpenCsvDialog()).Returns("sample.csv");
        api.Setup(c => c.IngestCsvAsync("sample.csv", It.IsAny<CancellationToken>()))
            .ReturnsAsync(new IngestCsvResponseDto(1, "sample.csv", 10, 9, 1, [new RowValidationErrorDto(4, "Negative torque")]));

        var refreshed = false;
        var vm = new ImportViewModel(api.Object, dialog.Object, NullLogger<ImportViewModel>.Instance)
        {
            OnImportSucceededAsync = () => { refreshed = true; return Task.CompletedTask; }
        };

        vm.SelectFileCommand.Execute(null);
        await vm.UploadAsync();

        Assert.True(refreshed);
        Assert.False(vm.HasError);
        Assert.Single(vm.ValidationErrors);
        Assert.Equal(9, vm.LastResult!.AcceptedRows);
    }

    [Fact]
    public async Task ObservationsViewModel_PaginatesAndTriggersInspection()
    {
        var api = new Mock<IBackendApiClient>();
        var item = new ObservationListItemDto(42, 1, 42, "M42", "M", 300, 310, 1500, 40, 100, 0, "2026", 42, "RF", "1.0", 0.1, 0, "Low", "2026");
        api.Setup(c => c.GetObservationsAsync(null, null, null, 50, 0, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new ObservationListResponseDto(120, 50, 0, [item]));
        api.Setup(c => c.GetObservationsAsync(null, null, null, 50, 50, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new ObservationListResponseDto(120, 50, 50, [item]));

        int? inspectedId = null;
        var vm = new ObservationsViewModel(api.Object, NullLogger<ObservationsViewModel>.Instance)
        {
            OnInspectRequested = id => inspectedId = id
        };

        await vm.LoadPageAsync();
        Assert.Equal(3, vm.TotalPages);
        Assert.True(vm.CanGoNext);

        await vm.NextPageCommand.ExecuteAsync(null);
        Assert.Equal(2, vm.CurrentPage);

        vm.SelectedObservation = item;
        vm.InspectSelectedCommand.Execute(null);
        Assert.Equal(42, inspectedId);
    }

    [Fact]
    public async Task ObservationDetailViewModel_LoadsDerivedFeaturesAndRecommendations()
    {
        var api = new Mock<IBackendApiClient>();
        var obs = new ObservationListItemDto(7, 1, 7, "L7", "L", 300, 308, 1300, 55, 210, 1, "2026", 7, "RF", "1.0", 0.82, 1, "Critical", "2026");
        api.Setup(c => c.GetObservationDetailAsync(7, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new ObservationDetailResponseDto(
                obs,
                new DerivedFeaturesDto(8.0, 7487.5, 11550.0),
                0.2993,
                [new RecommendationDto(1, "TOOL_WEAR_INSPECTION", "Advisory", "Wear", "210 min", "Inspect", true)],
                "Probabilistic notice",
                "Advisory Only"));

        var vm = new ObservationDetailViewModel(api.Object, NullLogger<ObservationDetailViewModel>.Instance);
        await vm.LoadObservationAsync(7);

        Assert.Equal(ContentState.Ready, vm.State);
        Assert.Equal(0.2993, vm.Detail!.ClassificationThreshold);
        Assert.Single(vm.Recommendations);
    }

    [Fact]
    public async Task ReportsViewModel_ExportsAndReloadsHistory()
    {
        var tempFile = Path.Combine(Path.GetTempPath(), $"eh_test_{Guid.NewGuid():N}.csv");
        try
        {
            var api = new Mock<IBackendApiClient>();
            var dialog = new Mock<IDialogService>();
            dialog.Setup(d => d.ShowSaveReportDialog(It.IsAny<string>(), "CSV")).Returns(tempFile);
            api.Setup(c => c.ExportReportAsync(It.IsAny<ReportExportRequestDto>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new ExportedFileDto("id,product_id\n1,L1\n"u8.ToArray(), "r.csv", "text/csv"));
            api.Setup(c => c.GetReportHistoryAsync(50, 0, It.IsAny<CancellationToken>()))
                .ReturnsAsync(new ReportHistoryResponseDto(1, 50, 0, [new ReportHistoryItemDto(1, "CSV", "r.csv", 1, "1.0.0", "2026")]));

            var vm = new ReportsViewModel(api.Object, dialog.Object, NullLogger<ReportsViewModel>.Instance);
            await vm.ExportAsync("CSV");

            Assert.True(File.Exists(tempFile));
            Assert.False(vm.HasError);
            Assert.Single(vm.HistoryItems);
        }
        finally
        {
            if (File.Exists(tempFile)) File.Delete(tempFile);
        }
    }
}
