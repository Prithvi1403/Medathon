"""Intraoperative Ultrasound router & adapter registry."""

from typing import List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import ImagingStudy
from app.schemas.domain import ImagingStudyOut

router = APIRouter(prefix="/ultrasound", tags=["ultrasound"])


@router.get("/studies", response_model=List[ImagingStudyOut])
def list_ultrasound_studies(case_id: Optional[int] = None, db: Session = Depends(get_db)) -> list[ImagingStudy]:
    query = db.query(ImagingStudy).filter(ImagingStudy.modality == "ULTRASOUND")
    if case_id is not None:
        query = query.filter(ImagingStudy.case_id == case_id)
    return query.order_by(ImagingStudy.id.asc()).all()


@router.get("/adapters")
def list_input_adapters() -> dict:
    """Report supported ultrasound input adapter interfaces (software-only in Phase 1)."""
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
