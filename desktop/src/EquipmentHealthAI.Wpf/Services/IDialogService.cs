namespace EquipmentHealthAI.Wpf.Services;

/// <summary>
/// Abstraction over native Windows file dialogs for unit-testable ViewModels.
/// </summary>
public interface IDialogService
{
    string? ShowOpenCsvDialog();
    string? ShowSaveReportDialog(string defaultFileName, string format);
}
