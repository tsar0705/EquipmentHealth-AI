"""Ad-hoc single-observation prediction endpoint."""

from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Request

from app.recommendations.rules import generate_recommendations
from app.schemas.api_models import (
    RecommendationDto,
    SinglePredictRequest,
    SinglePredictResponse,
)
from app.state import AppContainer

router = APIRouter(prefix="/api/predict", tags=["predictions"])


@router.post("/single", response_model=SinglePredictResponse)
def predict_single(request: Request, payload: SinglePredictRequest) -> SinglePredictResponse:
    """Evaluate failure risk and advisory recommendations for a single sensor reading."""
    container: AppContainer = request.app.state.container
    predictor = container.require_predictor()

    df = pd.DataFrame(
        [
            {
                "Type": payload.product_type,
                "Air temperature [K]": payload.air_temp_k,
                "Process temperature [K]": payload.process_temp_k,
                "Rotational speed [rpm]": payload.rotational_speed_rpm,
                "Torque [Nm]": payload.torque_nm,
                "Tool wear [min]": payload.tool_wear_min,
            }
        ]
    )
    pred = predictor.predict_dataframe(df)[0]
    recs = generate_recommendations(
        product_type=payload.product_type,
        air_temp_k=payload.air_temp_k,
        process_temp_k=payload.process_temp_k,
        rotational_speed_rpm=payload.rotational_speed_rpm,
        torque_nm=payload.torque_nm,
        tool_wear_min=payload.tool_wear_min,
        failure_probability=pred.failure_probability,
        risk_tier=pred.risk_tier,
    )
    return SinglePredictResponse(
        failure_probability=pred.failure_probability,
        predicted_failure=pred.predicted_failure,
        risk_tier=pred.risk_tier,
        model_name=predictor.model_name,
        model_version=predictor.model_version,
        recommendations=[RecommendationDto(**r) for r in recs],
        probabilistic_disclaimer=container.settings.probabilistic_disclaimer,
        advisory_disclaimer=container.settings.advisory_disclaimer,
    )
