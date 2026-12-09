"""3D Brain Twin GLB/GLTF model discovery, spatial metadata, and serving router."""

import json
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import ImagingStudy, PatientCase, TimelineEvent
from app.imaging.demo_assets import ensure_tt001_demo_assets
from app.imaging.mesh_exporter import export_nifti_phantom_to_glb
from app.imaging.mri_loader import load_nifti_volume, organize_mri_storage

router = APIRouter(prefix="/brain-twin", tags=["brain-twin"])


def _find_case_model(case: PatientCase, detail: str = "optimized") -> Optional[Path]:
    data_dir = Path(settings.DATA_DIR)
    bucket = "synthetic_demo" if case.is_synthetic else "public_datasets"
    models_dir = data_dir / bucket / case.case_code / "models"
    if case.case_code == "TT-001":
        anat_path = data_dir / "synthetic_demo" / "TT-001" / "mri" / "TT001_anatomy_synthetic_demo.nii.gz"
        if not models_dir.exists() or not anat_path.exists():
            ensure_tt001_demo_assets(data_dir)
    if not models_dir.exists():
        return None
    glbs = sorted(models_dir.glob("*.glb")) + sorted(models_dir.glob("*.gltf"))
    if not glbs:
        return None
    if detail == "high":
        high = [p for p in glbs if "_high" in p.stem]
        if high:
            return high[0]
    std = [p for p in glbs if "_high" not in p.stem]
    return std[0] if std else glbs[0]


@router.get("/{case_id}")
def get_brain_twin_info(case_id: int, db: Session = Depends(get_db)) -> dict:
    """Return 3D model availability, provenance, structure layers, and spatial metadata."""
    case = db.query(PatientCase).filter(PatientCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    model_path = _find_case_model(case, detail="optimized")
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
            "structures": [],
            "unsupported_structures": ["Cerebral Vasculature (requires angiography/MRA)"],
            "message": "No 3D GLB/GLTF surface model prepared for this case.",
        }

    meta_path = model_path.with_suffix(".meta.json")
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    high_path = _find_case_model(case, detail="high")

    return {
        "case_id": case.id,
        "case_code": case.case_code,
        "has_model": True,
        "is_synthetic": case.is_synthetic,
        "data_source": case.data_source,
        "model_url": f"/api/brain-twin/{case.id}/model",
        "high_detail_available": high_path is not None and high_path != model_path,
        "file_name": model_path.name,
        "format": model_path.suffix.lstrip(".").upper(),
        "preparation_tool": "3D Slicer / NIfTI Marching Cubes + Taubin Smoothing",
        "shape": meta.get("shape"),
        "voxel_spacing_mm": meta.get("voxel_spacing_mm"),
        "center_offset_mm": meta.get("center_offset_mm"),
        "scale_factor": meta.get("scale_factor"),
        "structures": meta.get("structures", []),
        "unsupported_structures": [
            "Cerebral Vasculature (no MRA/CTA angiography segmentation available)",
        ],
    }


@router.get("/{case_id}/model")
def download_brain_twin_model(
    case_id: int,
    detail: str = Query(default="optimized", pattern="^(optimized|high)$"),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Serve the case-specific GLB/GLTF 3D model."""
    case = db.query(PatientCase).filter(PatientCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    model_path = _find_case_model(case, detail=detail)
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
            description=f"Case-specific GLB surface ({detail} detail) served to 3D viewer.",
            actor="brain_twin_viewer",
        )
    )
    db.commit()
    return FileResponse(path=str(model_path), media_type=media_type, filename=model_path.name)


@router.post("/{case_id}/import-nifti")
async def import_mri_and_segmentation_nifti(
    case_id: int,
    mri_volume: UploadFile = File(...),
    segmentation_mask: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    """Import real de-identified MRI & segmentation NIfTI files and reconstruct 3D GLB."""
    case = db.query(PatientCase).filter(PatientCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    data_dir = Path(settings.DATA_DIR)
    mri_dir = organize_mri_storage(data_dir, case.case_code, is_synthetic=False)
    models_dir = data_dir / "public_datasets" / case.case_code / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    mri_out = mri_dir / (mri_volume.filename or f"{case.case_code}_mri.nii.gz")
    seg_out = mri_dir / (segmentation_mask.filename or f"{case.case_code}_seg.nii.gz")

    mri_out.write_bytes(await mri_volume.read())
    seg_out.write_bytes(await segmentation_mask.read())

    mri_meta = load_nifti_volume(mri_out)
    glb_out = models_dir / f"{case.case_code}_brain_twin.glb"
    glb_high = models_dir / f"{case.case_code}_brain_twin_high.glb"

    meta = export_nifti_phantom_to_glb(
        mri_out, seg_out, glb_out, is_synthetic=False, smooth_iterations=6
    )
    export_nifti_phantom_to_glb(
        mri_out, seg_out, glb_high, is_synthetic=False, smooth_iterations=12
    )

    case.is_synthetic = False
    case.data_source = "IMPORTED_MRI_NIFTI"
    db.add(
        ImagingStudy(
            case_id=case.id,
            modality="MRI",
            sequence_name=mri_out.name,
            file_path=str(mri_out),
            spatial_calibrated=True,
            voxel_spacing_mm=mri_meta["voxel_spacing_mm"],
            dimensions=mri_meta["dimensions"],
            data_source="IMPORTED_MRI_NIFTI",
            is_synthetic=False,
        )
    )
    db.add(
        TimelineEvent(
            case_id=case.id,
            event_type="mri_loaded",
            title=f"Imported MRI & Segmentation ({mri_out.name})",
            description=f"Reconstructed 3D Brain Twin GLB ({len(meta['structures'])} layers).",
            actor="clinician_import",
        )
    )
    db.commit()

    return {
        "case_id": case.id,
        "case_code": case.case_code,
        "is_synthetic": False,
        "data_source": case.data_source,
        "structures": meta["structures"],
        "file_name": glb_out.name,
    }
