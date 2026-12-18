"""CSV and ReportLab PDF export service for equipment health assessments."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import settings

CSV_EXPORT_COLUMNS = [
    "id",
    "batch_id",
    "udi",
    "product_id",
    "product_type",
    "air_temp_k",
    "process_temp_k",
    "rotational_speed_rpm",
    "torque_nm",
    "tool_wear_min",
    "actual_failure",
    "model_name",
    "model_version",
    "failure_probability",
    "predicted_failure",
    "risk_tier",
    "predicted_at_utc",
]


def export_observations_csv(rows: list[dict[str, Any]]) -> bytes:
    """Serialize filtered observations and predictions to UTF-8 CSV bytes."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_EXPORT_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buf.getvalue().encode("utf-8")


def export_observations_pdf(
    rows: list[dict[str, Any]],
    model_name: str,
    model_version: str,
    filters_summary: str,
    max_table_rows: int = 200,
) -> bytes:
    """Generate a structured PDF assessment report with attribution and disclaimers."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(letter),
        leftMargin=28,
        rightMargin=28,
        topMargin=28,
        bottomMargin=28,
    )
    styles = getSampleStyleSheet()
    elements: list[Any] = []

    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    elements.append(Paragraph("EquipmentHealth AI – Equipment Health Assessment Report", styles["Title"]))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(f"<b>Generated:</b> {generated_utc} | <b>Filters:</b> {filters_summary}", styles["Normal"]))
    elements.append(Paragraph(f"<b>Model:</b> {model_name} (v{model_version}) | <b>Observations Exported:</b> {len(rows)}", styles["Normal"]))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(f"<b>Dataset Attribution:</b> {settings.dataset_attribution}", styles["BodyText"]))
    elements.append(Paragraph(f"<b>Probabilistic Risk Notice:</b> {settings.probabilistic_disclaimer}", styles["BodyText"]))
    elements.append(Paragraph(f"<b>Advisory Limitation:</b> {settings.advisory_disclaimer}", styles["BodyText"]))
    elements.append(Spacer(1, 12))

    # Summary KPIs
    high_crit = sum(1 for r in rows if r["risk_tier"] in ("High", "Critical"))
    pred_fail = sum(1 for r in rows if int(r["predicted_failure"]) == 1)
    avg_prob = (sum(float(r["failure_probability"]) for r in rows) / len(rows)) if rows else 0.0
    elements.append(
        Paragraph(
            f"<b>Summary:</b> Total={len(rows)} | Predicted Failures={pred_fail} | "
            f"High/Critical Risk={high_crit} | Avg Failure Probability={avg_prob:.4f}",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 10))

    display_rows = rows[:max_table_rows]
    table_data = [
        [
            "Obs ID",
            "Product ID",
            "Variant",
            "Air T (K)",
            "Proc T (K)",
            "Speed (rpm)",
            "Torque (Nm)",
            "Wear (min)",
            "Prob",
            "Pred",
            "Risk Tier",
        ]
    ]
    for r in display_rows:
        table_data.append(
            [
                str(r["id"]),
                str(r["product_id"]),
                str(r["product_type"]),
                f"{float(r['air_temp_k']):.1f}",
                f"{float(r['process_temp_k']):.1f}",
                f"{float(r['rotational_speed_rpm']):.0f}",
                f"{float(r['torque_nm']):.1f}",
                f"{float(r['tool_wear_min']):.0f}",
                f"{float(r['failure_probability']):.4f}",
                str(r["predicted_failure"]),
                str(r["risk_tier"]),
            ]
        )

    table = Table(table_data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    elements.append(table)

    if len(rows) > max_table_rows:
        elements.append(Spacer(1, 8))
        elements.append(
            Paragraph(
                f"<i>Note: PDF table displays the first {max_table_rows} of {len(rows)} matching observations. Export CSV for the complete dataset.</i>",
                styles["BodyText"],
            )
        )

    doc.build(elements)
    return buf.getvalue()
