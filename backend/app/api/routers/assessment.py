"""Tumour assessment router with per-frame metrics and temporal comparison."""

from typing import List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.assessment_engine.engine import compute_temporal_comparison
from app.db.database import get_db
from app.db.models import Assessment, FrameAssessment
from app.schemas.domain import AssessmentOut

router = APIRouter(prefix="/assessment", tags=["assessment"])


@router.get("", response_model=List[AssessmentOut])
def list_assessments(case_id: Optional[int] = None, db: Session = Depends(get_db)) -> list[Assessment]:
    query = db.query(Assessment)
    if case_id is not None:
        query = query.filter(Assessment.case_id == case_id)
    return query.order_by(Assessment.id.asc()).all()


@router.get("/frames")
def list_frame_assessments(limit: int = 25, db: Session = Depends(get_db)) -> dict:
    """Return per-frame ultrasound assessments and temporal comparison across frames."""
    rows = (
        db.query(FrameAssessment)
        .order_by(FrameAssessment.id.desc())
        .limit(limit)
        .all()
    )
    ordered = list(reversed(rows))
    serialized = [
        {
            "id": r.id,
            "case_id": r.case_id,
            "source_frame": r.source_frame,
            "timestamp_iso": r.timestamp_iso,
            "is_synthetic": r.is_synthetic,
            "detection_status": r.detection_status,
            "detection_label": r.detection_label,
            "review_status": r.review_status,
            "pixel_area": r.pixel_area,
            "pixel_dimensions": r.pixel_dimensions,
            "physical_area_mm2": r.physical_area_mm2,
            "physical_dimensions_mm": r.physical_dimensions_mm,
            "measurement_availability": r.measurement_availability,
            "volume_cm3": r.volume_cm3,
            "volume_availability": r.volume_availability,
            "image_quality": r.image_quality,
            "uncertainty": r.uncertainty,
            "model_version": r.model_version,
            "caveat": r.caveat,
        }
        for r in ordered
    ]
    temporal = compute_temporal_comparison(serialized)
    return {
        "latest": serialized[-1] if serialized else None,
        "frames": serialized,
        "temporal_comparison": temporal,
    }
