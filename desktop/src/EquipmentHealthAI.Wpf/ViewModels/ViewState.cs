namespace EquipmentHealthAI.Wpf.ViewModels;

public enum ConnectionState
{
    Loading,
    Connected,
    Disconnected
}

public enum ContentState
{
    Loading,
    Ready,
    Empty,
    Error,
    Disconnected
}

public enum NavigationSection
{
    Dashboard,
    Import,
    Explorer,
    Inspection,
    Reports
}
