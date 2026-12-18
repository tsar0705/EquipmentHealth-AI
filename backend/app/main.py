"""FastAPI application entrypoint bound strictly to localhost."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.routes_health import router as health_router
from app.api.routes_ingestion import router as ingestion_router
from app.api.routes_observations import router as observations_router
from app.api.routes_predictions import router as predictions_router
from app.api.routes_reports import router as reports_router
from app.config import Settings, settings
from app.logging_config import configure_logging
from app.state import ApiException, AppContainer

configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Construct the FastAPI app with initialized container and uniform error handlers."""
    active_settings = custom_settings or settings
    container = AppContainer(active_settings)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        container.startup()
        application.state.container = container
        yield

    application = FastAPI(
        title=active_settings.app_name,
        version=active_settings.app_version,
        description="Local predictive maintenance API for EquipmentHealth AI (127.0.0.1 only).",
        lifespan=lifespan,
    )
    application.state.container = container

    application.include_router(health_router)
    application.include_router(ingestion_router)
    application.include_router(observations_router)
    application.include_router(predictions_router)
    application.include_router(reports_router)

    @application.exception_handler(ApiException)
    async def api_exception_handler(_: Request, exc: ApiException) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.detail)

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error_code": "VALIDATION_ERROR",
                "message": "Request validation failed.",
                "details": {"errors": exc.errors()},
            },
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected internal error occurred.",
                "details": {},
            },
        )

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
    )
