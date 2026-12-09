"""Patient cases router."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.db.models import PatientCase, TimelineEvent
from app.schemas.domain import PatientCaseCreate, PatientCaseDetailOut, PatientCaseOut

router = APIRouter(prefix="/cases", tags=["cases"])


@router.get("", response_model=List[PatientCaseOut])
def list_cases(db: Session = Depends(get_db)) -> list[PatientCase]:
    return db.query(PatientCase).order_by(PatientCase.id.asc()).all()


@router.get("/{case_id}", response_model=PatientCaseDetailOut)
def get_case(case_id: int, db: Session = Depends(get_db)) -> PatientCase:
    case = (
        db.query(PatientCase)
        .options(
            joinedload(PatientCase.studies),
            joinedload(PatientCase.assessments),
            joinedload(PatientCase.timeline_events),
        )
        .filter(PatientCase.id == case_id)
        .first()
    )
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    return case


@router.post("", response_model=PatientCaseOut, status_code=status.HTTP_201_CREATED)
def create_case(payload: PatientCaseCreate, db: Session = Depends(get_db)) -> PatientCase:
    existing = db.query(PatientCase).filter(PatientCase.case_code == payload.case_code).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Case code already exists")
    case = PatientCase(**payload.model_dump())
    db.add(case)
    db.flush()
    db.add(
        TimelineEvent(
            case_id=case.id,
            event_type="case_created",
            title=f"Case {case.case_code} Created",
            description=f"Data source: {case.data_source} (synthetic={case.is_synthetic})",
            actor="clinician_user",
        )
    )
    db.commit()
    db.refresh(case)
    return case
