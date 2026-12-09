"""Tests for Realistic Intraoperative Ultrasound Demonstration Upgrade (BraTioUS)."""

import base64
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

SAMPLE_PNG_B64 = base64.b64encode(
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00"
    b"\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
).decode("ascii")


def test_bratious_authentic_sequences_expert_masks_and_annotation_save():
    with TestClient(app) as client:
        with client.websocket_connect("/api/ws/ultrasound") as ws:
            status_msg = ws.receive_json()
            seqs = {s["sequence_id"]: s for s in status_msg["sequences"]}
            assert "BRATIOUS-001" in seqs
            assert seqs["BRATIOUS-001"]["is_synthetic"] is False
            assert seqs["BRATIOUS-001"]["is_ordered_demo_sequence"] is True

            frame0 = ws.receive_json()
            assert frame0["sequence_id"] == "BRATIOUS-001"
            assert frame0["is_synthetic"] is False
            assert frame0["source_label"] == "INDEPENDENT_RESEARCH_IMAGE"
            assert frame0["expert_annotation"]["available"] is True
            assert frame0["expert_annotation"]["label"] == "EXPERT REFERENCE ANNOTATION"
            assert frame0["expert_annotation"]["pixel_area"] > 10000
            assert frame0["ai_status"] == "ai_unavailable_no_trained_weights"
            assert frame0["acquisition_metadata"]["manufacturer"] == "Esaote"

            # Seek to frame 4
            ws.send_json({"action": "seek", "frame_index": 3})
            frame3 = ws.receive_json()
            assert frame3["frame_index"] == 3
            ws.receive_json()  # playback_state

        # Original PNG download
        dl = client.get("/api/ultrasound/download/BRATIOUS-001/0")
        assert dl.status_code == 200
        assert dl.headers["content-type"] == "image/png"
        assert dl.content[:4] == b"\x89PNG"

        # Save clinician-edited annotation separately
        ann = client.post(
            "/api/ultrasound/annotation",
            json={
                "sequence_id": "BRATIOUS-001",
                "frame_index": 0,
                "frame_id": "BRATIOUS-001-F001",
                "decision": "edit",
                "reviewer_name": "Dr. Test",
                "notes": "Refined margin on BraTioUS-001",
                "edited_mask_base64": SAMPLE_PNG_B64,
            },
        )
        assert ann.status_code == 201
        ann_data = ann.json()
        assert ann_data["clinician_adjusted_mask_path"] is not None
        assert Path(ann_data["clinician_adjusted_mask_path"]).exists()
