"""Phase 8 Clinician Review, Audit History, and SimpleITK Registration tests."""

import base64
from pathlib import Path
from fastapi.testclient import TestClient

from app.imaging.registration import (
    assess_mri_us_spatial_correspondence,
    register_3d_volumes_sitk,
)
from app.main import app

SAMPLE_1PX_PNG_B64 = base64.b64encode(
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00"
    b"\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
).decode("ascii")


def test_review_accept_edit_reject_and_audit_history():
    with TestClient(app) as client:
        segs = client.get("/api/review/segmentations").json()
        assert len(segs) >= 1
        target = segs[0]

        # Accept
        r_acc = client.post(
            "/api/review",
            json={
                "segmentation_id": target["segmentation_id"],
                "decision": "accept",
                "reviewer_name": "Dr. Test",
                "original_ai_summary": "AI v0.2",
                "clinician_notes": "Accepted for demo audit",
                "spatial_mapping_approved": False,
            },
        )
        assert r_acc.status_code == 201
        assert r_acc.json()["review_status"] == "accepted"

        # Edit (preserves original AI, saves clinician-adjusted mask separately)
        r_edit = client.post(
            "/api/review",
            json={
                "segmentation_id": target["segmentation_id"],
                "decision": "edit",
                "reviewer_name": "Dr. Test",
                "original_ai_summary": "AI v0.2",
                "clinician_edits_summary": "Adjusted boundary",
                "edited_mask_base64": SAMPLE_1PX_PNG_B64,
                "clinician_notes": "Edited mask",
                "spatial_mapping_approved": False,
            },
        )
        assert r_edit.status_code == 201
        edit_data = r_edit.json()
        assert edit_data["review_status"] == "edited_by_clinician"
        assert edit_data["clinician_adjusted_mask_path"] is not None
        assert Path(edit_data["clinician_adjusted_mask_path"]).exists()

        # Reject
        r_rej = client.post(
            "/api/review",
            json={
                "segmentation_id": target["segmentation_id"],
                "decision": "reject",
                "reviewer_name": "Dr. Test",
                "original_ai_summary": "AI v0.2",
                "clinician_notes": "Rejected false positive",
                "spatial_mapping_approved": False,
            },
        )
        assert r_rej.status_code == 201
        assert r_rej.json()["review_status"] == "rejected"

        # Audit history preserves all 3
        history = client.get("/api/review").json()
        assert len(history) >= 3


def test_registration_failure_missing_spatial_and_comparison_case_switching(tmp_path):
    # Missing file registration failure
    fail = register_3d_volumes_sitk(tmp_path / "missing1.nii.gz", tmp_path / "missing2.nii.gz")
    assert fail["status"] == "registration_failed"
    assert fail["spatial_correspondence_established"] is False

    # Missing 3D ultrasound pose
    no_pose = assess_mri_us_spatial_correspondence(has_3d_mri=True, has_3d_tracked_us=False)
    assert no_pose["status"] == "unavailable_no_3d_ultrasound_pose"
    assert no_pose["spatial_correspondence_established"] is False

    with TestClient(app) as client:
        cases = client.get("/api/cases").json()
        tt001 = next(c for c in cases if c["case_code"] == "TT-001")
        other = next(c for c in cases if c["case_code"] != "TT-001")

        comp1 = client.get(f"/api/comparison/{tt001['id']}").json()
        assert comp1["case_code"] == "TT-001"
        assert comp1["mri"] is not None
        assert comp1["ultrasound"] is not None
        assert comp1["registration"]["spatial_correspondence_established"] is False
        assert comp1["twin_3d_update_permitted"] is False

        comp2 = client.get(f"/api/comparison/{other['id']}").json()
        assert comp2["case_code"] == other["case_code"]
        assert comp2["twin_3d_update_permitted"] is False
