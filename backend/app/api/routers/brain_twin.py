"""3D Brain Twin GLB/GLTF model discovery and serving router."""

from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import PatientCase, TimelineEvent
from app.imaging.demo_assets import ensure_tt001_demo_assets

router = APIRouter(prefix="/brain-twin", tags=["brain-twin"])


def _find_case_model(case: PatientCase) -> Optional[Path]:
    data_dir = Path(settings.DATA_DIR)
    bucket = "synthetic_demo" if case.is_synthetic else "public_datasets"
    models_dir = data_dir / bucket / case.case_code / "models"
    if case.case_code == "TT-001" and not models_dir.exists():
        ensure_tt001_demo_assets(data_dir)
    if not models_dir.exists():
        return None
    for ext in ("*.glb", "*.gltf"):
        found = sorted(models_dir.glob(ext))
        if found:
            return found[0]
    return None


@router.get("/{case_id}")
def get_brain_twin_info(case_id: int, db: Session = Depends(get_db)) -> dict:
    """Return 3D model availability, provenance, and download URL for a case."""
    case = db.query(PatientCase).filter(PatientCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    model_path = _find_case_model(case)
    if model_path is None:
        return {
            "case_id": case.id,
            "case_code": case.case_code,
            "has_model": False,
            "is_synthetic": case.is_synthetic,
            "data_source": case.data_source,
            "model_url": None,
            "file_name": None,
            "format": None,
            "message": "No 3D GLB/GLTF surface model prepared for this case.",
        }

    return {
        "case_id": case.id,
        "case_code": case.case_code,
        "has_model": True,
        "is_synthetic": case.is_synthetic,
        "data_source": case.data_source,
        "model_url": f"/api/brain-twin/{case.id}/model",
        "file_name": model_path.name,
        "format": model_path.suffix.lstrip(".").upper(),
        "preparation_tool": "3D Slicer / NIfTI Marching Cubes Exporter",
    }


@router.get("/{case_id}/model")
def download_brain_twin_model(case_id: int, db: Session = Depends(get_db)) -> FileResponse:
    """Serve the case-specific GLB/GLTF 3D model."""
    case = db.query(PatientCase).filter(PatientCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    model_path = _find_case_model(case)
    if model_path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No 3D model found for case {case.case_code}",
        )

    media_type = (
        "model/gltf-binary" if model_path.suffix.lower() == ".glb" else "model/gltf+json"
    )
    db.add(
        TimelineEvent(
            case_id=case.id,
            event_type="3d_model_loaded",
            title=f"3D Brain Twin Loaded ({model_path.name})",
            description="Case-specific GLB/GLTF surface model served to 3D viewer.",
            actor="brain_twin_viewer",
        )
    )
    db.commit()
    return FileResponse(path=str(model_path), media_type=media_type, filename=model_path.name)
