namespace EquipmentHealthAI.Wpf.Services;

/// <summary>
/// Configurable localhost backend endpoint options.
/// </summary>
public sealed class BackendOptions
{
    public string BaseUrl { get; set; } = "http://127.0.0.1:8000/";
}
