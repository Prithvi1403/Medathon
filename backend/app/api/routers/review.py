"""Clinician review, mask-edit preservation & audit history router."""

import base64
from datetime import datetime, timezone
from pathlib import Path
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import AIModel, ClinicianReview, ImagingStudy, Segmentation, TimelineEvent
from app.schemas.domain import ClinicianReviewCreate, ClinicianReviewOut

router = APIRouter(prefix="/review", tags=["review"])

ALLOWED_DECISIONS = {"accept", "edit", "reject", "flag"}


@router.get("", response_model=List[ClinicianReviewOut])
def list_reviews(db: Session = Depends(get_db)) -> list[ClinicianReview]:
    return db.query(ClinicianReview).order_by(ClinicianReview.reviewed_at.desc()).all()


@router.get("/segmentations")
def list_reviewable_segmentations(db: Session = Depends(get_db)) -> list[dict]:
    """List AI segmentations available for clinician review with provenance & model info."""
    segs = db.query(Segmentation).order_by(Segmentation.id.desc()).limit(20).all()
    items = []
    for s in segs:
        study = db.query(ImagingStudy).filter(ImagingStudy.id == s.study_id).first()
        model = db.query(AIModel).filter(AIModel.id == s.model_id).first() if s.model_id else None
        items.append(
            {
                "segmentation_id": s.id,
                "case_id": study.case_id if study else None,
                "modality": study.modality if study else "UNKNOWN",
                "sequence_name": study.sequence_name if study else "Unknown",
                "source_image": Path(study.file_path).name if (study and study.file_path) else "Placeholder",
                "model_name": model.model_name if model else "Unknown",
                "model_version": model.model_version if model else "unknown",
                "inference_type": s.inference_type,
                "suspected_region_detected": s.suspected_region_detected,
                "review_status": s.review_status,
                "mask_file_path": s.mask_file_path,
                "created_at": s.created_at.isoformat(),
            }
        )
    return items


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

    adjusted_mask_path: str | None = None
    if payload.edited_mask_base64:
        b64_str = payload.edited_mask_base64.split(",")[-1]
        raw_bytes = base64.b64decode(b64_str)
        ts_tag = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        out_path = (
            Path(settings.DATA_DIR)
            / "segmentations"
            / "clinician_edits"
            / f"seg_{seg.id}_edit_{ts_tag}.png"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(raw_bytes)
        adjusted_mask_path = str(out_path)

    study = db.query(ImagingStudy).filter(ImagingStudy.id == seg.study_id).first()
    model = db.query(AIModel).filter(AIModel.id == seg.model_id).first() if seg.model_id else None

    resolved_case_id = payload.case_id or (study.case_id if study else None)
    resolved_source = payload.source_image or (
        Path(study.file_path).name if (study and study.file_path) else "Placeholder"
    )
    resolved_model_ver = payload.model_version or (model.model_version if model else "unknown")

    review_status_map = {
        "accept": "accepted",
        "edit": "edited_by_clinician",
        "reject": "rejected",
        "flag": "flagged_for_review",
    }
    new_status = review_status_map[decision]

    review = ClinicianReview(
        segmentation_id=payload.segmentation_id,
        case_id=resolved_case_id,
        source_image=resolved_source,
        frame_id=payload.frame_id,
        model_version=resolved_model_ver,
        decision=decision,
        review_status=new_status,
        reviewer_name=payload.reviewer_name,
        original_ai_summary=payload.original_ai_summary or f"Original AI ({seg.inference_type})",
        clinician_edits_summary=payload.clinician_edits_summary
        or ("Clinician mask adjustment saved separately" if adjusted_mask_path else ""),
        clinician_adjusted_mask_path=adjusted_mask_path,
        clinician_notes=payload.clinician_notes,
        spatial_mapping_approved=payload.spatial_mapping_approved,
    )
    # Preserve original seg.mask_file_path untouched; only update review_status
    seg.review_status = new_status
    db.add(review)

    if resolved_case_id is not None:
        ev_type = (
            "assessment_approved"
            if decision == "accept"
            else "segmentation_edited"
            if decision == "edit"
            else "prediction_reviewed"
        )
        db.add(
            TimelineEvent(
                case_id=resolved_case_id,
                event_type=ev_type,
                title=f"Clinician Review: {decision.upper()}",
                description=(
                    f"{payload.clinician_notes or 'Reviewed'} "
                    f"(Original AI preserved; adjusted_mask={'yes' if adjusted_mask_path else 'no'})"
                ),
                actor=payload.reviewer_name,
            )
        )
    db.commit()
    db.refresh(review)
    return review
