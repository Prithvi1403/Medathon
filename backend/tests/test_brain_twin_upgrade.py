"""Tests for the Advanced Surgical 3D Brain Twin Realism Upgrade."""

from fastapi.testclient import TestClient
from app.main import app


def test_multilayer_brain_twin_and_mpr_sync():
    with TestClient(app) as client:
        cases = client.get("/api/cases").json()
        tt001 = next(c for c in cases if c["case_code"] == "TT-001")

        info = client.get(f"/api/brain-twin/{tt001['id']}").json()
        assert info["has_model"] is True
        assert info["is_synthetic"] is True
        assert info["high_detail_available"] is True
        assert info["scale_factor"] is not None
        assert info["voxel_spacing_mm"] == [1.0, 1.0, 1.0]
        assert len(info["unsupported_structures"]) >= 1

        roles = {s["role"] for s in info["structures"]}
        assert "brain" in roles
        assert "cerebellum" in roles
        assert "brainstem" in roles
        assert "ventricles" in roles
        assert "tumour" in roles
        assert "tumour_subregion" in roles

        for detail in ("optimized", "high"):
            res = client.get(f"{info['model_url']}?detail={detail}")
            assert res.status_code == 200
            assert res.content[:4] == b"glTF"

        # Linked Axial, Coronal, Sagittal MPR slices
        studies = client.get(f"/api/mri/studies?case_id={tt001['id']}").json()
        mri_study = next(s for s in studies if s["file_path"])
        for plane in ("axial", "coronal", "sagittal"):
            mpr = client.get(f"/api/mri/studies/{mri_study['id']}/mpr?plane={plane}").json()
            assert mpr["plane"] == plane
            assert len(mpr["mri_png_base64"]) > 100


def test_import_nifti_reconstruction_pipeline(tmp_path):
    import nibabel as nib
    import numpy as np

    vol_path = tmp_path / "sample_mri.nii.gz"
    seg_path = tmp_path / "sample_seg.nii.gz"
    vol = np.zeros((24, 24, 24), dtype=np.float32)
    vol[4:20, 4:20, 4:20] = 100.0
    seg = np.zeros((24, 24, 24), dtype=np.uint8)
    seg[8:14, 8:14, 8:14] = 4
    nib.save(nib.Nifti1Image(vol, np.eye(4)), str(vol_path))
    nib.save(nib.Nifti1Image(seg, np.eye(4)), str(seg_path))

    with TestClient(app) as client:
        case_res = client.post(
            "/api/cases",
            json={
                "case_code": "IMPORT-TEST-01",
                "display_name": "NIfTI Import Test Case",
                "primary_region": "Frontal",
            },
        )
        if case_res.status_code == 201:
            cid = case_res.json()["id"]
        else:
            cid = next(c["id"] for c in client.get("/api/cases").json() if c["case_code"] == "IMPORT-TEST-01")

        with open(vol_path, "rb") as fv, open(seg_path, "rb") as fs:
            imp = client.post(
                f"/api/brain-twin/{cid}/import-nifti",
                files={
                    "mri_volume": ("sample_mri.nii.gz", fv, "application/octet-stream"),
                    "segmentation_mask": ("sample_seg.nii.gz", fs, "application/octet-stream"),
                },
            )
        assert imp.status_code == 200
        data = imp.json()
        assert data["is_synthetic"] is False
        assert data["data_source"] == "IMPORTED_MRI_NIFTI"
        assert len(data["structures"]) >= 2
