"""Clinician review & audit history router."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import ClinicianReview, Segmentation, TimelineEvent
from app.schemas.domain import ClinicianReviewCreate, ClinicianReviewOut

router = APIRouter(prefix="/review", tags=["review"])

ALLOWED_DECISIONS = {"accept", "edit", "reject", "flag"}


@router.get("", response_model=List[ClinicianReviewOut])
def list_reviews(db: Session = Depends(get_db)) -> list[ClinicianReview]:
    return db.query(ClinicianReview).order_by(ClinicianReview.reviewed_at.desc()).all()


@router.post("", response_model=ClinicianReviewOut, status_code=status.HTTP_201_CREATED)
def submit_review(payload: ClinicianReviewCreate, db: Session = Depends(get_db)) -> ClinicianReview:
    decision = payload.decision.lower().strip()
    if decision not in ALLOWED_DECISIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid decision '{payload.decision}'. Must be one of {sorted(ALLOWED_DECISIONS)}.",
        )
    seg = db.query(Segmentation).filter(Segmentation.id == payload.segmentation_id).first()
    if not seg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Segmentation not found")

    review = ClinicianReview(
        segmentation_id=payload.segmentation_id,
        decision=decision,
        reviewer_name=payload.reviewer_name,
        original_ai_summary=payload.original_ai_summary,
        clinician_notes=payload.clinician_notes,
        spatial_mapping_approved=payload.spatial_mapping_approved,
    )
    seg.review_status = decision
    db.add(review)
    if seg.study:
        db.add(
            TimelineEvent(
                case_id=seg.study.case_id,
                event_type="review",
                title=f"Clinician Review: {decision.upper()}",
                description=payload.clinician_notes or f"Reviewed by {payload.reviewer_name}",
                actor=payload.reviewer_name,
            )
        )
    db.commit()
    db.refresh(review)
    return review
