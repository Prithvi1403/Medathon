"""Acceptance tests for Preoperative Medical Imaging Upload & Case Preparation."""

import io
import zipfile
from pathlib import Path
import nibabel as nib
import numpy as np
import SimpleITK as sitk
from fastapi.testclient import TestClient

from app.main import app


def _make_dicom_zip(tmp_dir: Path) -> bytes:
    """Create a valid 4-slice de-identified 3D DICOM series ZIP using SimpleITK."""
    dcm_dir = tmp_dir / "dcm_src"
    dcm_dir.mkdir(parents=True, exist_ok=True)
    arr = np.zeros((4, 16, 16), dtype=np.int16)
    arr[:, 4:12, 4:12] = 120
    img = sitk.GetImageFromArray(arr)
    img.SetSpacing((1.0, 1.0, 2.0))
    writer = sitk.ImageFileWriter()
    writer.KeepOriginalImageUIDOn()
    for i in range(4):
        slc = img[:, :, i]
        slc.SetMetaData("0010|0010", "ANON^PREOP")
        slc.SetMetaData("0020|000e", "1.2.826.0.1.3680043.2.1125.1")
        slc.SetMetaData("0020|0013", str(i + 1))
        writer.SetFileName(str(dcm_dir / f"slice_{i:02d}.dcm"))
        writer.Execute(slc)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for p in sorted(dcm_dir.glob("*.dcm")):
            zf.write(p, arcname=p.name)
    return buf.getvalue()


def test_preoperative_case_upload_mpr_mask_3d_and_delete(tmp_path):
    vol_path = tmp_path / "preop_t1c.nii.gz"
    seg_path = tmp_path / "preop_seg.nii.gz"
    vol = np.zeros((24, 24, 20), dtype=np.float32)
    vol[4:20, 4:20, 4:16] = 150.0
    seg = np.zeros((24, 24, 20), dtype=np.uint8)
    seg[8:14, 8:14, 6:12] = 4
    nib.save(nib.Nifti1Image(vol, np.eye(4)), str(vol_path))
    nib.save(nib.Nifti1Image(seg, np.eye(4)), str(seg_path))

    dcm_zip_bytes = _make_dicom_zip(tmp_path)

    with TestClient(app) as client:
        # 1. Create new pseudonymous case
        case_res = client.post(
            "/api/cases",
            json={
                "case_code": "PT-PREOP-TEST",
                "display_name": "De-identified Preop Test",
                "age_years": 48,
                "scan_date": "2026-12-10",
                "primary_region": "Left Frontal",
                "is_synthetic": False,
                "data_source": "CLINICAL_UPLOAD",
            },
        )
        assert case_res.status_code == 201
        cid = case_res.json()["id"]

        # 2. Reject invalid file upload
        bad = client.post(
            f"/api/mri/cases/{cid}/upload",
            data={"sequence_name": "T1"},
            files=[("files", ("bad.txt", b"not a medical image", "text/plain"))],
        )
        assert bad.status_code == 400

        # 3. Upload valid NIfTI volume
        up_nii = client.post(
            f"/api/mri/cases/{cid}/upload",
            data={"sequence_name": "T1c"},
            files=[("files", ("preop_t1c.nii.gz", vol_path.read_bytes(), "application/octet-stream"))],
        )
        assert up_nii.status_code == 200
        nii_data = up_nii.json()
        assert nii_data["file_format"] == "NIfTI"
        assert nii_data["spatial_calibrated"] is True
        assert Path(nii_data["original_file_path"]).exists()
        study_id = nii_data["study"]["id"]

        # 4. Upload valid DICOM series ZIP
        up_dcm = client.post(
            f"/api/mri/cases/{cid}/upload",
            data={"sequence_name": "FLAIR"},
            files=[("files", ("flair_series.zip", dcm_zip_bytes, "application/zip"))],
        )
        assert up_dcm.status_code == 200
        assert up_dcm.json()["file_format"] == "DICOM"

        # 5. Axial, Coronal, Sagittal MPR display
        for plane in ("axial", "coronal", "sagittal"):
            mpr = client.get(f"/api/mri/studies/{study_id}/mpr?plane={plane}&window_center=80&window_width=150")
            assert mpr.status_code == 200
            assert len(mpr.json()["mri_png_base64"]) > 50

        # 6. Refuse 3D reconstruction when no segmentation exists
        no_seg = client.post(f"/api/mri/studies/{study_id}/reconstruct-3d")
        assert no_seg.status_code == 400

        # 7. Import segmentation mask & reconstruct 3D Brain Twin
        imp_mask = client.post(
            f"/api/mri/studies/{study_id}/import-mask",
            files={"mask_file": ("preop_seg.nii.gz", seg_path.read_bytes(), "application/octet-stream")},
        )
        assert imp_mask.status_code == 200

        rec = client.post(f"/api/mri/studies/{study_id}/reconstruct-3d")
        assert rec.status_code == 200
        assert len(rec.json()["structures"]) >= 2

        # 8. Reopen case summary & check 3D model availability
        summary = client.get("/api/cases/summary").json()
        row = next(r for r in summary if r["id"] == cid)
        assert row["has_3d_model"] is True
        assert "T1c" in row["sequences"]
        assert "FLAIR" in row["sequences"]

        # 9. Delete case cleanly
        del_res = client.delete(f"/api/cases/{cid}")
        assert del_res.status_code == 200
        assert del_res.json()["deleted"] is True
