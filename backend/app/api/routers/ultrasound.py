"""Intraoperative Ultrasound router, frame rendering, AI inference & adapter registry."""

from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from PIL import Image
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
        ],
    }
