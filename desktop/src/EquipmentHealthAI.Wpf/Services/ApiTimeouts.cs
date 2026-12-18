namespace EquipmentHealthAI.Wpf.Services;

/// <summary>
/// Dedicated per-operation timeouts for local FastAPI calls.
/// </summary>
public static class ApiTimeouts
{
    public static readonly TimeSpan HealthCheck = TimeSpan.FromSeconds(3);
    public static readonly TimeSpan StandardQuery = TimeSpan.FromSeconds(10);
    public static readonly TimeSpan CsvIngestion = TimeSpan.FromSeconds(60);
    public static readonly TimeSpan ReportExport = TimeSpan.FromSeconds(30);
}
