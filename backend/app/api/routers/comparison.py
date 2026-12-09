"""MRI-Ultrasound side-by-side comparison and spatial registration router."""

import base64
import io
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
import nibabel as nib
import numpy as np
from PIL import Image
from sqlalchemy.orm import Session

from app.ai.ultrasound.inference import _encode_png_b64, render_mask_and_contour
from app.ai.ultrasound.preprocessing import preprocess_ultrasound_frame
from app.db.database import get_db
from app.db.models import Assessment, FrameAssessment, ImagingStudy, PatientCase, Segmentation
from app.imaging.registration import assess_mri_us_spatial_correspondence

router = APIRouter(prefix="/comparison", tags=["comparison"])


@router.get("/{case_id}")
def get_mri_ultrasound_comparison(case_id: int, db: Session = Depends(get_db)) -> dict:
    """Return side-by-side MRI, iUS, registration status, measurements, and 3D twin update guard."""
    case = db.query(PatientCase).filter(PatientCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    mri_study = (
        db.query(ImagingStudy)
        .filter(ImagingStudy.case_id == case.id, ImagingStudy.modality == "MRI")
        .first()
    )
    us_study = (
        db.query(ImagingStudy)
        .filter(ImagingStudy.case_id == case.id, ImagingStudy.modality == "ULTRASOUND")
        .first()
    )

    mri_preview = None
    if mri_study and mri_study.file_path and Path(mri_study.file_path).exists():
        vol = np.asarray(nib.load(mri_study.file_path).dataobj, dtype=np.float32)
        if vol.ndim == 4:
            vol = vol[..., 0]
        mid = vol.shape[2] // 2
        slc = vol[:, :, mid]
        vmin, vmax = float(np.min(vol)), float(np.max(vol))
        norm = ((slc - vmin) / max(vmax - vmin, 1e-6) * 255.0).clip(0, 255).astype(np.uint8)
        buf = io.BytesIO()
        Image.fromarray(norm, mode="L").save(buf, format="PNG")
        mri_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

        mri_seg = (
            db.query(Segmentation)
            .filter(Segmentation.study_id == mri_study.id)
            .order_by(Segmentation.id.desc())
            .first()
        )
        mri_ov_b64 = None
        if mri_seg and mri_seg.mask_file_path and Path(mri_seg.mask_file_path).exists():
            mvol = np.asarray(nib.load(mri_seg.mask_file_path).dataobj)
            if mvol.shape[:3] == vol.shape[:3]:
                mslc = mvol[:, :, mid]
                rgba = np.zeros((mslc.shape[0], mslc.shape[1], 4), dtype=np.uint8)
                rgba[mslc > 0] = [244, 63, 94, 165]
                ov_buf = io.BytesIO()
                Image.fromarray(rgba, mode="RGBA").save(ov_buf, format="PNG")
                mri_ov_b64 = base64.b64encode(ov_buf.getvalue()).decode("ascii")

        mri_preview = {
            "study_id": mri_study.id,
            "sequence_name": mri_study.sequence_name,
            "dimensions": mri_study.dimensions,
            "voxel_spacing_mm": mri_study.voxel_spacing_mm,
            "image_png_base64": mri_b64,
            "overlay_png_base64": mri_ov_b64,
            "segmentation_type": mri_seg.inference_type if mri_seg else None,
        }

    us_preview = None
    if us_study and us_study.file_path and Path(us_study.file_path).exists():
        prep = preprocess_ultrasound_frame(Path(us_study.file_path))
        us_b64 = _encode_png_b64(Image.fromarray(prep["display_u8"], mode="L"))
        us_seg = (
            db.query(Segmentation)
            .filter(Segmentation.study_id == us_study.id)
            .order_by(Segmentation.id.desc())
            .first()
        )
        us_ov_b64 = None
        if us_seg and us_seg.mask_file_path and Path(us_seg.mask_file_path).exists():
            mask_img = Image.open(us_seg.mask_file_path).convert("L")
            mask_bin = (np.asarray(mask_img) > 0).astype(np.uint8)
            us_ov_b64 = render_mask_and_contour(mask_bin)["mask_png_base64"]

        us_preview = {
            "study_id": us_study.id,
            "sequence_name": us_study.sequence_name,
            "dimensions": us_study.dimensions,
            "image_png_base64": us_b64,
            "overlay_png_base64": us_ov_b64,
            "segmentation_type": us_seg.inference_type if us_seg else None,
        }

    # Spatial registration check (never pretend 2D iUS has a 3D pose)
    has_3d_mri = mri_preview is not None
    has_3d_tracked_us = False  # Phase 8: 2D frames have no 3D probe tracking
    registration = assess_mri_us_spatial_correspondence(
        has_3d_mri=has_3d_mri,
        has_3d_tracked_us=has_3d_tracked_us,
        mri_path=Path(mri_study.file_path) if (mri_study and mri_study.file_path) else None,
        us_3d_path=None,
    )

    latest_frame_assessment = (
        db.query(FrameAssessment)
        .filter(FrameAssessment.case_id == case.id)
        .order_by(FrameAssessment.id.desc())
        .first()
    )
    case_assessments = db.query(Assessment).filter(Assessment.case_id == case.id).all()

    return {
        "case_id": case.id,
        "case_code": case.case_code,
        "display_name": case.display_name,
        "is_synthetic": case.is_synthetic,
        "data_source": case.data_source,
        "mri": mri_preview,
        "ultrasound": us_preview,
        "registration": registration,
        "twin_3d_update_permitted": bool(registration["spatial_correspondence_established"]),
        "measurements": {
            "latest_ius_pixel_area": latest_frame_assessment.pixel_area if latest_frame_assessment else None,
            "latest_ius_dimensions": latest_frame_assessment.pixel_dimensions if latest_frame_assessment else None,
            "latest_ius_quality": latest_frame_assessment.image_quality if latest_frame_assessment else None,
            "case_assessments_count": len(case_assessments),
        },
    }
