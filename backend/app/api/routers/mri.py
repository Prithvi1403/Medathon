"""Preoperative MRI workspace, slice rendering, and AI segmentation router."""

import base64
import io
from pathlib import Path
from typing import List, Optional
import nibabel as nib
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from PIL import Image
import SimpleITK as sitk
from sqlalchemy.orm import Session

from app.ai.mri.config import MRISegmentationConfig
from app.ai.mri.model import run_mri_inference
from app.core.config import settings
from app.core.logging import logger
from app.db.database import get_db
from app.db.models import AIModel, ImagingStudy, PatientCase, Segmentation, TimelineEvent
from app.imaging.mesh_exporter import export_nifti_phantom_to_glb
from app.imaging.mri_loader import discover_mri_files, load_nifti_volume
from app.imaging.upload_processor import process_uploaded_imaging, sanitize_token
from app.schemas.domain import ImagingStudyOut

router = APIRouter(prefix="/mri", tags=["mri"])


@router.get("/studies", response_model=List[ImagingStudyOut])
def list_mri_studies(case_id: Optional[int] = None, db: Session = Depends(get_db)) -> list[ImagingStudy]:
    query = db.query(ImagingStudy).filter(ImagingStudy.modality == "MRI")
    if case_id is not None:
        query = query.filter(ImagingStudy.case_id == case_id)
    return query.order_by(ImagingStudy.id.asc()).all()


@router.get("/studies/{study_id}/metadata")
def get_mri_metadata(study_id: int, db: Session = Depends(get_db)) -> dict:
    study = (
        db.query(ImagingStudy)
        .filter(ImagingStudy.id == study_id, ImagingStudy.modality == "MRI")
        .first()
    )
    if not study:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="MRI study not found")
    if not study.file_path or not Path(study.file_path).exists():
        return {
            "study_id": study.id,
            "data_available": False,
            "data_source": study.data_source,
            "is_synthetic": study.is_synthetic,
            "message": "No local MRI volume file attached to this study.",
        }
    meta = load_nifti_volume(Path(study.file_path))
    return {
        "study_id": study.id,
        "data_available": True,
        "data_source": study.data_source,
        "is_synthetic": study.is_synthetic,
        **meta,
    }


@router.get("/studies/{study_id}/slice/{slice_idx}")
def get_mri_slice(study_id: int, slice_idx: int, db: Session = Depends(get_db)) -> dict:
    """Return axial MRI slice PNG (base64) and latest segmentation overlay if available."""
    study = (
        db.query(ImagingStudy)
        .filter(ImagingStudy.id == study_id, ImagingStudy.modality == "MRI")
        .first()
    )
    if not study or not study.file_path or not Path(study.file_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="MRI volume file not available")

    vol = np.asarray(nib.load(study.file_path).dataobj, dtype=np.float32)
    if vol.ndim == 4:
        vol = vol[..., 0]
    max_slices = vol.shape[2]
    clamped = max(0, min(slice_idx, max_slices - 1))
    slc = vol[:, :, clamped]

    vmin, vmax = float(np.min(vol)), float(np.max(vol))
    norm = ((slc - vmin) / max(vmax - vmin, 1e-6) * 255.0).clip(0, 255).astype(np.uint8)
    img_buf = io.BytesIO()
    Image.fromarray(norm, mode="L").save(img_buf, format="PNG")
    mri_b64 = base64.b64encode(img_buf.getvalue()).decode("ascii")

    # Check latest segmentation for this study
    latest_seg = (
        db.query(Segmentation)
        .filter(Segmentation.study_id == study.id)
        .order_by(Segmentation.id.desc())
        .first()
    )
    overlay_b64 = None
    if latest_seg and latest_seg.mask_file_path and Path(latest_seg.mask_file_path).exists():
        mask_vol = np.asarray(nib.load(latest_seg.mask_file_path).dataobj)
        if mask_vol.shape[:3] == vol.shape[:3]:
            mslc = mask_vol[:, :, clamped]
            rgba = np.zeros((mslc.shape[0], mslc.shape[1], 4), dtype=np.uint8)
            # Label 1 (NCR/NET): amber, Label 2 (ED): cyan, Label 4 (ET): rose-red
            rgba[mslc == 1] = [245, 158, 11, 150]
            rgba[mslc == 2] = [34, 211, 238, 130]
            rgba[mslc == 4] = [244, 63, 94, 175]
            rgba[(mslc > 0) & (mslc != 1) & (mslc != 2) & (mslc != 4)] = [59, 130, 246, 140]
            ov_buf = io.BytesIO()
            Image.fromarray(rgba, mode="RGBA").save(ov_buf, format="PNG")
            overlay_b64 = base64.b64encode(ov_buf.getvalue()).decode("ascii")

    return {
        "study_id": study.id,
        "slice_idx": clamped,
        "max_slices": max_slices,
        "mri_png_base64": mri_b64,
        "overlay_png_base64": overlay_b64,
        "segmentation_id": latest_seg.id if latest_seg else None,
        "inference_type": latest_seg.inference_type if latest_seg else None,
    }


@router.get("/studies/{study_id}/mpr")
def get_mri_mpr_slice(
    study_id: int,
    plane: str = Query(default="axial", pattern="^(axial|coronal|sagittal)$"),
    idx: Optional[int] = None,
    window_center: Optional[float] = None,
    window_width: Optional[float] = None,
    db: Session = Depends(get_db),
) -> dict:
    """Return Axial, Coronal, or Sagittal MRI slice + segmentation overlay PNGs with Window/Level."""
    study = (
        db.query(ImagingStudy)
        .filter(ImagingStudy.id == study_id, ImagingStudy.modality == "MRI")
        .first()
    )
    if not study or not study.file_path or not Path(study.file_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="MRI volume file not available")

    img_nib = nib.load(study.file_path)
    vol = np.asarray(img_nib.dataobj, dtype=np.float32)
    if vol.ndim == 4:
        vol = vol[..., 0]

    axis = 2 if plane == "axial" else 1 if plane == "coronal" else 0
    max_slices = vol.shape[axis]
    clamped = max(0, min(idx if idx is not None else max_slices // 2, max_slices - 1))

    def extract_2d(arr: np.ndarray) -> np.ndarray:
        if plane == "axial":
            return np.rot90(arr[:, :, clamped])
        if plane == "coronal":
            return np.rot90(arr[:, clamped, :])
        return np.rot90(arr[clamped, :, :])

    slc = extract_2d(vol)
    vmin, vmax = float(np.min(vol)), float(np.max(vol))
    if window_center is not None and window_width is not None and window_width > 0:
        low = window_center - window_width / 2.0
        high = window_center + window_width / 2.0
    else:
        low, high = vmin, vmax
    norm = ((slc - low) / max(high - low, 1e-6) * 255.0).clip(0, 255).astype(np.uint8)
    img_buf = io.BytesIO()
    Image.fromarray(norm, mode="L").save(img_buf, format="PNG")
    mri_b64 = base64.b64encode(img_buf.getvalue()).decode("ascii")

    latest_seg = (
        db.query(Segmentation)
        .filter(Segmentation.study_id == study.id)
        .order_by(Segmentation.id.desc())
        .first()
    )
    overlay_b64 = None
    if latest_seg and latest_seg.mask_file_path and Path(latest_seg.mask_file_path).exists():
        mask_vol = np.asarray(nib.load(latest_seg.mask_file_path).dataobj)
        if mask_vol.shape[:3] == vol.shape[:3]:
            mslc = extract_2d(mask_vol)
            rgba = np.zeros((mslc.shape[0], mslc.shape[1], 4), dtype=np.uint8)
            rgba[mslc == 1] = [142, 48, 45, 190]
            rgba[mslc == 2] = [214, 162, 74, 130]
            rgba[mslc == 4] = [208, 70, 66, 185]
            rgba[(mslc > 0) & (mslc != 1) & (mslc != 2) & (mslc != 4)] = [208, 70, 66, 160]
            ov_buf = io.BytesIO()
            Image.fromarray(rgba, mode="RGBA").save(ov_buf, format="PNG")
            overlay_b64 = base64.b64encode(ov_buf.getvalue()).decode("ascii")

    return {
        "study_id": study.id,
        "plane": plane,
        "slice_idx": clamped,
        "max_slices": max_slices,
        "orientation": study.orientation or "".join(nib.aff2axcodes(img_nib.affine)),
        "intensity_min": round(vmin, 2),
        "intensity_max": round(vmax, 2),
        "mri_png_base64": mri_b64,
        "overlay_png_base64": overlay_b64,
    }


@router.post("/studies/{study_id}/segment")
def run_mri_segmentation(study_id: int, db: Session = Depends(get_db)) -> dict:
    """Run the dedicated MONAI 3D U-Net MRI segmentation pipeline on a study."""
    study = (
        db.query(ImagingStudy)
        .filter(ImagingStudy.id == study_id, ImagingStudy.modality == "MRI")
        .first()
    )
    if not study:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="MRI study not found")
    if not study.file_path or not Path(study.file_path).exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MRI study has no local NIfTI volume file to segment.",
        )

    data_dir = Path(settings.DATA_DIR)
    out_mask_path = data_dir / "segmentations" / "mri" / f"study_{study.id}_ai_seg.nii.gz"
    cfg = MRISegmentationConfig()
    checkpoint_path = cfg.default_checkpoint_path(data_dir)

    result = run_mri_inference(
        nifti_path=Path(study.file_path),
        output_mask_path=out_mask_path,
        cfg=cfg,
        checkpoint_path=checkpoint_path,
    )

    mri_model = db.query(AIModel).filter(AIModel.input_modality == "MRI").first()
    if mri_model:
        mri_model.model_version = cfg.model_version
        mri_model.status = "loaded_cpu" if cfg.device == "cpu" else "loaded_cuda"
        mri_model.inference_mode = result["inference_type"]

    seg = Segmentation(
        study_id=study.id,
        model_id=mri_model.id if mri_model else None,
        inference_type=result["inference_type"],
        mask_file_path=result["segmentation_path"],
        suspected_region_detected=len(result["available_tumour_labels"]) > 0,
        confidence_score=None,
        uncertainty_note=(
            "Trained checkpoint inference."
            if result["is_trained"]
            else "Untrained MONAI 3D U-Net architecture demo (no trained weights loaded)."
        ),
        review_status="pending_review",
    )
    db.add(seg)
    db.flush()

    db.add(
        TimelineEvent(
            case_id=study.case_id,
            event_type="ai_run",
            title=f"MRI AI Segmentation ({result['model_name']})",
            description=(
                f"Status: {result['inference_status']} | Time: {result['processing_time_ms']} ms | "
                f"Device: {result['device']}"
            ),
            actor="mri_ai_pipeline",
        )
    )
    db.commit()
    db.refresh(seg)

    return {
        "segmentation_id": seg.id,
        "segmentation_reference": result["segmentation_path"],
        "model_name": result["model_name"],
        "model_version": result["model_version"],
        "processing_time_ms": result["processing_time_ms"],
        "available_tumour_labels": result["available_tumour_labels"],
        "inference_status": result["inference_status"],
        "inference_type": result["inference_type"],
        "is_trained": result["is_trained"],
        "device": result["device"],
        "preprocessing": result["preprocessing"],
    }


@router.get("/discover")
def discover_mri_assets() -> dict:
    """Discover NIfTI and DICOM MRI assets in the workspace data directory."""
    data_dir = Path(settings.DATA_DIR)
    return {
        "synthetic_demo": discover_mri_files(data_dir / "synthetic_demo"),
        "public_datasets": discover_mri_files(data_dir / "public_datasets"),
    }


@router.post("/cases/{case_id}/upload")
async def upload_preoperative_mri(
    case_id: int,
    sequence_name: str = Form(default="T1c"),
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
) -> dict:
    """Upload NIfTI, NRRD, DICOM series/ZIP, or 2D preview for a patient case."""
    case = db.query(PatientCase).filter(PatientCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    uploaded_pairs: List[tuple[str, bytes]] = []
    for f in files:
        uploaded_pairs.append((f.filename or "upload.bin", await f.read()))

    try:
        proc = process_uploaded_imaging(
            data_dir=Path(settings.DATA_DIR),
            case_code=case.case_code,
            sequence_name=sequence_name,
            uploaded_files=uploaded_pairs,
            is_synthetic=case.is_synthetic,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    study = ImagingStudy(
        case_id=case.id,
        modality="MRI",
        sequence_name=sequence_name,
        file_path=proc["file_path"],
        original_file_path=proc["original_file_path"],
        file_format=proc["file_format"],
        processing_status=proc["processing_status"],
        orientation=proc["orientation"],
        origin_mm=proc["origin_mm"],
        spatial_calibrated=proc["spatial_calibrated"],
        voxel_spacing_mm=proc["voxel_spacing_mm"],
        dimensions=proc["dimensions"],
        data_source=case.data_source,
        is_synthetic=case.is_synthetic,
    )
    db.add(study)
    db.flush()
    db.add(
        TimelineEvent(
            case_id=case.id,
            event_type="mri_loaded",
            title=f"Preoperative {sequence_name} Uploaded ({proc['file_format']})",
            description=f"Dimensions: {proc['dimensions']} | Spacing: {proc['voxel_spacing_mm']}",
            actor="clinician_upload",
        )
    )
    db.commit()
    db.refresh(study)
    logger.info("Uploaded MRI study id=%s for case_id=%s format=%s", study.id, case.id, proc["file_format"])
    return {"study": ImagingStudyOut.model_validate(study).model_dump(), **proc}


@router.post("/studies/{study_id}/import-mask")
async def import_segmentation_mask(
    study_id: int,
    mask_file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    """Import an existing 3D segmentation mask (.nii, .nii.gz, .nrrd) aligned with an MRI study."""
    study = (
        db.query(ImagingStudy)
        .filter(ImagingStudy.id == study_id, ImagingStudy.modality == "MRI")
        .first()
    )
    if not study or not study.file_path or not Path(study.file_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="3D MRI study volume not found")

    mri_img = nib.load(study.file_path)
    mri_shape = tuple(int(s) for s in mri_img.shape[:3])

    data_dir = Path(settings.DATA_DIR)
    seg_dir = data_dir / "segmentations" / "imported"
    seg_dir.mkdir(parents=True, exist_ok=True)
    safe_name = sanitize_token(mask_file.filename or f"study_{study.id}_mask.nii.gz")
    raw_path = seg_dir / f"study_{study.id}_{safe_name}"
    raw_path.write_bytes(await mask_file.read())

    if raw_path.suffix.lower() in {".nrrd", ".nhdr"}:
        sitk_m = sitk.ReadImage(str(raw_path))
        proc_mask_path = seg_dir / f"study_{study.id}_imported_mask.nii.gz"
        sitk.WriteImage(sitk_m, str(proc_mask_path))
    else:
        proc_mask_path = raw_path

    try:
        m_img = nib.load(str(proc_mask_path))
        m_shape = tuple(int(s) for s in m_img.shape[:3])
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid segmentation mask file: {exc}") from exc

    if m_shape != mri_shape:
        raise HTTPException(
            status_code=400,
            detail=f"Mask dimensions {m_shape} do not match MRI volume dimensions {mri_shape}.",
        )

    seg = Segmentation(
        study_id=study.id,
        model_id=None,
        inference_type="clinician_imported_mask",
        mask_file_path=str(proc_mask_path),
        suspected_region_detected=bool(np.any(np.asarray(m_img.dataobj) > 0)),
        uncertainty_note="Imported external segmentation mask.",
        review_status="pending_review",
    )
    db.add(seg)
    db.flush()
    db.add(
        TimelineEvent(
            case_id=study.case_id,
            event_type="mri_loaded",
            title=f"Segmentation Mask Imported (Study #{study.id})",
            description=f"Shape {m_shape} validated against MRI.",
            actor="clinician_import",
        )
    )
    db.commit()
    db.refresh(seg)
    return {"segmentation_id": seg.id, "mask_file_path": seg.mask_file_path, "shape": list(m_shape)}


@router.post("/studies/{study_id}/reconstruct-3d")
def reconstruct_3d_brain_twin_from_study(study_id: int, db: Session = Depends(get_db)) -> dict:
    """Generate patient-specific 3D Brain Twin GLB ONLY when a valid segmentation exists."""
    study = (
        db.query(ImagingStudy)
        .filter(ImagingStudy.id == study_id, ImagingStudy.modality == "MRI")
        .first()
    )
    if not study or not study.file_path or not Path(study.file_path).exists():
        raise HTTPException(status_code=404, detail="3D MRI volume not found for this study.")

    latest_seg = (
        db.query(Segmentation)
        .filter(Segmentation.study_id == study.id)
        .order_by(Segmentation.id.desc())
        .first()
    )
    if not latest_seg or not latest_seg.mask_file_path or not Path(latest_seg.mask_file_path).exists():
        raise HTTPException(
            status_code=400,
            detail="Cannot generate 3D Brain Twin: no valid segmentation mask exists for this MRI study.",
        )

    case = db.query(PatientCase).filter(PatientCase.id == study.case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    data_dir = Path(settings.DATA_DIR)
    bucket = "synthetic_demo" if case.is_synthetic else "public_datasets"
    models_dir = data_dir / bucket / sanitize_token(case.case_code) / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    glb_out = models_dir / f"{sanitize_token(case.case_code)}_brain_twin.glb"
    glb_high = models_dir / f"{sanitize_token(case.case_code)}_brain_twin_high.glb"

    meta = export_nifti_phantom_to_glb(
        Path(study.file_path),
        Path(latest_seg.mask_file_path),
        glb_out,
        is_synthetic=case.is_synthetic,
        smooth_iterations=6,
    )
    export_nifti_phantom_to_glb(
        Path(study.file_path),
        Path(latest_seg.mask_file_path),
        glb_high,
        is_synthetic=case.is_synthetic,
        smooth_iterations=12,
    )

    db.add(
        TimelineEvent(
            case_id=case.id,
            event_type="3d_model_loaded",
            title=f"3D Brain Twin Reconstructed ({case.case_code})",
            description=f"Generated {len(meta['structures'])} 3D structures from Study #{study.id}.",
            actor="reconstruction_pipeline",
        )
    )
    db.commit()
    return {"case_id": case.id, "case_code": case.case_code, "file_name": glb_out.name, "structures": meta["structures"]}
