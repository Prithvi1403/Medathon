"""Preoperative MRI workspace router."""

from typing import List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import ImagingStudy
from app.schemas.domain import ImagingStudyOut

router = APIRouter(prefix="/mri", tags=["mri"])


@router.get("/studies", response_model=List[ImagingStudyOut])
def list_mri_studies(case_id: Optional[int] = None, db: Session = Depends(get_db)) -> list[ImagingStudy]:
    query = db.query(ImagingStudy).filter(ImagingStudy.modality == "MRI")
    if case_id is not None:
        query = query.filter(ImagingStudy.case_id == case_id)
    return query.order_by(ImagingStudy.id.asc()).all()
