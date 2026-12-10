"""Tests for the Advanced Surgical 3D Brain Twin Realism Upgrade."""

from fastapi.testclient import TestClient
from app.main import app
from app.imaging.mesh_exporter import export_nifti_phantom_to_glb
import nibabel as nib
import numpy as np
import pytest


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


def test_mesh_export_rejects_misaligned_mask(tmp_path):
    volume = np.zeros((16, 16, 16), dtype=np.float32)
    volume[3:13, 3:13, 3:13] = 100
    mask = np.zeros_like(volume, dtype=np.uint8)
    mask[6:10, 6:10, 6:10] = 4
    mri_path, mask_path = tmp_path / "mri.nii.gz", tmp_path / "mask.nii.gz"
    nib.save(nib.Nifti1Image(volume, np.eye(4)), str(mri_path))
    shifted = np.eye(4)
    shifted[0, 3] = 5
    nib.save(nib.Nifti1Image(mask, shifted), str(mask_path))

    with pytest.raises(ValueError, match="spatial transforms"):
        export_nifti_phantom_to_glb(mri_path, mask_path, tmp_path / "out.glb")
    assert not (tmp_path / "out.glb").exists()


def test_import_reorients_matching_images_and_adds_anatomy(tmp_path):
    volume = np.zeros((20, 20, 20), dtype=np.float32)
    volume[3:17, 3:17, 3:17] = 100
    mask = np.zeros_like(volume, dtype=np.uint8)
    mask[7:12, 7:12, 7:12] = 4
    anatomy = np.zeros_like(volume, dtype=np.uint8)
    anatomy[3:17, 3:17, 3:17] = 1
    anatomy[5:8, 5:8, 5:8] = 10
    affine = np.diag([-1.0, 2.0, 3.0, 1.0])
    affine[0, 3] = 20
    files = []
    for name, data in (("mri", volume), ("seg", mask), ("anatomy", anatomy)):
        path = tmp_path / f"{name}.nii.gz"
        nib.save(nib.Nifti1Image(data, affine), str(path))
        files.append(path)

    with TestClient(app) as client:
        response = client.post("/api/cases", json={
            "case_code": "IMPORT-ORIENT-01", "display_name": "Orientation Test", "primary_region": "Frontal"
        })
        case_id = response.json()["id"] if response.status_code == 201 else next(
            c["id"] for c in client.get("/api/cases").json() if c["case_code"] == "IMPORT-ORIENT-01"
        )
        with open(files[0], "rb") as mri, open(files[1], "rb") as seg, open(files[2], "rb") as anat:
            imported = client.post(f"/api/brain-twin/{case_id}/import-nifti", files={
                "mri_volume": (files[0].name, mri),
                "segmentation_mask": (files[1].name, seg),
                "anatomy_mask": (files[2].name, anat),
            })
        assert imported.status_code == 200, imported.text
        info = client.get(f"/api/brain-twin/{case_id}").json()
        assert info["scene_axis_step"] and all(step > 0 for step in info["scene_axis_step"])
        assert any(s["role"] == "cerebellum" for s in info["structures"])
        assert client.get(f"/api/brain-twin/{case_id}/model?detail=high").status_code == 200
