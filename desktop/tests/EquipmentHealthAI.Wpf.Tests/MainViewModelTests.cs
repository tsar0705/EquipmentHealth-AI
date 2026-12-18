using EquipmentHealthAI.Wpf.Models;
using EquipmentHealthAI.Wpf.Services;
using EquipmentHealthAI.Wpf.ViewModels;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace EquipmentHealthAI.Wpf.Tests;

public sealed class MainViewModelTests
{
    private static MainViewModel CreateMainViewModel(IBackendApiClient apiClient)
    {
        var dialog = new Mock<IDialogService>().Object;
        return new MainViewModel(
            apiClient,
            new DashboardViewModel(apiClient, NullLogger<DashboardViewModel>.Instance),
            new ImportViewModel(apiClient, dialog, NullLogger<ImportViewModel>.Instance),
            new ObservationsViewModel(apiClient, NullLogger<ObservationsViewModel>.Instance),
            new ObservationDetailViewModel(apiClient, NullLogger<ObservationDetailViewModel>.Instance),
            new ReportsViewModel(apiClient, dialog, NullLogger<ReportsViewModel>.Instance),
            NullLogger<MainViewModel>.Instance);
    }

    [Fact]
    public async Task CheckHealthAsync_TransitionsToConnectedDegraded_WhenModelMissing()
    {
        var mockClient = new Mock<IBackendApiClient>();
        mockClient.Setup(c => c.GetHealthAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new HealthStatusDto(
                Status: "degraded",
                Service: "EquipmentHealth AI Backend",
                Version: "0.2.0",
                ModelLoaded: false,
                ModelName: null,
                ModelVersion: null,
                ModelError: "Missing bundle",
                DatasetAttribution: "UCI AI4I 2020 (Synthetic, CC BY 4.0)"));
        mockClient.Setup(c => c.GetDashboardSummaryAsync(null, null, null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new DashboardSummaryResponseDto(0, 0, 0, 0, new Dictionary<string, int>(), new Dictionary<string, int>(), new Dictionary<string, SensorStatRangeDto>(), null, null));
        mockClient.Setup(c => c.GetObservationsAsync(null, null, null, It.IsAny<int>(), It.IsAny<int>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new ObservationListResponseDto(0, 50, 0, []));
        mockClient.Setup(c => c.GetReportHistoryAsync(50, 0, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new ReportHistoryResponseDto(0, 50, 0, []));

        var vm = CreateMainViewModel(mockClient.Object);
        await vm.CheckHealthAsync();

        Assert.Equal(ConnectionState.Connected, vm.ConnectionState);
        Assert.False(vm.IsModelLoaded);
        Assert.Contains("Degraded", vm.StatusHeadline);
    }

    [Fact]
    public async Task CheckHealthAsync_TransitionsToDisconnected_WhenBackendIsUnreachable()
    {
        var mockClient = new Mock<IBackendApiClient>();
        mockClient.Setup(c => c.GetHealthAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync((HealthStatusDto?)null);

        var vm = CreateMainViewModel(mockClient.Object);
        await vm.CheckHealthAsync();

        Assert.Equal(ConnectionState.Disconnected, vm.ConnectionState);
        Assert.True(vm.IsDisconnected);
        Assert.False(vm.IsConnected);
    }
}
