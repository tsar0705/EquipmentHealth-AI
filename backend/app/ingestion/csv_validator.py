"""Strict CSV schema, finiteness, label, duplicate, and bounds validation."""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from typing import Any

from app.ml.features import VALID_PRODUCT_TYPES

REQUIRED_CSV_COLUMNS = [
    "Product ID",
    "Type",
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
]


class CsvSchemaError(ValueError):
    """Raised when the CSV file itself is empty, oversized, malformed, or missing headers."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


@dataclass(frozen=True)
class RowValidationError:
    """Validation failure for a single CSV data row (1-based data row index)."""

    row_number: int
    reason: str


@dataclass
class CsvValidationResult:
    """Result of validating an uploaded CSV file."""

    total_rows: int
    accepted_rows: list[dict[str, Any]]
    rejected_count: int
    validation_errors: list[RowValidationError]


def _parse_finite_float(raw: str | None, field_name: str) -> float:
    if raw is None or raw.strip() == "":
        raise ValueError(f"Missing '{field_name}'")
    try:
        val = float(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Malformed numeric value for '{field_name}': {raw!r}") from exc
    if not math.isfinite(val):
        raise ValueError(f"Non-finite value for '{field_name}': {raw!r}")
    return val


def validate_csv_bytes(
    raw_bytes: bytes,
    max_bytes: int = 20 * 1024 * 1024,
    max_rows: int = 50_000,
) -> CsvValidationResult:
    """Parse and validate CSV bytes, preserving valid rows and reporting rejected rows."""
    if not raw_bytes:
        raise CsvSchemaError("Uploaded CSV file is empty.", {"reason": "empty_file"})
    if len(raw_bytes) > max_bytes:
        raise CsvSchemaError(
            f"Uploaded CSV exceeds maximum allowed size of {max_bytes} bytes.",
            {"max_bytes": max_bytes, "actual_bytes": len(raw_bytes)},
        )

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CsvSchemaError("CSV file must be UTF-8 encoded.", {"error": str(exc)}) from exc

    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise CsvSchemaError("CSV file has no header row.", {"reason": "missing_header"})

    headers = [h.strip() if h is not None else "" for h in reader.fieldnames]
    reader.fieldnames = headers
    missing_cols = [c for c in REQUIRED_CSV_COLUMNS if c not in headers]
    if missing_cols:
        raise CsvSchemaError(
            f"CSV missing required column(s): {', '.join(missing_cols)}",
            {"missing_columns": missing_cols},
        )

    has_udi = "UDI" in headers
    has_target = "Machine failure" in headers

    accepted: list[dict[str, Any]] = []
    errors: list[RowValidationError] = []
    seen_udis: set[int] = set()
    seen_product_ids: set[str] = set()
    total_rows = 0

    for row_idx, raw_row in enumerate(reader, start=1):
        total_rows += 1
        if total_rows > max_rows:
            raise CsvSchemaError(
                f"CSV exceeds maximum allowed row limit of {max_rows}.",
                {"max_rows": max_rows},
            )

        if None in raw_row:
            errors.append(RowValidationError(row_idx, "Malformed CSV row: extra columns detected."))
            continue

        try:
            product_id = (raw_row.get("Product ID") or "").strip()
            if not product_id:
                raise ValueError("Missing 'Product ID'")
            if product_id in seen_product_ids:
                raise ValueError(f"Duplicate Product ID within import: '{product_id}'")

            udi_val: int | None = None
            if has_udi and (raw_row.get("UDI") or "").strip() != "":
                raw_udi = raw_row["UDI"].strip()
                try:
                    udi_val = int(raw_udi)
                except ValueError as exc:
                    raise ValueError(f"Malformed integer for 'UDI': {raw_udi!r}") from exc
                if udi_val < 1:
                    raise ValueError(f"'UDI' must be >= 1, got {udi_val}")
                if udi_val in seen_udis:
                    raise ValueError(f"Duplicate UDI within import: {udi_val}")

            product_type = (raw_row.get("Type") or "").strip()
            if product_type not in VALID_PRODUCT_TYPES:
                raise ValueError(
                    f"Invalid product quality variant 'Type': {product_type!r}. "
                    f"Expected one of {list(VALID_PRODUCT_TYPES)}."
                )

            air_temp = _parse_finite_float(raw_row.get("Air temperature [K]"), "Air temperature [K]")
            process_temp = _parse_finite_float(raw_row.get("Process temperature [K]"), "Process temperature [K]")
            rot_speed = _parse_finite_float(raw_row.get("Rotational speed [rpm]"), "Rotational speed [rpm]")
            torque = _parse_finite_float(raw_row.get("Torque [Nm]"), "Torque [Nm]")
            tool_wear = _parse_finite_float(raw_row.get("Tool wear [min]"), "Tool wear [min]")

            if air_temp <= 0:
                raise ValueError(f"Air temperature [K] must be > 0, got {air_temp}")
            if process_temp <= 0:
                raise ValueError(f"Process temperature [K] must be > 0, got {process_temp}")
            if rot_speed <= 0:
                raise ValueError(f"Rotational speed [rpm] must be > 0, got {rot_speed}")
            if torque < 0:
                raise ValueError(f"Torque [Nm] must be >= 0, got {torque}")
            if tool_wear < 0:
                raise ValueError(f"Tool wear [min] must be >= 0, got {tool_wear}")

            actual_failure: int | None = None
            if has_target and (raw_row.get("Machine failure") or "").strip() != "":
                raw_target = raw_row["Machine failure"].strip()
                if raw_target not in ("0", "1"):
                    raise ValueError(
                        f"Invalid optional 'Machine failure' label: {raw_target!r}. Expected '0' or '1'."
                    )
                actual_failure = int(raw_target)

            # Register seen IDs only after row passes all checks
            seen_product_ids.add(product_id)
            if udi_val is not None:
                seen_udis.add(udi_val)

            accepted.append(
                {
                    "udi": udi_val,
                    "product_id": product_id,
                    "product_type": product_type,
                    "air_temp_k": air_temp,
                    "process_temp_k": process_temp,
                    "rotational_speed_rpm": rot_speed,
                    "torque_nm": torque,
                    "tool_wear_min": tool_wear,
                    "actual_failure": actual_failure,
                }
            )
        except ValueError as exc:
            errors.append(RowValidationError(row_idx, str(exc)))

    if total_rows == 0:
        raise CsvSchemaError("CSV file contains headers but zero data rows.", {"reason": "no_data_rows"})

    return CsvValidationResult(
        total_rows=total_rows,
        accepted_rows=accepted,
        rejected_count=len(errors),
        validation_errors=errors,
    )
