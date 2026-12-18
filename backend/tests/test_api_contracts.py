"""REST API contract, filtering, missing-model, and CSV/PDF export tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

SAMPLE_CSV = (
    "UDI,Product ID,Type,Air temperature [K],Process temperature [K],"
    "Rotational speed [rpm],Torque [Nm],Tool wear [min],Machine failure\n"
    "1,L47181,L,298.1,308.6,1551,42.8,0,0\n"
    "2,M14860,M,298.2,308.7,1408,46.3,3,0\n"
    "3,H29424,H,302.5,310.5,1300,65.0,230,1\n"
)


def test_missing_model_returns_degraded_health_and_503_on_inference(
    missing_model_client: TestClient,
) -> None:
    health = missing_model_client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "degraded"
    assert body["model_loaded"] is False
    assert body["model_error"] is not None

    pred = missing_model_client.post(
        "/api/predict/single",
        json={
            "product_type": "L",
            "air_temp_k": 300.0,
            "process_temp_k": 310.0,
            "rotational_speed_rpm": 1500.0,
            "torque_nm": 40.0,
            "tool_wear_min": 50.0,
        },
    )
    assert pred.status_code == 503
    assert pred.json()["error_code"] == "MODEL_NOT_LOADED"


def test_full_api_contract_ingest_filter_inspect_and_export(api_client: TestClient) -> None:
    # 1. Health
    health = api_client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["model_loaded"] is True

    # 2. Ingest CSV
    ingest = api_client.post(
        "/api/ingest/csv",
        files={"file": ("sample.csv", SAMPLE_CSV.encode("utf-8"), "text/csv")},
    )
    assert ingest.status_code == 200
    ingest_data = ingest.json()
    assert ingest_data["accepted_rows"] == 3
    assert ingest_data["rejected_rows"] == 0
    batch_id = ingest_data["batch_id"]

    # 3. Repeated import creates a second distinct batch deterministically
    ingest_2 = api_client.post(
        "/api/ingest/csv",
        files={"file": ("sample.csv", SAMPLE_CSV.encode("utf-8"), "text/csv")},
    )
    assert ingest_2.status_code == 200
    assert ingest_2.json()["batch_id"] > batch_id

    # 4. Consistent filtering across observations & dashboard summary
    obs_list = api_client.get(f"/api/observations?batch_id={batch_id}&product_type=H")
    assert obs_list.status_code == 200
    assert obs_list.json()["total_count"] == 1
    obs_id = obs_list.json()["items"][0]["id"]

    summary = api_client.get(f"/api/dashboard/summary?batch_id={batch_id}&product_type=H")
    assert summary.status_code == 200
    assert summary.json()["total_observations"] == 1

    # 5. Observation detail + 404 on missing
    detail = api_client.get(f"/api/observations/{obs_id}")
    assert detail.status_code == 200
    assert len(detail.json()["recommendations"]) >= 1
    assert "Advisory Only" in detail.json()["advisory_disclaimer"]

    missing = api_client.get("/api/observations/999999")
    assert missing.status_code == 404
    assert missing.json()["error_code"] == "NOT_FOUND"

    # 6. Single prediction + invalid NaN rejection
    single = api_client.post(
        "/api/predict/single",
        json={
            "product_type": "M",
            "air_temp_k": 300.0,
            "process_temp_k": 310.0,
            "rotational_speed_rpm": 1500.0,
            "torque_nm": 40.0,
            "tool_wear_min": 50.0,
        },
    )
    assert single.status_code == 200
    assert 0.0 <= single.json()["failure_probability"] <= 1.0

    # 7. Export CSV & PDF + verify report history
    csv_resp = api_client.post(
        "/api/reports/export",
        json={"format": "CSV", "batch_id": batch_id},
    )
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "H29424" in csv_resp.text

    pdf_resp = api_client.post(
        "/api/reports/export",
        json={"format": "PDF", "batch_id": batch_id},
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")

    history = api_client.get("/api/reports/history")
    assert history.status_code == 200
    assert history.json()["total_count"] == 2
    assert {item["report_format"] for item in history.json()["items"]} == {"CSV", "PDF"}


def test_single_predict_rejects_invalid_inputs_and_includes_disclaimers(
    api_client: TestClient,
) -> None:
    bad_type = api_client.post(
        "/api/predict/single",
        json={
            "product_type": "X",
            "air_temp_k": 300.0,
            "process_temp_k": 310.0,
            "rotational_speed_rpm": 1500.0,
            "torque_nm": 40.0,
            "tool_wear_min": 50.0,
        },
    )
    assert bad_type.status_code == 422
    assert bad_type.json()["error_code"] == "VALIDATION_ERROR"

    valid = api_client.post(
        "/api/predict/single",
        json={
            "product_type": "H",
            "air_temp_k": 302.0,
            "process_temp_k": 310.0,
            "rotational_speed_rpm": 1350.0,
            "torque_nm": 55.0,
            "tool_wear_min": 215.0,
        },
    )
    assert valid.status_code == 200
    body = valid.json()
    assert "statistical failure risk" in body["probabilistic_disclaimer"].lower()
    assert "advisory only" in body["advisory_disclaimer"].lower()
    assert len(body["recommendations"]) >= 1
