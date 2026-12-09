"""Surgical imaging & review timeline router."""

from typing import List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import TimelineEvent
from app.schemas.domain import TimelineEventOut

router = APIRouter(prefix="/timeline", tags=["timeline"])


@router.get("", response_model=List[TimelineEventOut])
def list_timeline_events(case_id: Optional[int] = None, db: Session = Depends(get_db)) -> list[TimelineEvent]:
    query = db.query(TimelineEvent)
    if case_id is not None:
        query = query.filter(TimelineEvent.case_id == case_id)
    return query.order_by(TimelineEvent.occurred_at.desc()).all()
