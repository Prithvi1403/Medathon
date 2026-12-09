"""Phase 7 Tumour Assessment Engine tests (synthetic known masks & caveats)."""

import numpy as np
from fastapi.testclient import TestClient

from app.assessment_engine.engine import (
    assess_2d_mask,
    assess_3d_volume,
    compute_temporal_comparison,
)
from app.main import app


def test_2d_mask_calibrated_vs_uncalibrated_and_3d_volume():
    mask = np.zeros((64, 64), dtype=np.uint8)
    mask[10:20, 30:50] = 1  # 10 rows x 20 cols = 200 pixels

    uncal = assess_2d_mask(
        mask_bin=mask,
        frame_id="SYNTH-TEST-F1",
        timestamp_iso="2026-12-10T00:00:00Z",
        model_version="test-v1",
        image_quality="acceptable",
        uncertain_prediction=False,
        uncertainty_detail="mc_std=0.01",
        spatial_calibrated=False,
    )
    assert uncal["pixel_area"] == 200
    assert uncal["pixel_dimensions"] == "20 x 10 px"
    assert uncal["physical_area_mm2"] is None
    assert uncal["physical_dimensions_mm"] is None
    assert uncal["volume_cm3"] is None
    assert uncal["volume_availability"] == "unavailable_isolated_2d_frame"
    assert uncal["detection_status"] == "suspected_tumour_region_detected"

    cal = assess_2d_mask(
        mask_bin=mask,
        frame_id="SYNTH-TEST-F2",
        timestamp_iso="2026-12-10T00:00:01Z",
        model_version="test-v1",
        image_quality="acceptable",
        uncertain_prediction=False,
        uncertainty_detail="mc_std=0.01",
        pixel_spacing_mm=(0.5, 0.5),
        spatial_calibrated=True,
    )
    assert cal["physical_area_mm2"] == 50.0
    assert cal["physical_dimensions_mm"] == "10.0 x 5.0 mm"
    assert cal["volume_cm3"] is None

    empty_res = assess_2d_mask(
        mask_bin=np.zeros((64, 64), dtype=np.uint8),
        frame_id="SYNTH-TEST-EMPTY",
        timestamp_iso="2026-12-10T00:00:02Z",
        model_version="test-v1",
        image_quality="acceptable",
        uncertain_prediction=False,
        uncertainty_detail="mc_std=0.0",
    )
    assert empty_res["detection_status"] == "no_region_detected_in_frame"
    assert "does NOT prove absence of tumour" in empty_res["caveat"]

    vol_mask = np.zeros((10, 10, 10), dtype=np.uint8)
    vol_mask[0:5, 0:4, 0:5] = 1  # 100 voxels * 1mm^3 = 0.1 cm^3
    vol_res = assess_3d_volume(vol_mask, (1.0, 1.0, 1.0), spatial_calibrated=True)
    assert vol_res["volume_cm3"] == 0.1

    temp = compute_temporal_comparison([uncal, empty_res])
    assert temp["frame_count"] == 2
    assert temp["spatial_correspondence_known"] is False
    assert temp["entries"][1]["delta_pixel_area"] == -200


def test_assessment_frames_endpoint_after_ws_step():
    with TestClient(app) as client:
        with client.websocket_connect("/api/ws/ultrasound") as ws:
            ws.receive_json()  # status
            frame0 = ws.receive_json()
            assert "assessment" in frame0
            assert frame0["assessment"]["volume_cm3"] is None

        res = client.get("/api/assessment/frames")
        assert res.status_code == 200
        data = res.json()
        assert data["latest"] is not None
        assert data["temporal_comparison"]["frame_count"] >= 1
        assert data["temporal_comparison"]["spatial_correspondence_known"] is False
