"""Phase 5 Intraoperative Ultrasound 2D U-Net AI pipeline tests."""

from pathlib import Path
import numpy as np
from fastapi.testclient import TestClient

from app.ai.ultrasound.quality import assess_ultrasound_quality
from app.ai.ultrasound.train import split_us_patients, train_ultrasound_unet
from app.core.config import settings
from app.imaging.demo_assets import ensure_tt001_demo_assets
from app.main import app


def test_us_patient_split_quality_and_training(tmp_path):
    splits = split_us_patients(["US1", "US2", "US3", "US4", "US5", "US6"])
    assert len(splits["train"]) + len(splits["val"]) + len(splits["test"]) == 6

    flat_frame = np.ones((64, 64), dtype=np.float32) * 50.0
    q_flat = assess_ultrasound_quality(flat_frame)
    assert q_flat["image_quality"] == "low_quality"
    assert "low_contrast_or_flat_signal" in q_flat["quality_flags"]

    manifest = ensure_tt001_demo_assets(Path(settings.DATA_DIR))
    pairs = [(Path(f["image_path"]), Path(f["mask_path"])) for f in manifest["ultrasound"]["frames"]]
    ckpt = tmp_path / "us_test.pt"
    train_res = train_ultrasound_unet(pairs[:2], val_pairs=pairs[2:], checkpoint_out=ckpt, epochs=1)
    assert ckpt.exists()
    assert ckpt.with_suffix(".json").exists()
    assert len(train_res["history"]) == 1
    assert "dice" in train_res["final_val_metrics"]


def test_ultrasound_frames_and_segment_endpoint():
    with TestClient(app) as client:
        frames = client.get("/api/ultrasound/frames").json()
        assert frames["case_code"] == "TT-001"
        assert len(frames["frames"]) == 3

        rnd = client.get("/api/ultrasound/frames/1/render").json()
        assert len(rnd["original_png_base64"]) > 100

        seg = client.post("/api/ultrasound/frames/1/segment")
        assert seg.status_code == 200
        data = seg.json()
        assert data["model_name"] == "PyTorch-2D-UNet-iUS"
        assert data["review_status"] == "unreviewed"
        assert data["processing_time_ms"] > 0
        assert "quality" in data
        assert "uncertainty" in data
        assert len(data["mask_png_base64"]) > 100
        assert len(data["contour_png_base64"]) > 100
