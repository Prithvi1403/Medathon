"""Patient cases router with enriched summary and retention/deletion controls."""

from pathlib import Path
import shutil
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.logging import logger
from app.db.database import get_db
from app.db.models import ImagingStudy, PatientCase, Segmentation, TimelineEvent
from app.imaging.upload_processor import sanitize_token
from app.schemas.domain import PatientCaseCreate, PatientCaseDetailOut, PatientCaseOut

router = APIRouter(prefix="/cases", tags=["cases"])


@router.get("", response_model=List[PatientCaseOut])
def list_cases(db: Session = Depends(get_db)) -> list[PatientCase]:
    return db.query(PatientCase).order_by(PatientCase.id.asc()).all()


@router.get("/summary")
def list_cases_summary(db: Session = Depends(get_db)) -> list[dict]:
    """Return case management list with sequences, segmentation, 3D model, and review status."""
    cases = db.query(PatientCase).options(joinedload(PatientCase.studies)).order_by(PatientCase.id.asc()).all()
    data_dir = Path(settings.DATA_DIR)
    out = []
    for c in cases:
        mri_studies = [s for s in c.studies if s.modality == "MRI"]
        study_ids = [s.id for s in c.studies]
        segs = (
            db.query(Segmentation).filter(Segmentation.study_id.in_(study_ids)).all()
            if study_ids
            else []
        )
        has_valid_seg = any(s.mask_file_path and Path(s.mask_file_path).exists() for s in segs)

        bucket = "synthetic_demo" if c.is_synthetic else "public_datasets"
        models_dir = data_dir / bucket / sanitize_token(c.case_code) / "models"
        has_3d = models_dir.exists() and (
            any(models_dir.glob("*.glb")) or any(models_dir.glob("*.gltf"))
        )

        proc_statuses = [s.processing_status for s in mri_studies]
        out.append(
            {
                "id": c.id,
                "case_code": c.case_code,
                "display_name": c.display_name,
                "age_years": c.age_years,
                "sex": c.sex,
                "scan_date": c.scan_date,
                "primary_region": c.primary_region,
                "status": c.status,
                "review_status": c.review_status,
                "data_source": c.data_source,
                "is_synthetic": c.is_synthetic,
                "created_at": c.created_at.isoformat(),
                "sequences": [s.sequence_name for s in mri_studies],
                "processing_status": proc_statuses[-1] if proc_statuses else "no_imaging_uploaded",
                "segmentation_status": (
                    segs[-1].review_status if has_valid_seg else "not_segmented"
                ),
                "has_3d_model": has_3d,
            }
        )
    return out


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
    safe_code = sanitize_token(payload.case_code, "")
    if not safe_code:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid case code")
    existing = db.query(PatientCase).filter(PatientCase.case_code == safe_code).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Case code already exists")

    data = payload.model_dump()
    data["case_code"] = safe_code
    case = PatientCase(**data)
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
    logger.info("Created patient case id=%s code=%s", case.id, case.case_code)
    return case


@router.delete("/{case_id}")
def delete_case(case_id: int, db: Session = Depends(get_db)) -> dict:
    """Delete a patient case and its locally stored imaging files (retention control)."""
    case = db.query(PatientCase).filter(PatientCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    code = case.case_code
    bucket = "synthetic_demo" if case.is_synthetic else "public_datasets"
    case_dir = Path(settings.DATA_DIR) / bucket / sanitize_token(code)
    if case_dir.exists() and case_dir.is_dir():
        shutil.rmtree(case_dir, ignore_errors=True)

    db.delete(case)
    db.commit()
    logger.info("Deleted patient case id=%s code=%s", case_id, code)
    return {"deleted": True, "case_id": case_id, "case_code": code}
