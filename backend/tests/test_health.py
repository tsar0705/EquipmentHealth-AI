"""Phase 1 smoke tests for the FastAPI health endpoint."""

from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_returns_structured_status() -> None:
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "EquipmentHealth AI Backend"
    assert payload["status"] in ("ok", "degraded")
    assert isinstance(payload["model_loaded"], bool)
    assert "UCI AI4I 2020" in payload["dataset_attribution"]
