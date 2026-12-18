"""Observation listing, detail inspection, and dashboard summary endpoints."""

from __future__ import annotations

import math
from typing import Literal

from fastapi import APIRouter, Query, Request

from app.schemas.api_models import (
    DashboardSummaryResponse,
    DerivedFeaturesDto,
    ObservationDetailResponse,
    ObservationListItemDto,
    ObservationListResponse,
    RecommendationDto,
)
from app.state import ApiException, AppContainer

router = APIRouter(prefix="/api", tags=["observations"])


@router.get("/observations", response_model=ObservationListResponse)
def list_observations(
    request: Request,
    batch_id: int | None = Query(default=None, ge=1),
    product_type: Literal["L", "M", "H"] | None = Query(default=None),
    risk_tier: Literal["Low", "Moderate", "High", "Critical"] | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> ObservationListResponse:
    """List paginated observations with latest predictions using consistent filters."""
    container: AppContainer = request.app.state.container
    total_count, rows = container.repository.list_observations(
        batch_id=batch_id,
        product_type=product_type,
        risk_tier=risk_tier,
        limit=limit,
        offset=offset,
    )
    return ObservationListResponse(
        total_count=total_count,
        limit=limit,
        offset=offset,
        items=[ObservationListItemDto(**r) for r in rows],
    )


@router.get("/observations/{observation_id}", response_model=ObservationDetailResponse)
def get_observation_detail(request: Request, observation_id: int) -> ObservationDetailResponse:
    """Return a single observation, its prediction, and rule-based advisory recommendations."""
    container: AppContainer = request.app.state.container
    detail = container.repository.get_observation_detail(observation_id)
    if detail is None:
        raise ApiException(
            status_code=404,
            error_code="NOT_FOUND",
            message=f"Observation {observation_id} not found.",
            details={"observation_id": observation_id},
        )
    recs = detail.pop("recommendations")
    temp_diff_k = float(detail["process_temp_k"]) - float(detail["air_temp_k"])
    mechanical_power_w = (
        float(detail["torque_nm"]) * float(detail["rotational_speed_rpm"]) * (2.0 * math.pi / 60.0)
    )
    overstrain_index = float(detail["tool_wear_min"]) * float(detail["torque_nm"])
    threshold = container.predictor.selected_threshold if container.predictor else 0.2993

    return ObservationDetailResponse(
        observation=ObservationListItemDto(**detail),
        derived_features=DerivedFeaturesDto(
            temp_diff_k=round(temp_diff_k, 4),
            mechanical_power_w=round(mechanical_power_w, 2),
            overstrain_index=round(overstrain_index, 2),
        ),
        classification_threshold=threshold,
        recommendations=[RecommendationDto(**r) for r in recs],
        probabilistic_disclaimer=container.settings.probabilistic_disclaimer,
        advisory_disclaimer=container.settings.advisory_disclaimer,
    )


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    request: Request,
    batch_id: int | None = Query(default=None, ge=1),
    product_type: Literal["L", "M", "H"] | None = Query(default=None),
    risk_tier: Literal["Low", "Moderate", "High", "Critical"] | None = Query(default=None),
) -> DashboardSummaryResponse:
    """Return aggregated KPIs, risk distribution, and sensor statistics."""
    container: AppContainer = request.app.state.container
    summary = container.repository.get_dashboard_summary(
        batch_id=batch_id,
        product_type=product_type,
        risk_tier=risk_tier,
    )
    predictor = container.predictor
    return DashboardSummaryResponse(
        **summary,
        model_name=predictor.model_name if predictor else None,
        model_version=predictor.model_version if predictor else None,
    )
