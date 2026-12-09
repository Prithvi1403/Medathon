"""Tests for the MRI-iUS Comparison Upgrade (Phases 1-3)."""

import base64
import io

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from app.ai.margin_segmentation import render_margin_overlay_rgba
from app.main import app


def test_margin_overlay_rgba_color_conventions():
    mask = np.zeros((32, 32), dtype=np.uint8)
    mask[8:24, 8:24] = 1
    uncertain = np.zeros((32, 32), dtype=np.uint8)
    uncertain[6:8, 8:24] = 1
    ref_anat = np.zeros((32, 32), dtype=np.uint8)
    ref_anat[26:30, 4:28] = 1

    b64_png = render_margin_overlay_rgba(
        tumour_mask=mask,
        uncertain_band=uncertain,
        ref_anatomy_mask=ref_anat,
    )
    rgba = np.array(Image.open(io.BytesIO(base64.b64decode(b64_png))).convert("RGBA"))
    assert rgba.shape == (32, 32, 4)
    # Interior of mask has Red (#EF4444 -> 239, 68, 68)
    assert tuple(rgba[16, 16, :3]) == (239, 68, 68)
    # Border of mask has Green (#10B981 -> 16, 185, 129)
    assert tuple(rgba[8, 16, :3]) == (16, 185, 129)
    # Uncertain band has Yellow (#F59E0B -> 245, 158, 11)
    assert tuple(rgba[6, 16, :3]) == (245, 158, 11)
    # Reference anatomy has Blue (#3B82F6 -> 59, 130, 246)
    assert tuple(rgba[27, 16, :3]) == (59, 130, 246)


def test_comparison_ultrasound_feed_and_mri_planes():
    with TestClient(app) as client:
        seq_res = client.get("/api/comparison/ultrasound-feed/sequences")
        assert seq_res.status_code == 200
        seq_data = seq_res.json()
        assert seq_data["feed_status"] == "SIMULATED INTRAOPERATIVE FEED"
        assert seq_data["hardware_connected"] is False
        assert len(seq_data["sequences"]) >= 1

        first_seq_id = seq_data["sequences"][0]["sequence_id"]
        frame_res = client.get(f"/api/comparison/ultrasound-feed/{first_seq_id}/0")
        assert frame_res.status_code == 200
        frame_data = frame_res.json()
        assert frame_data["feed_status"] == "SIMULATED INTRAOPERATIVE FEED"
        assert frame_data["sequence_id"] == first_seq_id
        assert frame_data["frame_index"] == 0
        assert frame_data["total_frames"] >= 1
        assert frame_data["image_png_base64"]
        assert frame_data["overlay_png_base64"]
        assert "segmentation_mode" in frame_data
        assert "confidence_info" in frame_data

        cases = client.get("/api/cases").json()
        tt001 = next(c for c in cases if c["case_code"] == "TT-001")
        comp_res = client.get(f"/api/comparison/{tt001['id']}?plane=coronal&slice_idx=10")
        assert comp_res.status_code == 200
        comp = comp_res.json()
        assert comp["case_code"] == "TT-001"
        assert comp["mri"]["plane"] == "coronal"
        assert comp["mri"]["max_slices"] >= 1
        assert comp["mri"]["orientation"]
        assert comp["registration"]["spatial_correspondence_established"] is False
        assert comp["twin_3d_update_permitted"] is False
