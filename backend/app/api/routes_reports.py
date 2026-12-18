"""CSV/PDF report export and local report history endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response

from app.reporting.exporter import export_observations_csv, export_observations_pdf
from app.schemas.api_models import (
    ReportExportRequest,
    ReportHistoryItemDto,
    ReportHistoryResponse,
)
from app.state import AppContainer

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.post("/export")
def export_report(request: Request, payload: ReportExportRequest) -> Response:
    """Export filtered assessments to CSV or PDF and log in report_history."""
    container: AppContainer = request.app.state.container
    rows = container.repository.list_all_for_export(
        batch_id=payload.batch_id,
        product_type=payload.product_type,
        risk_tier=payload.risk_tier,
    )

    predictor = container.predictor
    model_name = predictor.model_name if predictor else "Unavailable"
    model_version = predictor.model_version if predictor else "0.0.0"

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    ext = payload.format.lower()
    filename = f"equipment_health_report_{stamp}.{ext}"

    if payload.format == "CSV":
        content = export_observations_csv(rows)
        media_type = "text/csv; charset=utf-8"
    else:
        filters_summary = (
            f"batch_id={payload.batch_id or 'All'}, "
            f"product_type={payload.product_type or 'All'}, "
            f"risk_tier={payload.risk_tier or 'All'}"
        )
        content = export_observations_pdf(
            rows=rows,
            model_name=model_name,
            model_version=model_version,
            filters_summary=filters_summary,
        )
        media_type = "application/pdf"

    container.repository.record_report_history(
        report_format=payload.format,
        filename=filename,
        observation_count=len(rows),
        model_version=model_version,
    )

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/history", response_model=ReportHistoryResponse)
def get_report_history(
    request: Request,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> ReportHistoryResponse:
    """List locally generated report exports."""
    container: AppContainer = request.app.state.container
    total_count, rows = container.repository.list_report_history(limit=limit, offset=offset)
    return ReportHistoryResponse(
        total_count=total_count,
        limit=limit,
        offset=offset,
        items=[ReportHistoryItemDto(**r) for r in rows],
    )
