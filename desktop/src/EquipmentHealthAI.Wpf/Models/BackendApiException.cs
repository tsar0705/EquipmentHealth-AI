namespace EquipmentHealthAI.Wpf.Models;

/// <summary>
/// Exception representing a structured HTTP or connectivity failure from the local backend.
/// </summary>
public sealed class BackendApiException : Exception
{
    public int? StatusCode { get; }
    public string ErrorCode { get; }
    public bool IsConnectivityFailure { get; }

    public BackendApiException(
        string message,
        string errorCode = "BACKEND_ERROR",
        int? statusCode = null,
        bool isConnectivityFailure = false,
        Exception? innerException = null)
        : base(message, innerException)
    {
        ErrorCode = errorCode;
        StatusCode = statusCode;
        IsConnectivityFailure = isConnectivityFailure;
    }
}
