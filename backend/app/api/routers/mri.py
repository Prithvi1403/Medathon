"""Preoperative MRI workspace router."""

from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import ImagingStudy
from app.imaging.mri_loader import discover_mri_files, load_nifti_volume
from app.schemas.domain import ImagingStudyOut

router = APIRouter(prefix="/mri", tags=["mri"])


@router.get("/studies", response_model=List[ImagingStudyOut])
def list_mri_studies(case_id: Optional[int] = None, db: Session = Depends(get_db)) -> list[ImagingStudy]:
    query = db.query(ImagingStudy).filter(ImagingStudy.modality == "MRI")
    if case_id is not None:
        query = query.filter(ImagingStudy.case_id == case_id)
    return query.order_by(ImagingStudy.id.asc()).all()


@router.get("/studies/{study_id}/metadata")
def get_mri_metadata(study_id: int, db: Session = Depends(get_db)) -> dict:
    study = (
        db.query(ImagingStudy)
        .filter(ImagingStudy.id == study_id, ImagingStudy.modality == "MRI")
        .first()
    )
    if not study:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="MRI study not found")
    if not study.file_path or not Path(study.file_path).exists():
        return {
            "study_id": study.id,
            "data_available": False,
            "data_source": study.data_source,
            "is_synthetic": study.is_synthetic,
            "message": "No local MRI volume file attached to this study.",
        }
    meta = load_nifti_volume(Path(study.file_path))
    return {
        "study_id": study.id,
        "data_available": True,
        "data_source": study.data_source,
        "is_synthetic": study.is_synthetic,
        **meta,
    }


@router.get("/discover")
def discover_mri_assets() -> dict:
    """Discover NIfTI and DICOM MRI assets in the workspace data directory."""
    data_dir = Path(settings.DATA_DIR)
    return {
        "synthetic_demo": discover_mri_files(data_dir / "synthetic_demo"),
        "public_datasets": discover_mri_files(data_dir / "public_datasets"),
    }
