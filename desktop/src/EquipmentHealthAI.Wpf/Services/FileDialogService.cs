using Microsoft.Win32;

namespace EquipmentHealthAI.Wpf.Services;

public sealed class FileDialogService : IDialogService
{
    public string? ShowOpenCsvDialog()
    {
        var dialog = new OpenFileDialog
        {
            Title = "Select Industrial Sensor CSV File",
            Filter = "CSV files (*.csv)|*.csv|All files (*.*)|*.*",
            CheckFileExists = true,
            Multiselect = false
        };
        return dialog.ShowDialog() == true ? dialog.FileName : null;
    }

    public string? ShowSaveReportDialog(string defaultFileName, string format)
    {
        var isPdf = string.Equals(format, "PDF", StringComparison.OrdinalIgnoreCase);
        var dialog = new SaveFileDialog
        {
            Title = $"Save {format.ToUpperInvariant()} Assessment Report",
            FileName = defaultFileName,
            Filter = isPdf ? "PDF files (*.pdf)|*.pdf" : "CSV files (*.csv)|*.csv",
            DefaultExt = isPdf ? ".pdf" : ".csv",
            AddExtension = true
        };
        return dialog.ShowDialog() == true ? dialog.FileName : null;
    }
}
