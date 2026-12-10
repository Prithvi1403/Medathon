"""Tests for Fluorescence-Guided Margin Analysis (FGS) adapters, APIs, ROI analysis, and 3D guard."""

import io
import json
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.fluorescence.adapters import MicroscopeExoscopeCameraAdapter
from app.main import app


def _make_test_png_bytes() -> bytes:
    arr = np.full((64, 64, 3), 20, dtype=np.uint8)
    # Bright pink/red PpIX-like signal patch in top-left quadrant
    arr[8:24, 8:24, 0] = 220  # R
    arr[8:24, 8:24, 1] = 40   # G
    arr[8:24, 8:24, 2] = 120  # B
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="PNG")
    return buf.getvalue()


def test_microscope_adapter_not_connected():
    adapter = MicroscopeExoscopeCameraAdapter()
    assert adapter.hardware_connected is False
    with pytest.raises(NotImplementedError):
        adapter.acquire_frame(0)


def test_fluorescence_agents_cases_analyze_and_review():
    png_bytes = _make_test_png_bytes()
    with TestClient(app) as client:
        ag = client.get("/api/fluorescence/agents")
        assert ag.status_code == 200
        ag_data = ag.json()
        assert ag_data["hardware_connected"] is False
        assert {a["id"] for a in ag_data["agents"]} == {"5-ALA", "FLUORESCEIN", "ICG"}

        cs = client.get("/api/fluorescence/cases")
        assert cs.status_code == 200
        cs_data = cs.json()
        assert cs_data["twin_3d_update_permitted"] is False
        assert cs_data["default_registration_status"] == "unavailable_2d_optical_only"

        # Without background ROI -> SBR must be None
        res_no_bg = client.post(
            "/api/fluorescence/analyze-frame",
            files={"file": ("test.png", png_bytes, "image/png")},
            data={
                "agent_id": "5-ALA",
                "frame_index": "1",
                "signal_roi_json": json.dumps({"x": 0.125, "y": 0.125, "w": 0.25, "h": 0.25}),
            },
        )
        assert res_no_bg.status_code == 200
        d1 = res_no_bg.json()
        assert d1["ai_status"] == "experimental_intensity_visualization"
        assert d1["calibrated_confidence_available"] is False
        assert d1["signal_to_background_ratio"] is None

        # With both Signal & Background ROIs -> SBR computed from real pixels
        res_sbr = client.post(
            "/api/fluorescence/analyze-frame",
            files={"file": ("test.png", png_bytes, "image/png")},
            data={
                "agent_id": "5-ALA",
                "frame_index": "1",
                "signal_roi_json": json.dumps({"x": 0.125, "y": 0.125, "w": 0.25, "h": 0.25}),
                "background_roi_json": json.dumps({"x": 0.6, "y": 0.6, "w": 0.25, "h": 0.25}),
            },
        )
        assert res_sbr.status_code == 200
        d2 = res_sbr.json()
        assert d2["signal_to_background_ratio"] is not None
        assert d2["signal_to_background_ratio"] > 5.0
        assert d2["overlay_png_base64"]

        # Save human ROI review
        rev = client.post(
            "/api/fluorescence/review",
            json={
                "agent_id": "5-ALA",
                "frame_index": 1,
                "decision": "accepted",
                "signal_mean": d2["signal_roi_stats"]["mean_intensity"],
                "sbr": d2["signal_to_background_ratio"],
                "notes": "Verified synthetic test ROI",
            },
        )
        assert rev.status_code == 201
        assert rev.json()["decision"] == "accepted"

        hist = client.get("/api/fluorescence/reviews")
        assert hist.status_code == 200
        assert len(hist.json()) >= 1


def test_tt_fgs_001_synthetic_demo_case_and_all_agents():
    with TestClient(app) as client:
        meta_res = client.get("/api/fluorescence/demo/tt-fgs-001")
        assert meta_res.status_code == 200
        meta = meta_res.json()
        assert meta["case_id"] == "TT-FGS-001"
        assert meta["is_synthetic"] is True
        assert meta["banner"] == "SYNTHETIC DEMONSTRATION — NOT REAL PATIENT DATA"
        assert meta["total_frames"] == 24
        assert meta["twin_3d_update_permitted"] is False

        for agent_id in ("5-ALA", "FLUORESCEIN", "ICG"):
            fr_res = client.get(f"/api/fluorescence/demo/tt-fgs-001/frame/5?agent_id={agent_id}")
            assert fr_res.status_code == 200
            fr = fr_res.json()
            assert fr["is_synthetic"] is True
            assert fr["banner"] == "SYNTHETIC DEMONSTRATION — NOT REAL PATIENT DATA"
            assert fr["ai_status"] == "experimental_signal_visualisation"
            assert fr["calibrated_confidence_available"] is False
            assert fr["white_light_png_base64"]
            assert fr["fluorescence_png_base64"]
            assert fr["overlay_png_base64"]
            assert fr["signal_to_background_ratio"] is not None
            assert fr["histology_warning"] == "Fluorescence signal is not equivalent to histopathological confirmation."
