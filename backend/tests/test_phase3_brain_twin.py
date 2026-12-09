"""Phase 3 3D Brain Twin GLB export & API tests."""

from fastapi.testclient import TestClient
from app.main import app


def test_brain_twin_model_and_missing_case():
    with TestClient(app) as client:
        cases = client.get("/api/cases").json()
        tt001 = next(c for c in cases if c["case_code"] == "TT-001")

        info = client.get(f"/api/brain-twin/{tt001['id']}").json()
        assert info["has_model"] is True
        assert info["case_code"] == "TT-001"
        assert info["is_synthetic"] is True
        assert info["format"] == "GLB"
        assert info["model_url"] == f"/api/brain-twin/{tt001['id']}/model"

        glb_res = client.get(info["model_url"])
        assert glb_res.status_code == 200
        assert glb_res.content[:4] == b"glTF"
        assert len(glb_res.content) > 1000

        # Create a case with no 3D model to verify missing model handling
        missing_case = client.post(
            "/api/cases",
            json={
                "case_code": "TT-NO-MODEL-TEST",
                "display_name": "Missing 3D Model Test Case",
                "primary_region": "Right Parietal",
            },
        )
        if missing_case.status_code == 201:
            mc_id = missing_case.json()["id"]
        else:
            mc_id = next(c["id"] for c in client.get("/api/cases").json() if c["case_code"] == "TT-NO-MODEL-TEST")

        missing_info = client.get(f"/api/brain-twin/{mc_id}").json()
        assert missing_info["has_model"] is False
        assert missing_info["model_url"] is None
        assert client.get(f"/api/brain-twin/{mc_id}/model").status_code == 404
