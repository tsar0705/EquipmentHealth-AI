"""Health check endpoint for EquipmentHealth AI."""

from fastapi import APIRouter, Request

from app.schemas.api_models import HealthResponse
from app.state import AppContainer

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def get_health(request: Request) -> HealthResponse:
    """Return separate backend availability and ML model readiness indicators."""
    container: AppContainer = request.app.state.container
    predictor = container.predictor
    return HealthResponse(
        status="ok" if predictor is not None else "degraded",
        service=container.settings.app_name,
        version=container.settings.app_version,
        model_loaded=predictor is not None,
        model_name=predictor.model_name if predictor else None,
        model_version=predictor.model_version if predictor else None,
        model_error=container.model_error,
        dataset_attribution=container.settings.dataset_attribution,
    )
