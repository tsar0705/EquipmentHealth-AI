using System.Windows;
using EquipmentHealthAI.Wpf.Services;
using EquipmentHealthAI.Wpf.ViewModels;
using EquipmentHealthAI.Wpf.Views;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace EquipmentHealthAI.Wpf;

public partial class App : Application
{
    private readonly ServiceProvider _serviceProvider;

    public App()
    {
        var services = new ServiceCollection();
        ConfigureServices(services);
        _serviceProvider = services.BuildServiceProvider();
    }

    private static void ConfigureServices(IServiceCollection services)
    {
        var options = new BackendOptions();
        var envBaseUrl = Environment.GetEnvironmentVariable("EQUIPMENTHEALTH_API_URL");
        if (!string.IsNullOrWhiteSpace(envBaseUrl))
        {
            options.BaseUrl = envBaseUrl;
        }
        services.AddSingleton(options);

        services.AddLogging(builder =>
        {
            builder.AddConsole();
            builder.SetMinimumLevel(LogLevel.Information);
        });

        services.AddHttpClient<IBackendApiClient, BackendApiClient>(client =>
        {
            client.BaseAddress = new Uri(options.BaseUrl);
        });

        services.AddSingleton<IDialogService, FileDialogService>();
        services.AddSingleton<DashboardViewModel>();
        services.AddSingleton<ImportViewModel>();
        services.AddSingleton<ObservationsViewModel>();
        services.AddSingleton<ObservationDetailViewModel>();
        services.AddSingleton<ReportsViewModel>();
        services.AddSingleton<MainViewModel>();
        services.AddSingleton<MainWindow>();
    }

    protected override async void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        var window = _serviceProvider.GetRequiredService<MainWindow>();
        var viewModel = _serviceProvider.GetRequiredService<MainViewModel>();
        window.DataContext = viewModel;
        window.Show();

        try
        {
            await viewModel.CheckHealthAsync();
        }
        catch (Exception ex)
        {
            var logger = _serviceProvider.GetRequiredService<ILogger<App>>();
            logger.LogError(ex, "Unhandled exception during initial backend health check.");
        }
    }

    protected override void OnExit(ExitEventArgs e)
    {
        _serviceProvider.Dispose();
        base.OnExit(e);
    }
}
