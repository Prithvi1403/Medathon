"""Intraoperative Ultrasound router & adapter registry."""

from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import ImagingStudy
from app.imaging.ultrasound_loader import load_ultrasound_image, read_dataset_manifest
from app.schemas.domain import ImagingStudyOut

router = APIRouter(prefix="/ultrasound", tags=["ultrasound"])


@router.get("/studies", response_model=List[ImagingStudyOut])
def list_ultrasound_studies(case_id: Optional[int] = None, db: Session = Depends(get_db)) -> list[ImagingStudy]:
    query = db.query(ImagingStudy).filter(ImagingStudy.modality == "ULTRASOUND")
    if case_id is not None:
        query = query.filter(ImagingStudy.case_id == case_id)
    return query.order_by(ImagingStudy.id.asc()).all()


@router.get("/studies/{study_id}/metadata")
def get_ultrasound_metadata(study_id: int, db: Session = Depends(get_db)) -> dict:
    study = (
        db.query(ImagingStudy)
        .filter(ImagingStudy.id == study_id, ImagingStudy.modality == "ULTRASOUND")
        .first()
    )
    if not study:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ultrasound study not found")
    if not study.file_path or not Path(study.file_path).exists():
        return {
            "study_id": study.id,
            "data_available": False,
            "data_source": study.data_source,
            "is_synthetic": study.is_synthetic,
            "message": "No local ultrasound file attached to this study.",
        }
    meta = load_ultrasound_image(Path(study.file_path))
    return {
        "study_id": study.id,
        "data_available": True,
        "data_source": study.data_source,
        "is_synthetic": study.is_synthetic,
        **meta,
    }


@router.get("/manifest")
def get_ultrasound_manifest() -> dict:
    manifest_path = Path(settings.DATA_DIR) / "manifests" / "tt001_manifest.json"
    if not manifest_path.exists():
        return {"available": False, "message": "TT-001 manifest not yet generated."}
    return {"available": True, **read_dataset_manifest(manifest_path)}


@router.get("/adapters")
def list_input_adapters() -> dict:
    """Report supported ultrasound input adapter interfaces (software-only)."""
    return {
        "active_adapter": "SimulatedInputAdapter",
        "hardware_connected": False,
        "adapters": [
            {
                "name": "SimulatedInputAdapter",
                "status": "planned_phase_3",
                "description": "Plays recorded medical ultrasound sequences with pause/resume/step.",
            },
            {
                "name": "ExternalVideoInputAdapter",
                "status": "interface_only",
                "description": "Future frame-grabber / DICOM-stream adapter interface.",
            },
            {
                "name": "DeviceSDKInputAdapter",
                "status": "interface_only",
                "description": "Future OEM ultrasound probe SDK integration interface.",
            },
        ],
    }
