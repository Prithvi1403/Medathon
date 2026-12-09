"""Phase 1 foundation tests for TumorTwin 4D FastAPI backend."""

from fastapi.testclient import TestClient
from app.main import app


def test_health_and_routers():
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "ok"
        assert data["database"] == "connected"

        for endpoint in [
            "/api/cases",
            "/api/imaging/studies",
            "/api/mri/studies",
            "/api/ultrasound/studies",
            "/api/ultrasound/adapters",
            "/api/ai/models",
            "/api/assessment",
            "/api/review",
            "/api/timeline",
        ]:
            r = client.get(endpoint)
            assert r.status_code == 200, f"Endpoint {endpoint} failed: {r.text}"
