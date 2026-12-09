"""Intraoperative Ultrasound router, frame rendering, AI inference & adapter registry."""

import base64
from datetime import datetime, timezone
import io
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
import numpy as np
from PIL import Image
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.ultrasound.config import UltrasoundSegmentationConfig
from app.ai.ultrasound.inference import _encode_png_b64, run_ultrasound_inference
from app.ai.ultrasound.preprocessing import preprocess_ultrasound_frame
from app.core.config import settings
from app.db.database import get_db
from app.db.models import AIModel, ImagingStudy, Segmentation, TimelineEvent
from app.imaging.demo_assets import ensure_tt001_demo_assets
from app.imaging.ultrasound_loader import load_ultrasound_image, read_dataset_manifest
from app.schemas.domain import ImagingStudyOut

router = APIRouter(prefix="/ultrasound", tags=["ultrasound"])


def _get_manifest() -> dict:
    data_dir = Path(settings.DATA_DIR)
    manifest_path = data_dir / "manifests" / "tt001_manifest.json"
    if not manifest_path.exists():
        return ensure_tt001_demo_assets(data_dir)
    return read_dataset_manifest(manifest_path)


@router.get("/studies", response_model=List[ImagingStudyOut])
def list_ultrasound_studies(case_id: Optional[int] = None, db: Session = Depends(get_db)) -> list[ImagingStudy]:
    query = db.query(ImagingStudy).filter(ImagingStudy.modality == "ULTRASOUND")
    if case_id is not None:
        query = query.filter(ImagingStudy.case_id == case_id)
    return query.order_by(ImagingStudy.id.asc()).all()


@router.get("/studies/{study_id}/metadata")
def get_ultrasound_metadata(study_id: int, db: Session = Depends(get_db)) -> dict:
    study = (
        db.query(ImagingStudy)
        .filter(ImagingStudy.id == study_id, ImagingStudy.modality == "ULTRASOUND")
        .first()
    )
    if not study:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ultrasound study not found")
    if not study.file_path or not Path(study.file_path).exists():
        return {
            "study_id": study.id,
            "data_available": False,
            "data_source": study.data_source,
            "is_synthetic": study.is_synthetic,
            "message": "No local ultrasound file attached to this study.",
        }
    meta = load_ultrasound_image(Path(study.file_path))
    return {
        "study_id": study.id,
        "data_available": True,
        "data_source": study.data_source,
        "is_synthetic": study.is_synthetic,
        **meta,
    }


@router.get("/manifest")
def get_ultrasound_manifest() -> dict:
    return {"available": True, **_get_manifest()}


@router.get("/frames")
def list_ultrasound_frames() -> dict:
    manifest = _get_manifest()
    frames = manifest.get("ultrasound", {}).get("frames", [])
    return {
        "case_code": manifest.get("case_code"),
        "is_synthetic": manifest.get("is_synthetic", True),
        "temporal_type": manifest.get("ultrasound", {}).get("temporal_type", "independent_frames"),
        "frames": [
            {
                "frame_index": f["frame_index"],
                "file_name": Path(f["image_path"]).name,
            }
            for f in frames
        ],
    }


@router.get("/frames/{frame_idx}/render")
def render_ultrasound_frame(frame_idx: int) -> dict:
    manifest = _get_manifest()
    frames = manifest.get("ultrasound", {}).get("frames", [])
    match = next((f for f in frames if f["frame_index"] == frame_idx), None)
    if not match:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Frame {frame_idx} not found")

    prep = preprocess_ultrasound_frame(Path(match["image_path"]))
    orig_b64 = _encode_png_b64(Image.fromarray(prep["display_u8"], mode="L"))
    return {
        "frame_index": frame_idx,
        "is_synthetic": manifest.get("is_synthetic", True),
        "original_png_base64": orig_b64,
    }


@router.post("/frames/{frame_idx}/segment")
def segment_ultrasound_frame(frame_idx: int, db: Session = Depends(get_db)) -> dict:
    """Run dedicated PyTorch 2D U-Net inference on an ultrasound frame."""
    manifest = _get_manifest()
    frames = manifest.get("ultrasound", {}).get("frames", [])
    match = next((f for f in frames if f["frame_index"] == frame_idx), None)
    if not match:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Frame {frame_idx} not found")

    data_dir = Path(settings.DATA_DIR)
    out_mask_path = data_dir / "segmentations" / "ultrasound" / f"frame_{frame_idx:03d}_ai_mask.png"
    cfg = UltrasoundSegmentationConfig()
    checkpoint_path = cfg.default_checkpoint_path(data_dir)

    result = run_ultrasound_inference(
        image_path=Path(match["image_path"]),
        output_mask_path=out_mask_path,
        cfg=cfg,
        checkpoint_path=checkpoint_path,
    )

    us_model = db.query(AIModel).filter(AIModel.input_modality == "ULTRASOUND").first()
    if us_model:
        us_model.model_version = cfg.model_version
        us_model.status = "loaded_cpu" if cfg.device == "cpu" else "loaded_cuda"
        us_model.inference_mode = result["inference_type"]

    us_study = db.query(ImagingStudy).filter(ImagingStudy.modality == "ULTRASOUND").order_by(ImagingStudy.id.desc()).first()
    seg_id = None
    if us_study:
        seg = Segmentation(
            study_id=us_study.id,
            model_id=us_model.id if us_model else None,
            inference_type=result["inference_type"],
            mask_file_path=result["mask_path"],
            suspected_region_detected=result["suspected_region_detected"],
            confidence_score=None,
            uncertainty_note=result["uncertainty"]["uncertainty_note"],
            review_status="unreviewed",
        )
        db.add(seg)
        db.flush()
        seg_id = seg.id
        db.add(
            TimelineEvent(
                case_id=us_study.case_id,
                event_type="ai_run",
                title=f"Ultrasound AI Segmentation (Frame {frame_idx})",
                description=(
                    f"Model: {result['model_name']} v{result['model_version']} | "
                    f"Quality: {result['quality']['image_quality']} | "
                    f"Time: {result['processing_time_ms']} ms"
                ),
                actor="ultrasound_ai_pipeline",
            )
        )
        db.commit()

    return {
        "frame_index": frame_idx,
        "segmentation_id": seg_id,
        "review_status": "unreviewed",
        **result,
    }


@router.get("/adapters")
def list_input_adapters() -> dict:
    """Report supported ultrasound input adapter interfaces (software-only)."""
    from app.ultrasound_input.simulated import SimulatedInputAdapter

    sim = SimulatedInputAdapter(Path(settings.DATA_DIR))
    return {
        "active_adapter": "SimulatedInputAdapter",
        "hardware_connected": False,
        "sequences": sim.list_sequences(),
        "adapters": [
            {
                "name": "SimulatedInputAdapter",
                "status": "active_websocket_simulation",
                "description": "Plays ordered demonstration ultrasound sequences with start/pause/resume/stop/step via WebSocket.",
            },
            {
                "name": "ExternalVideoInputAdapter",
                "status": "interface_only",
                "description": "Future frame-grabber / DICOM-stream adapter interface.",
            },
            {
                "name": "DeviceSDKInputAdapter",
                "status": "interface_only",
                "description": "Future OEM ultrasound probe SDK integration interface.",
            },
            {
                "name": "OpenIGTLinkInputAdapter",
                "status": "interface_only",
                "description": "Future OpenIGTLink live ultrasound video & probe tracking interface.",
            },
        ],
    }


class BaselineComparisonCreate(BaseModel):
    baseline_sequence_id: str
    baseline_frame_index: int
    comparison_sequence_id: str
    comparison_frame_index: int
    reviewer_name: str
    notes: str = ""


@router.get("/frame-snapshot/{sequence_id}/{frame_index}")
def get_ultrasound_frame_snapshot(sequence_id: str, frame_index: int) -> dict:
    """Load a single frame snapshot + expert annotation using the bounded LRU cache."""
    from app.ai.ultrasound.quality import assess_ultrasound_quality
    from app.ultrasound_input.processor import get_cached_display_pair
    from app.ultrasound_input.simulated import SimulatedInputAdapter

    sim = SimulatedInputAdapter(Path(settings.DATA_DIR))
    sim.select_sequence(sequence_id)
    frame = sim.read_frame(frame_index)
    prep, cache_hit = get_cached_display_pair(frame.image_path, frame.expert_mask_path)
    quality = assess_ultrasound_quality(prep["raw"])
    return {
        "sequence_id": sequence_id,
        "frame_index": frame_index,
        "file_name": frame.image_path.name,
        "is_synthetic": frame.is_synthetic,
        "dataset_name": frame.dataset_name,
        "dimensions_px": prep["orig_dimensions_px"],
        "image_quality": quality["image_quality"],
        "cache_hit": cache_hit,
        "original_png_base64": prep["display_png_base64"],
        "expert_available": prep["expert_available"],
        "expert_pixel_area": prep["expert_pixel_area"],
        "expert_mask_png_base64": prep["expert_mask_png_base64"],
        "expert_contour_png_base64": prep["expert_contour_png_base64"],
    }


@router.post("/baseline-comparison", status_code=status.HTTP_201_CREATED)
def save_baseline_comparison(
    payload: BaselineComparisonCreate,
    db: Session = Depends(get_db),
) -> dict:
    """Save a Baseline vs. Comparison record and log to the surgical timeline."""
    from app.db.models import PatientCase

    case = db.query(PatientCase).filter(PatientCase.case_code == "TT-001").first()
    if case:
        db.add(
            TimelineEvent(
                case_id=case.id,
                event_type="baseline_vs_comparison_saved",
                title="Baseline vs. Cavity Comparison Saved",
                description=(
                    f"Baseline: {payload.baseline_sequence_id} F{payload.baseline_frame_index + 1} vs "
                    f"{payload.comparison_sequence_id} F{payload.comparison_frame_index + 1}. "
                    f"Notes: {payload.notes or 'None'}"
                ),
                actor=payload.reviewer_name,
            )
        )
        db.commit()
    return {
        "saved": True,
        "baseline": f"{payload.baseline_sequence_id}#{payload.baseline_frame_index + 1}",
        "comparison": f"{payload.comparison_sequence_id}#{payload.comparison_frame_index + 1}",
        "caveat": "Independent frames do not prove residual cancer or successful tumour removal.",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


class UltrasoundAnnotationCreate(BaseModel):
    sequence_id: str
    frame_index: int
    frame_id: str
    decision: str  # accept | edit | reject
    reviewer_name: str
    notes: str = ""
    edited_mask_base64: Optional[str] = None


@router.get("/download/{sequence_id}/{frame_index}")
def download_original_ultrasound_png(sequence_id: str, frame_index: int) -> Response:
    """Export original grayscale ultrasound frame PNG (permitted under CC BY 4.0 / demo)."""
    from app.ai.ultrasound.preprocessing import load_raw_ultrasound_2d
    from app.ultrasound_input.simulated import SimulatedInputAdapter

    sim = SimulatedInputAdapter(Path(settings.DATA_DIR))
    sim.select_sequence(sequence_id)
    frame = sim.read_frame(frame_index)
    raw = load_raw_ultrasound_2d(frame.image_path)
    if frame.image_path.name.endswith(".nii.gz") or frame.image_path.suffix.lower() == ".nii":
        raw = raw.T
    vmin, vmax = float(np.min(raw)), float(np.max(raw))
    u8 = ((raw - vmin) / max(vmax - vmin, 1e-6) * 255.0).clip(0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(u8, mode="L").save(buf, format="PNG")
    out_name = f"{frame.image_path.stem.replace('.nii', '')}.png"
    return Response(
        content=buf.getvalue(),
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="{out_name}"'},
    )


@router.post("/annotation", status_code=status.HTTP_201_CREATED)
def save_ultrasound_clinician_annotation(
    payload: UltrasoundAnnotationCreate,
    db: Session = Depends(get_db),
) -> dict:
    """Save clinician-edited ultrasound annotation separately, preserving expert/AI masks."""
    from app.db.models import ClinicianReview, PatientCase, Segmentation

    saved_path: Optional[str] = None
    if payload.edited_mask_base64:
        b64_str = payload.edited_mask_base64.split(",")[-1]
        raw_bytes = base64.b64decode(b64_str)
        ts_tag = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        out_path = (
            Path(settings.DATA_DIR)
            / "segmentations"
            / "clinician_edits"
            / f"ius_{payload.sequence_id}_f{payload.frame_index}_{ts_tag}.png"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(raw_bytes)
        saved_path = str(out_path)

    seg = db.query(Segmentation).order_by(Segmentation.id.desc()).first()
    case = db.query(PatientCase).filter(PatientCase.case_code == "TT-001").first()
    review_id = None
    if seg:
        rev = ClinicianReview(
            segmentation_id=seg.id,
            case_id=case.id if case else None,
            source_image=f"{payload.sequence_id} frame {payload.frame_index + 1}",
            frame_id=payload.frame_id,
            model_version="Expert Reference / iUS Workstation",
            decision=payload.decision,
            review_status=f"ius_{payload.decision}",
            reviewer_name=payload.reviewer_name,
            original_ai_summary="Original expert annotation & AI state preserved untouched",
            clinician_edits_summary=(
                "Clinician iUS brush/eraser mask saved separately" if saved_path else payload.notes
            ),
            clinician_adjusted_mask_path=saved_path,
            clinician_notes=payload.notes,
            spatial_mapping_approved=False,
        )
        db.add(rev)
        if case:
            db.add(
                TimelineEvent(
                    case_id=case.id,
                    event_type="segmentation_edited" if saved_path else "prediction_reviewed",
                    title=f"iUS Clinician {payload.decision.upper()} ({payload.sequence_id})",
                    description=payload.notes or f"Frame {payload.frame_index + 1} reviewed.",
                    actor=payload.reviewer_name,
                )
            )
        db.commit()
        db.refresh(rev)
        review_id = rev.id

    return {
        "review_id": review_id,
        "decision": payload.decision,
        "clinician_adjusted_mask_path": saved_path,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
