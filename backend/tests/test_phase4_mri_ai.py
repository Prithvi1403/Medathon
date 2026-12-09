"""Phase 4 MRI AI segmentation pipeline tests."""

from pathlib import Path
import numpy as np
from fastapi.testclient import TestClient

from app.ai.mri.metrics import compute_segmentation_metrics
from app.ai.mri.train import split_patients
from app.main import app


def test_patient_split_and_metrics():
    splits = split_patients(["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9", "P10"])
    assert len(splits["train"]) + len(splits["val"]) + len(splits["test"]) == 10
    assert set(splits["train"]).isdisjoint(splits["val"])
    assert set(splits["train"]).isdisjoint(splits["test"])

    gt = np.zeros((16, 16, 16), dtype=np.uint8)
    gt[4:10, 4:10, 4:10] = 4
    pred = np.zeros((16, 16, 16), dtype=np.uint8)
    pred[4:10, 4:10, 4:10] = 4
    m = compute_segmentation_metrics(pred, gt)
    assert m["dice"] == 1.0
    assert m["iou"] == 1.0
    assert m["hd95_mm"] == 0.0
    assert m["sensitivity"] == 1.0
    assert m["precision"] == 1.0


def test_mri_segmentation_endpoint_and_slice_overlay():
    with TestClient(app) as client:
        cases = client.get("/api/cases").json()
        tt001 = next(c for c in cases if c["case_code"] == "TT-001")
        studies = client.get(f"/api/mri/studies?case_id={tt001['id']}").json()
        mri_study = next(s for s in studies if s["file_path"])

        seg_res = client.post(f"/api/mri/studies/{mri_study['id']}/segment")
        assert seg_res.status_code == 200
        data = seg_res.json()
        assert data["model_name"] == "MONAI-3D-UNet-BraTS"
        assert Path(data["segmentation_reference"]).exists()
        assert data["processing_time_ms"] > 0
        assert data["inference_type"] in {"actual_ai_checkpoint", "untrained_architecture_demo"}

        slc = client.get(f"/api/mri/studies/{mri_study['id']}/slice/24").json()
        assert len(slc["mri_png_base64"]) > 100
        assert slc["overlay_png_base64"] is not None
