"""Pydantic request and response schemas for EquipmentHealth AI REST API."""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    model_loaded: bool
    model_name: str | None = None
    model_version: str | None = None
    model_error: str | None = None
    dataset_attribution: str


class RowValidationErrorDto(BaseModel):
    row_number: int
    reason: str


class IngestCsvResponse(BaseModel):
    batch_id: int
    filename: str
    total_rows: int
    accepted_rows: int
    rejected_rows: int
    validation_errors: list[RowValidationErrorDto]


class RecommendationDto(BaseModel):
    id: int | None = None
    rule_code: str
    severity: Literal["Info", "Advisory", "Warning", "Critical"]
    title: str
    evidence: str
    advisory_action: str
    is_advisory: bool = True


class ObservationListItemDto(BaseModel):
    id: int
    batch_id: int
    udi: int | None
    product_id: str
    product_type: Literal["L", "M", "H"]
    air_temp_k: float
    process_temp_k: float
    rotational_speed_rpm: float
    torque_nm: float
    tool_wear_min: float
    actual_failure: int | None
    created_at_utc: str
    prediction_id: int
    model_name: str
    model_version: str
    failure_probability: float
    predicted_failure: int
    risk_tier: Literal["Low", "Moderate", "High", "Critical"]
    predicted_at_utc: str


class ObservationListResponse(BaseModel):
    total_count: int
    limit: int
    offset: int
    items: list[ObservationListItemDto]


class DerivedFeaturesDto(BaseModel):
    temp_diff_k: float
    mechanical_power_w: float
    overstrain_index: float


class ObservationDetailResponse(BaseModel):
    observation: ObservationListItemDto
    derived_features: DerivedFeaturesDto
    classification_threshold: float
    recommendations: list[RecommendationDto]
    probabilistic_disclaimer: str
    advisory_disclaimer: str


class SensorStatRangeDto(BaseModel):
    min: float
    avg: float
    max: float


class DashboardSummaryResponse(BaseModel):
    total_observations: int
    predicted_failure_count: int
    high_risk_count: int
    avg_failure_probability: float
    risk_distribution: dict[str, int]
    product_variant_distribution: dict[str, int]
    sensor_stats: dict[str, SensorStatRangeDto]
    model_name: str | None = None
    model_version: str | None = None


class SinglePredictRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "product_type": "L",
                "air_temp_k": 298.1,
                "process_temp_k": 308.6,
                "rotational_speed_rpm": 1551.0,
                "torque_nm": 42.8,
                "tool_wear_min": 108.0,
            }
        }
    )

    product_type: Literal["L", "M", "H"]
    air_temp_k: float = Field(gt=0)
    process_temp_k: float = Field(gt=0)
    rotational_speed_rpm: float = Field(gt=0)
    torque_nm: float = Field(ge=0)
    tool_wear_min: float = Field(ge=0)

    @field_validator(
        "air_temp_k",
        "process_temp_k",
        "rotational_speed_rpm",
        "torque_nm",
        "tool_wear_min",
    )
    @classmethod
    def ensure_finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Sensor reading must be a finite number (not NaN or Infinity).")
        return value


class SinglePredictResponse(BaseModel):
    failure_probability: float
    predicted_failure: int
    risk_tier: Literal["Low", "Moderate", "High", "Critical"]
    model_name: str
    model_version: str
    recommendations: list[RecommendationDto]
    probabilistic_disclaimer: str
    advisory_disclaimer: str


class ReportExportRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "format": "PDF",
                "batch_id": None,
                "product_type": None,
                "risk_tier": None,
            }
        }
    )

    format: Literal["CSV", "PDF"]
    batch_id: int | None = Field(default=None, ge=1)
    product_type: Literal["L", "M", "H"] | None = None
    risk_tier: Literal["Low", "Moderate", "High", "Critical"] | None = None


class ReportHistoryItemDto(BaseModel):
    id: int
    report_format: Literal["CSV", "PDF"]
    filename: str
    observation_count: int
    model_version: str
    generated_at_utc: str


class ReportHistoryResponse(BaseModel):
    total_count: int
    limit: int
    offset: int
    items: list[ReportHistoryItemDto]
