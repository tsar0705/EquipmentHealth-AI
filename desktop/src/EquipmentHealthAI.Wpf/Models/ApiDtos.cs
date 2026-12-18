using System.Text.Json;
using System.Text.Json.Serialization;

namespace EquipmentHealthAI.Wpf.Models;

/// <summary>
/// Uniform structured error envelope returned by the local FastAPI backend.
/// </summary>
public sealed record ApiErrorDto(
    [property: JsonPropertyName("error_code")] string ErrorCode,
    [property: JsonPropertyName("message")] string Message,
    [property: JsonPropertyName("details")] JsonElement? Details = null);

public sealed record HealthStatusDto(
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("service")] string Service,
    [property: JsonPropertyName("version")] string Version,
    [property: JsonPropertyName("model_loaded")] bool ModelLoaded,
    [property: JsonPropertyName("model_name")] string? ModelName,
    [property: JsonPropertyName("model_version")] string? ModelVersion,
    [property: JsonPropertyName("model_error")] string? ModelError,
    [property: JsonPropertyName("dataset_attribution")] string DatasetAttribution);

public sealed record RowValidationErrorDto(
    [property: JsonPropertyName("row_number")] int RowNumber,
    [property: JsonPropertyName("reason")] string Reason);

public sealed record IngestCsvResponseDto(
    [property: JsonPropertyName("batch_id")] int BatchId,
    [property: JsonPropertyName("filename")] string Filename,
    [property: JsonPropertyName("total_rows")] int TotalRows,
    [property: JsonPropertyName("accepted_rows")] int AcceptedRows,
    [property: JsonPropertyName("rejected_rows")] int RejectedRows,
    [property: JsonPropertyName("validation_errors")] IReadOnlyList<RowValidationErrorDto> ValidationErrors);

public sealed record RecommendationDto(
    [property: JsonPropertyName("id")] int? Id,
    [property: JsonPropertyName("rule_code")] string RuleCode,
    [property: JsonPropertyName("severity")] string Severity,
    [property: JsonPropertyName("title")] string Title,
    [property: JsonPropertyName("evidence")] string Evidence,
    [property: JsonPropertyName("advisory_action")] string AdvisoryAction,
    [property: JsonPropertyName("is_advisory")] bool IsAdvisory);

public sealed record ObservationListItemDto(
    [property: JsonPropertyName("id")] int Id,
    [property: JsonPropertyName("batch_id")] int BatchId,
    [property: JsonPropertyName("udi")] int? Udi,
    [property: JsonPropertyName("product_id")] string ProductId,
    [property: JsonPropertyName("product_type")] string ProductType,
    [property: JsonPropertyName("air_temp_k")] double AirTempK,
    [property: JsonPropertyName("process_temp_k")] double ProcessTempK,
    [property: JsonPropertyName("rotational_speed_rpm")] double RotationalSpeedRpm,
    [property: JsonPropertyName("torque_nm")] double TorqueNm,
    [property: JsonPropertyName("tool_wear_min")] double ToolWearMin,
    [property: JsonPropertyName("actual_failure")] int? ActualFailure,
    [property: JsonPropertyName("created_at_utc")] string CreatedAtUtc,
    [property: JsonPropertyName("prediction_id")] int PredictionId,
    [property: JsonPropertyName("model_name")] string ModelName,
    [property: JsonPropertyName("model_version")] string ModelVersion,
    [property: JsonPropertyName("failure_probability")] double FailureProbability,
    [property: JsonPropertyName("predicted_failure")] int PredictedFailure,
    [property: JsonPropertyName("risk_tier")] string RiskTier,
    [property: JsonPropertyName("predicted_at_utc")] string PredictedAtUtc);

public sealed record ObservationListResponseDto(
    [property: JsonPropertyName("total_count")] int TotalCount,
    [property: JsonPropertyName("limit")] int Limit,
    [property: JsonPropertyName("offset")] int Offset,
    [property: JsonPropertyName("items")] IReadOnlyList<ObservationListItemDto> Items);

public sealed record DerivedFeaturesDto(
    [property: JsonPropertyName("temp_diff_k")] double TempDiffK,
    [property: JsonPropertyName("mechanical_power_w")] double MechanicalPowerW,
    [property: JsonPropertyName("overstrain_index")] double OverstrainIndex);

public sealed record ObservationDetailResponseDto(
    [property: JsonPropertyName("observation")] ObservationListItemDto Observation,
    [property: JsonPropertyName("derived_features")] DerivedFeaturesDto DerivedFeatures,
    [property: JsonPropertyName("classification_threshold")] double ClassificationThreshold,
    [property: JsonPropertyName("recommendations")] IReadOnlyList<RecommendationDto> Recommendations,
    [property: JsonPropertyName("probabilistic_disclaimer")] string ProbabilisticDisclaimer,
    [property: JsonPropertyName("advisory_disclaimer")] string AdvisoryDisclaimer);

public sealed record SensorStatRangeDto(
    [property: JsonPropertyName("min")] double Min,
    [property: JsonPropertyName("avg")] double Avg,
    [property: JsonPropertyName("max")] double Max);

public sealed record DashboardSummaryResponseDto(
    [property: JsonPropertyName("total_observations")] int TotalObservations,
    [property: JsonPropertyName("predicted_failure_count")] int PredictedFailureCount,
    [property: JsonPropertyName("high_risk_count")] int HighRiskCount,
    [property: JsonPropertyName("avg_failure_probability")] double AvgFailureProbability,
    [property: JsonPropertyName("risk_distribution")] IReadOnlyDictionary<string, int> RiskDistribution,
    [property: JsonPropertyName("product_variant_distribution")] IReadOnlyDictionary<string, int> ProductVariantDistribution,
    [property: JsonPropertyName("sensor_stats")] IReadOnlyDictionary<string, SensorStatRangeDto> SensorStats,
    [property: JsonPropertyName("model_name")] string? ModelName,
    [property: JsonPropertyName("model_version")] string? ModelVersion);

public sealed record SinglePredictRequestDto(
    [property: JsonPropertyName("product_type")] string ProductType,
    [property: JsonPropertyName("air_temp_k")] double AirTempK,
    [property: JsonPropertyName("process_temp_k")] double ProcessTempK,
    [property: JsonPropertyName("rotational_speed_rpm")] double RotationalSpeedRpm,
    [property: JsonPropertyName("torque_nm")] double TorqueNm,
    [property: JsonPropertyName("tool_wear_min")] double ToolWearMin);

public sealed record SinglePredictResponseDto(
    [property: JsonPropertyName("failure_probability")] double FailureProbability,
    [property: JsonPropertyName("predicted_failure")] int PredictedFailure,
    [property: JsonPropertyName("risk_tier")] string RiskTier,
    [property: JsonPropertyName("model_name")] string ModelName,
    [property: JsonPropertyName("model_version")] string ModelVersion,
    [property: JsonPropertyName("recommendations")] IReadOnlyList<RecommendationDto> Recommendations,
    [property: JsonPropertyName("probabilistic_disclaimer")] string ProbabilisticDisclaimer,
    [property: JsonPropertyName("advisory_disclaimer")] string AdvisoryDisclaimer);

public sealed record ReportExportRequestDto(
    [property: JsonPropertyName("format")] string Format,
    [property: JsonPropertyName("batch_id")] int? BatchId,
    [property: JsonPropertyName("product_type")] string? ProductType,
    [property: JsonPropertyName("risk_tier")] string? RiskTier);

public sealed record ReportHistoryItemDto(
    [property: JsonPropertyName("id")] int Id,
    [property: JsonPropertyName("report_format")] string ReportFormat,
    [property: JsonPropertyName("filename")] string Filename,
    [property: JsonPropertyName("observation_count")] int ObservationCount,
    [property: JsonPropertyName("model_version")] string ModelVersion,
    [property: JsonPropertyName("generated_at_utc")] string GeneratedAtUtc);

public sealed record ReportHistoryResponseDto(
    [property: JsonPropertyName("total_count")] int TotalCount,
    [property: JsonPropertyName("limit")] int Limit,
    [property: JsonPropertyName("offset")] int Offset,
    [property: JsonPropertyName("items")] IReadOnlyList<ReportHistoryItemDto> Items);

public sealed record ExportedFileDto(byte[] Content, string FileName, string ContentType);
