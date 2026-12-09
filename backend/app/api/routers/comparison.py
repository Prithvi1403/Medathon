"""MRI-Ultrasound side-by-side comparison, margin segmentation & simulated playback router."""

from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.ai.margin_segmentation import build_mri_margin_slice, build_ultrasound_margin_overlay
from app.ai.ultrasound.config import UltrasoundSegmentationConfig
from app.core.config import settings
from app.db.database import get_db
from app.db.models import Assessment, FrameAssessment, ImagingStudy, PatientCase, Segmentation
from app.imaging.registration import assess_mri_us_spatial_correspondence
from app.ultrasound_input.simulated import SimulatedInputAdapter

router = APIRouter(prefix="/comparison", tags=["comparison"])


@router.get("/ultrasound-feed/sequences")
def list_comparison_ultrasound_feeds() -> dict:
    """List available simulated intraoperative ultrasound sequences for comparison."""
    sim = SimulatedInputAdapter(Path(settings.DATA_DIR))
    return {
        "feed_status": "SIMULATED INTRAOPERATIVE FEED",
        "hardware_connected": False,
        "sequences": sim.list_sequences(),
    }


@router.get("/ultrasound-feed/{sequence_id}/{frame_index}")
def get_comparison_ultrasound_frame(sequence_id: str, frame_index: int) -> dict:
    """Return a single simulated ultrasound frame with margin segmentation overlay."""
    data_dir = Path(settings.DATA_DIR)
    sim = SimulatedInputAdapter(data_dir)
    try:
        seq_meta = sim.select_sequence(sequence_id)
        frame = sim.read_frame(frame_index)
    except (ValueError, IndexError, FileNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    ckpt = UltrasoundSegmentationConfig.default_checkpoint_path(data_dir)
    overlay = build_ultrasound_margin_overlay(
        image_path=frame.image_path,
        expert_mask_path=frame.expert_mask_path,
        checkpoint_path=ckpt,
    )
    return {
        "feed_status": "SIMULATED INTRAOPERATIVE FEED",
        "hardware_connected": False,
        "sequence_id": sequence_id,
        "frame_index": frame.frame_index,
        "total_frames": frame.total_frames,
        "file_name": frame.image_path.name,
        "dataset_name": frame.dataset_name,
        "license_name": frame.license_name,
        "is_synthetic": frame.is_synthetic,
        "acquisition_metadata": frame.acquisition_metadata,
        "note": seq_meta.get("note", ""),
        **overlay,
    }


@router.get("/{case_id}")
def get_mri_ultrasound_comparison(
    case_id: int,
    plane: str = Query(default="axial", pattern="^(axial|coronal|sagittal)$"),
    slice_idx: Optional[int] = None,
    db: Session = Depends(get_db),
) -> dict:
    """Return side-by-side MRI (with MPR slice & margin overlay), iUS, registration & 3D guard."""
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
        mri_seg = (
            db.query(Segmentation)
            .filter(Segmentation.study_id == mri_study.id)
            .order_by(Segmentation.id.desc())
            .first()
        )
        seg_p = Path(mri_seg.mask_file_path) if (mri_seg and mri_seg.mask_file_path) else None
        anat_p = (
            Path(settings.DATA_DIR)
            / "synthetic_demo"
            / "TT-001"
            / "mri"
            / "TT001_anatomy_synthetic_demo.nii.gz"
            if case.case_code == "TT-001"
            else None
        )
        mri_slice = build_mri_margin_slice(
            Path(mri_study.file_path), seg_p, anat_p, plane=plane, slice_idx=slice_idx
        )
        mri_preview = {
            "study_id": mri_study.id,
            "sequence_name": mri_study.sequence_name,
            "dimensions": mri_study.dimensions,
            "voxel_spacing_mm": mri_study.voxel_spacing_mm,
            "segmentation_type": mri_seg.inference_type if mri_seg else None,
            **mri_slice,
        }

    us_preview = None
    if us_study and us_study.file_path and Path(us_study.file_path).exists():
        ckpt = UltrasoundSegmentationConfig.default_checkpoint_path(Path(settings.DATA_DIR))
        overlay = build_ultrasound_margin_overlay(
            image_path=Path(us_study.file_path),
            expert_mask_path=None,
            checkpoint_path=ckpt,
        )
        us_preview = {
            "study_id": us_study.id,
            "sequence_name": us_study.sequence_name,
            "dimensions": us_study.dimensions,
            **overlay,
        }

    has_3d_mri = mri_preview is not None
    registration = assess_mri_us_spatial_correspondence(
        has_3d_mri=has_3d_mri,
        has_3d_tracked_us=False,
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
