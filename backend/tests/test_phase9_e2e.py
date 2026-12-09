"""Phase 9 End-to-End Integration Test for the TT-001 Full Demonstration Scenario."""

import base64
from fastapi.testclient import TestClient
from app.main import app

SAMPLE_EDIT_PNG_B64 = base64.b64encode(
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00"
    b"\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
).decode("ascii")


def test_full_tt001_end_to_end_workflow():
    with TestClient(app) as client:
        # 1. Open TT-001 demonstration case
        cases = client.get("/api/cases").json()
        tt001 = next(c for c in cases if c["case_code"] == "TT-001")
        detail = client.get(f"/api/cases/{tt001['id']}").json()
        assert detail["is_synthetic"] is True
        mri_study = next(s for s in detail["studies"] if s["modality"] == "MRI")

        # 2. Load preoperative MRI & 3. Run MRI segmentation
        assert client.get(f"/api/mri/studies/{mri_study['id']}/metadata").json()["data_available"] is True
        mri_seg = client.post(f"/api/mri/studies/{mri_study['id']}/segment")
        assert mri_seg.status_code == 200
        mri_seg_id = mri_seg.json()["segmentation_id"]

        # 4. View 3D brain twin
        twin_info = client.get(f"/api/brain-twin/{tt001['id']}").json()
        assert twin_info["has_model"] is True
        glb_res = client.get(twin_info["model_url"])
        assert glb_res.status_code == 200
        assert glb_res.content[:4] == b"glTF"

        # 5-9. Enter intraoperative mode, start simulated iUS, process frames, get boundary & measurements
        with client.websocket_connect("/api/ws/ultrasound") as ws:
            ws.receive_json()  # status
            f0 = ws.receive_json()
            assert f0["type"] == "frame_update"
            assert f0["expert_annotation"]["available"] is True
            assert "assessment" in f0
            ws.send_json({"action": "start", "speed": 1.0, "run_ai": True})
            ws.receive_json()  # playback_state
            ws.send_json({"action": "step", "delta": 1, "run_ai": True})
            f1 = ws.receive_json()
            assert f1["frame_index"] == 1
            assert "contour_png_base64" in f1
            ws.receive_json()  # playback_state

        # Verify image-based measurements & temporal comparison
        assess_res = client.get("/api/assessment/frames").json()
        assert assess_res["latest"] is not None
        assert assess_res["latest"]["volume_cm3"] is None
        assert assess_res["temporal_comparison"]["frame_count"] >= 2

        # 10-12. Flag, Edit (preserving original AI), and Accept clinician decisions
        assert client.post(
            "/api/review",
            json={
                "segmentation_id": mri_seg_id,
                "decision": "flag",
                "reviewer_name": "E2E Clinician",
                "original_ai_summary": "MONAI 3D U-Net demo",
                "clinician_notes": "Flagged uncertain boundary",
                "spatial_mapping_approved": False,
            },
        ).status_code == 201

        assert client.post(
            "/api/review",
            json={
                "segmentation_id": mri_seg_id,
                "decision": "edit",
                "reviewer_name": "E2E Clinician",
                "original_ai_summary": "MONAI 3D U-Net demo",
                "clinician_edits_summary": "Refined margin",
                "edited_mask_base64": SAMPLE_EDIT_PNG_B64,
                "clinician_notes": "Saved adjusted mask",
                "spatial_mapping_approved": False,
            },
        ).status_code == 201

        assert client.post(
            "/api/review",
            json={
                "segmentation_id": mri_seg_id,
                "decision": "accept",
                "reviewer_name": "E2E Clinician",
                "original_ai_summary": "MONAI 3D U-Net demo",
                "clinician_notes": "Approved assessment",
                "spatial_mapping_approved": False,
            },
        ).status_code == 201

        # 13. Compare MRI and ultrasound
        comp = client.get(f"/api/comparison/{tt001['id']}").json()
        assert comp["mri"] is not None
        assert comp["ultrasound"] is not None
        assert comp["registration"]["spatial_correspondence_established"] is False
        assert comp["twin_3d_update_permitted"] is False

        # 14. Inspect surgical timeline
        timeline = client.get(f"/api/timeline?case_id={tt001['id']}").json()
        event_types = {e["event_type"] for e in timeline}
        for expected in (
            "case_created",
            "mri_loaded",
            "ai_run",
            "3d_model_loaded",
            "ultrasound_input_started",
            "prediction_reviewed",
            "segmentation_edited",
            "assessment_approved",
        ):
            assert expected in event_types, f"Missing timeline event type: {expected}"
