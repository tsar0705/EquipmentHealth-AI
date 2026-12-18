"""Application state container managing SQLite repository and trusted ML model."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import HTTPException

from app.config import Settings
from app.db.database import init_db
from app.db.repository import EquipmentRepository
from app.ml.predictor import ModelArtifactError, ModelPredictor

logger = logging.getLogger(__name__)


class ApiException(HTTPException):
    """HTTPException carrying a uniform error_code and details payload."""

    def __init__(
        self,
        status_code: int,
        error_code: str,
        message: str,
        details: dict | None = None,
    ) -> None:
        super().__init__(
            status_code=status_code,
            detail={"error_code": error_code, "message": message, "details": details or {}},
        )


class AppContainer:
    """Holds initialized repository and optional loaded ModelPredictor."""

    def __init__(self, app_settings: Settings) -> None:
        self.settings = app_settings
        self.repository = EquipmentRepository(app_settings.database_path)
        self.predictor: ModelPredictor | None = None
        self.model_error: str | None = None

    def startup(self) -> None:
        """Initialize SQLite schema and load trusted local model bundle without retraining."""
        init_db(self.settings.database_path)
        self.load_model()

    def load_model(self) -> None:
        """Load and validate trusted local model bundle and metadata."""
        try:
            predictor = ModelPredictor.load(self.settings.model_path)
            if self.settings.metadata_path.is_file():
                meta = json.loads(self.settings.metadata_path.read_text(encoding="utf-8"))
                if meta.get("model_version") != predictor.model_version:
                    raise ModelArtifactError(
                        f"Metadata version {meta.get('model_version')} != bundle version {predictor.model_version}"
                    )
            self.predictor = predictor
            self.model_error = None
            logger.info(
                "Loaded trusted model artifact: %s v%s",
                predictor.model_name,
                predictor.model_version,
            )
        except ModelArtifactError as exc:
            self.predictor = None
            self.model_error = str(exc)
            logger.warning("Model artifact unavailable at startup: %s", exc)
        except Exception as exc:
            self.predictor = None
            self.model_error = f"Unexpected model validation error: {exc}"
            logger.error("Failed validating model metadata: %s", exc)

    def require_predictor(self) -> ModelPredictor:
        """Return loaded predictor or raise structured 503 MODEL_NOT_LOADED."""
        if self.predictor is None:
            raise ApiException(
                status_code=503,
                error_code="MODEL_NOT_LOADED",
                message="ML model artifact is not loaded. Train or provide a valid local model bundle.",
                details={"reason": self.model_error or "Model not loaded"},
            )
        return self.predictor
