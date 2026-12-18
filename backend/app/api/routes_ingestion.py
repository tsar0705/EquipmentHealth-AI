"""CSV ingestion endpoint with strict validation, vectorized inference, and atomic persistence."""

from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, File, Request, UploadFile

from app.ingestion.csv_validator import CsvSchemaError, validate_csv_bytes
from app.recommendations.rules import generate_recommendations
from app.schemas.api_models import IngestCsvResponse, RowValidationErrorDto
from app.state import ApiException, AppContainer

router = APIRouter(prefix="/api/ingest", tags=["ingestion"])


@router.post("/csv", response_model=IngestCsvResponse)
async def ingest_csv(request: Request, file: UploadFile = File(...)) -> IngestCsvResponse:
    """Validate an uploaded AI4I-compatible CSV, run batch inference, and persist atomically."""
    container: AppContainer = request.app.state.container
    predictor = container.require_predictor()

    raw_bytes = await file.read()
    try:
        validation = validate_csv_bytes(
            raw_bytes,
            max_bytes=container.settings.max_csv_bytes,
            max_rows=container.settings.max_csv_rows,
        )
    except CsvSchemaError as exc:
        raise ApiException(
            status_code=422,
            error_code="VALIDATION_ERROR",
            message=exc.message,
            details=exc.details,
        ) from exc

    if not validation.accepted_rows:
        raise ApiException(
            status_code=422,
            error_code="VALIDATION_ERROR",
            message="No valid rows found in uploaded CSV.",
            details={
                "total_rows": validation.total_rows,
                "rejected_rows": validation.rejected_count,
                "validation_errors": [
                    {"row_number": e.row_number, "reason": e.reason}
                    for e in validation.validation_errors[:50]
                ],
            },
        )

    # Build DataFrame strictly with allowed ML features for vectorized inference
    ml_df = pd.DataFrame(
        [
            {
                "Type": r["product_type"],
                "Air temperature [K]": r["air_temp_k"],
                "Process temperature [K]": r["process_temp_k"],
                "Rotational speed [rpm]": r["rotational_speed_rpm"],
                "Torque [Nm]": r["torque_nm"],
                "Tool wear [min]": r["tool_wear_min"],
            }
            for r in validation.accepted_rows
        ]
    )
    preds = predictor.predict_dataframe(ml_df)

    pred_dicts: list[dict] = []
    recs_per_row: list[list[dict]] = []
    for row, pred in zip(validation.accepted_rows, preds, strict=True):
        pred_dicts.append(
            {
                "model_name": predictor.model_name,
                "model_version": predictor.model_version,
                "failure_probability": pred.failure_probability,
                "predicted_failure": pred.predicted_failure,
                "risk_tier": pred.risk_tier,
            }
        )
        recs_per_row.append(
            generate_recommendations(
                product_type=row["product_type"],
                air_temp_k=row["air_temp_k"],
                process_temp_k=row["process_temp_k"],
                rotational_speed_rpm=row["rotational_speed_rpm"],
                torque_nm=row["torque_nm"],
                tool_wear_min=row["tool_wear_min"],
                failure_probability=pred.failure_probability,
                risk_tier=pred.risk_tier,
            )
        )

    batch_id = container.repository.save_batch_with_predictions(
        filename=file.filename or "upload.csv",
        total_rows=validation.total_rows,
        accepted_rows=validation.accepted_rows,
        rejected_count=validation.rejected_count,
        predictions=pred_dicts,
        recommendations_per_row=recs_per_row,
    )

    return IngestCsvResponse(
        batch_id=batch_id,
        filename=file.filename or "upload.csv",
        total_rows=validation.total_rows,
        accepted_rows=len(validation.accepted_rows),
        rejected_rows=validation.rejected_count,
        validation_errors=[
            RowValidationErrorDto(row_number=e.row_number, reason=e.reason)
            for e in validation.validation_errors
        ],
    )
