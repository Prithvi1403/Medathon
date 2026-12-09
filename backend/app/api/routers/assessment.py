"""Tumour assessment router."""

from typing import List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Assessment
from app.schemas.domain import AssessmentOut

router = APIRouter(prefix="/assessment", tags=["assessment"])


@router.get("", response_model=List[AssessmentOut])
def list_assessments(case_id: Optional[int] = None, db: Session = Depends(get_db)) -> list[Assessment]:
    query = db.query(Assessment)
    if case_id is not None:
        query = query.filter(Assessment.case_id == case_id)
    return query.order_by(Assessment.id.asc()).all()
