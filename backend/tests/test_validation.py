"""Tests for CSV schema, finiteness, label, duplicate, and physical bounds validation."""

from __future__ import annotations

import pytest

from app.ingestion.csv_validator import CsvSchemaError, validate_csv_bytes

VALID_HEADER = (
    "UDI,Product ID,Type,Air temperature [K],Process temperature [K],"
    "Rotational speed [rpm],Torque [Nm],Tool wear [min],Machine failure\n"
)


def test_valid_csv_passes_with_zero_rejections() -> None:
    csv_text = (
        VALID_HEADER
        + "1,L47181,L,298.1,308.6,1551,42.8,0,0\n"
        + "2,M14860,M,298.2,308.7,1408,46.3,3,0\n"
    )
    res = validate_csv_bytes(csv_text.encode("utf-8"))
    assert res.total_rows == 2
    assert len(res.accepted_rows) == 2
    assert res.rejected_count == 0


def test_empty_csv_and_missing_headers_raise_schema_error() -> None:
    with pytest.raises(CsvSchemaError, match="empty"):
        validate_csv_bytes(b"")

    with pytest.raises(CsvSchemaError, match="missing required column"):
        validate_csv_bytes(b"UDI,Type\n1,L\n")

    with pytest.raises(CsvSchemaError, match="zero data rows"):
        validate_csv_bytes(VALID_HEADER.encode("utf-8"))


def test_size_and_row_limits_enforced() -> None:
    csv_bytes = (VALID_HEADER + "1,L1,L,300,310,1500,40,10,0\n").encode("utf-8")
    with pytest.raises(CsvSchemaError, match="maximum allowed size"):
        validate_csv_bytes(csv_bytes, max_bytes=10)

    with pytest.raises(CsvSchemaError, match="maximum allowed row limit"):
        validate_csv_bytes(
            (VALID_HEADER + "1,L1,L,300,310,1500,40,10,0\n2,L2,L,300,310,1500,40,10,0\n").encode("utf-8"),
            max_rows=1,
        )


def test_partial_import_preserves_valid_rows_and_reports_rejections() -> None:
    csv_text = (
        VALID_HEADER
        + "1,L1,L,298.1,308.6,1551,42.8,0,0\n"
        + "2,L2,X,298.1,308.6,1551,42.8,0,0\n"          # invalid Type
        + "3,L3,M,nan,308.6,1551,42.8,0,0\n"            # NaN
        + "4,L4,H,298.1,inf,1551,42.8,0,0\n"            # +inf
        + "5,L5,L,298.1,308.6,0,42.8,0,0\n"             # speed <= 0
        + "6,L6,L,298.1,308.6,1551,-5.0,0,0\n"          # negative torque
        + "7,L7,L,298.1,308.6,1551,42.8,10,2\n"         # invalid Machine failure label
        + "1,L8,L,298.1,308.6,1551,42.8,10,0\n"         # duplicate UDI
        + "9,L1,L,298.1,308.6,1551,42.8,10,0\n"         # duplicate Product ID
        + "10,H10,H,299.0,309.0,1500,40.0,20,1\n"       # valid
    )
    res = validate_csv_bytes(csv_text.encode("utf-8"))
    assert res.total_rows == 10
    assert len(res.accepted_rows) == 2
    assert res.rejected_count == 8
    assert [e.row_number for e in res.validation_errors] == [2, 3, 4, 5, 6, 7, 8, 9]
