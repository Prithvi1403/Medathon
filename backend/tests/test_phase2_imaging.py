"""Phase 2 medical imaging data & TT-001 demonstration case tests."""

from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.imaging.mri_loader import discover_mri_files, load_nifti_volume
from app.imaging.ultrasound_loader import (
    load_ultrasound_image,
    load_ultrasound_mask,
    validate_image_mask_correspondence,
)
from app.main import app


def test_tt001_case_and_imaging_metadata():
    with TestClient(app) as client:
        cases = client.get("/api/cases").json()
        tt001 = next((c for c in cases if c["case_code"] == "TT-001"), None)
        assert tt001 is not None, "TT-001 demonstration case must be seeded"
        assert tt001["is_synthetic"] is True
        assert tt001["data_source"] == "SYNTHETIC_DEMO"

        detail = client.get(f"/api/cases/{tt001['id']}").json()
        assert len(detail["studies"]) == 2
        assert len(detail["timeline_events"]) >= 3

        mri_study = next(s for s in detail["studies"] if s["modality"] == "MRI")
        us_study = next(s for s in detail["studies"] if s["modality"] == "ULTRASOUND")

        mri_meta = client.get(f"/api/mri/studies/{mri_study['id']}/metadata").json()
        assert mri_meta["data_available"] is True
        assert mri_meta["format"] == "NIfTI"
        assert mri_meta["shape"] == [64, 64, 48]
        assert mri_meta["is_synthetic"] is True

        us_meta = client.get(f"/api/ultrasound/studies/{us_study['id']}/metadata").json()
        assert us_meta["data_available"] is True
        assert us_meta["shape"] == [128, 128]
        assert us_meta["is_synthetic"] is True

        manifest = client.get("/api/ultrasound/manifest").json()
        assert manifest["available"] is True
        assert manifest["case_code"] == "TT-001"
        assert manifest["is_synthetic"] is True
        assert manifest["paired_mri_us"] is False
        assert manifest["ultrasound"]["temporal_type"] == "independent_frames"
        assert manifest["ultrasound"]["frame_count"] == 3

        for frame in manifest["ultrasound"]["frames"]:
            corr = validate_image_mask_correspondence(
                Path(frame["image_path"]), Path(frame["mask_path"])
            )
            assert corr["valid"] is True
            assert corr["spatial_match"] is True
            assert corr["foreground_pixels"] > 0

        discovered = discover_mri_files(Path(settings.DATA_DIR) / "synthetic_demo")
        assert len(discovered["nifti_files"]) >= 1
        assert load_nifti_volume(Path(manifest["mri"]["volume_path"]))["valid"] is True
        assert load_ultrasound_image(Path(manifest["ultrasound"]["frames"][0]["image_path"]))["valid"] is True
        assert load_ultrasound_mask(Path(manifest["ultrasound"]["frames"][0]["mask_path"]))["valid"] is True
