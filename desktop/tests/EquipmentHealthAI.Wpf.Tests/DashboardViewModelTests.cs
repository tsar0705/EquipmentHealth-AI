using EquipmentHealthAI.Wpf.Models;
using EquipmentHealthAI.Wpf.Services;
using EquipmentHealthAI.Wpf.ViewModels;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace EquipmentHealthAI.Wpf.Tests;

public sealed class DashboardViewModelTests
{
    [Fact]
    public async Task LoadAsync_TransitionsToReady_AndBuildsCharts()
    {
        var mock = new Mock<IBackendApiClient>();
        mock.Setup(c => c.GetDashboardSummaryAsync(null, null, null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new DashboardSummaryResponseDto(
                TotalObservations: 2,
                PredictedFailureCount: 1,
                HighRiskCount: 1,
                AvgFailureProbability: 0.45,
                RiskDistribution: new Dictionary<string, int> { ["Low"] = 1, ["Critical"] = 1 },
                ProductVariantDistribution: new Dictionary<string, int> { ["L"] = 2 },
                SensorStats: new Dictionary<string, SensorStatRangeDto>
                {
                    ["torque_nm"] = new(30, 45, 60)
                },
                ModelName: "RandomForest",
                ModelVersion: "1.0.0"));

        mock.Setup(c => c.GetObservationsAsync(null, null, null, 500, 0, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new ObservationListResponseDto(2, 500, 0, [
                new ObservationListItemDto(1, 1, 1, "L1", "L", 300, 310, 1500, 30, 20, 0, "2026", 1, "RF", "1.0", 0.05, 0, "Low", "2026"),
                new ObservationListItemDto(2, 1, 2, "L2", "L", 302, 311, 1300, 60, 220, 1, "2026", 2, "RF", "1.0", 0.85, 1, "Critical", "2026")
            ]));

        var vm = new DashboardViewModel(mock.Object, NullLogger<DashboardViewModel>.Instance);
        await vm.LoadAsync();

        Assert.Equal(ContentState.Ready, vm.State);
        Assert.Equal(2, vm.TotalObservations);
        Assert.NotEmpty(vm.RiskDistributionPlot.Series);
        Assert.NotEmpty(vm.TorqueSpeedPlot.Series);
        Assert.NotEmpty(vm.ToolWearPlot.Series);
    }

    [Fact]
    public async Task LoadAsync_TransitionsToEmpty_WhenZeroObservations()
    {
        var mock = new Mock<IBackendApiClient>();
        mock.Setup(c => c.GetDashboardSummaryAsync(null, null, null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new DashboardSummaryResponseDto(0, 0, 0, 0, new Dictionary<string, int>(), new Dictionary<string, int>(), new Dictionary<string, SensorStatRangeDto>(), null, null));
        mock.Setup(c => c.GetObservationsAsync(null, null, null, 500, 0, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new ObservationListResponseDto(0, 500, 0, []));

        var vm = new DashboardViewModel(mock.Object, NullLogger<DashboardViewModel>.Instance);
        await vm.LoadAsync();

        Assert.Equal(ContentState.Empty, vm.State);
    }

    [Fact]
    public async Task LoadAsync_RapidFilterChangesCancelStaleRequest()
    {
        var firstRequestStarted = new TaskCompletionSource();
        var secondCompleted = false;

        var mock = new Mock<IBackendApiClient>();
        mock.Setup(c => c.GetDashboardSummaryAsync(null, "L", null, It.IsAny<CancellationToken>()))
            .Returns<int?, string?, string?, CancellationToken>(async (_, _, _, ct) =>
            {
                firstRequestStarted.SetResult();
                await Task.Delay(5000, ct); // Will be cancelled by second request
                return new DashboardSummaryResponseDto(999, 0, 0, 0, new Dictionary<string, int>(), new Dictionary<string, int>(), new Dictionary<string, SensorStatRangeDto>(), null, null);
            });
        mock.Setup(c => c.GetObservationsAsync(null, "L", null, 500, 0, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new ObservationListResponseDto(0, 500, 0, []));

        mock.Setup(c => c.GetDashboardSummaryAsync(null, "H", null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(() =>
            {
                secondCompleted = true;
                return new DashboardSummaryResponseDto(5, 1, 1, 0.2, new Dictionary<string, int> { ["Low"] = 5 }, new Dictionary<string, int> { ["H"] = 5 }, new Dictionary<string, SensorStatRangeDto>(), "RF", "1.0");
            });
        mock.Setup(c => c.GetObservationsAsync(null, "H", null, 500, 0, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new ObservationListResponseDto(5, 500, 0, []));

        var vm = new DashboardViewModel(mock.Object, NullLogger<DashboardViewModel>.Instance);
        vm.SelectedProductType = "L";
        await firstRequestStarted.Task;
        vm.SelectedProductType = "H";
        await Task.Delay(50);

        Assert.True(secondCompleted);
        Assert.Equal(5, vm.TotalObservations);
    }
}
