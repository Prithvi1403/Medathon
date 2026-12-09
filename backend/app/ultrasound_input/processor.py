"""Hardware-agnostic ultrasound frame processor connecting adapters to 2D U-Net AI."""

from pathlib import Path
from typing import Any, Dict, Optional
from PIL import Image
from sqlalchemy.orm import Session

from app.ai.ultrasound.config import UltrasoundSegmentationConfig
from app.ai.ultrasound.inference import _encode_png_b64, run_ultrasound_inference
from app.ai.ultrasound.preprocessing import preprocess_ultrasound_frame
from app.ai.ultrasound.quality import assess_ultrasound_quality
from app.core.config import settings
from app.db.models import Assessment, PatientCase
from app.ultrasound_input.base import UltrasoundFrame


def process_ultrasound_frame(
    frame: UltrasoundFrame,
    run_ai: bool = True,
    include_original: bool = True,
    db: Optional[Session] = None,
) -> Dict[str, Any]:
    """Process a single UltrasoundFrame through validation, optional 2D U-Net AI, and assessment."""
    data_dir = Path(settings.DATA_DIR)
    cfg = UltrasoundSegmentationConfig()

    if not run_ai:
        prep = preprocess_ultrasound_frame(frame.image_path, target_size=cfg.target_size)
        quality = assess_ultrasound_quality(prep["raw"])
        payload: Dict[str, Any] = {
            "type": "frame_update",
            "frame_id": frame.frame_id,
            "sequence_id": frame.sequence_id,
            "frame_index": frame.frame_index,
            "total_frames": frame.total_frames,
            "timestamp_iso": frame.timestamp_iso,
            "source_label": frame.source_label,
            "is_synthetic": frame.is_synthetic,
            "is_simulated": frame.is_simulated,
            "is_ordered_demo_sequence": frame.is_ordered_demo_sequence,
            "processing_status": "frame_loaded_no_ai",
            "processing_time_ms": 0.0,
            "quality": quality,
            "prediction_status": "not_run",
        }
        if include_original:
            payload["original_png_base64"] = _encode_png_b64(Image.fromarray(prep["display_u8"], mode="L"))
        return payload

    out_mask_path = data_dir / "segmentations" / "ultrasound" / f"ws_frame_{frame.frame_index:03d}_mask.png"
    checkpoint_path = cfg.default_checkpoint_path(data_dir)

    result = run_ultrasound_inference(
        image_path=frame.image_path,
        output_mask_path=out_mask_path,
        cfg=cfg,
        checkpoint_path=checkpoint_path,
    )

    if db is not None:
        tt_case = db.query(PatientCase).filter(PatientCase.case_code == "TT-001").first()
        if tt_case:
            existing = (
                db.query(Assessment)
                .filter(Assessment.case_id == tt_case.id, Assessment.modality == "ULTRASOUND")
                .first()
            )
            if existing is None:
                existing = Assessment(case_id=tt_case.id, modality="ULTRASOUND")
                db.add(existing)
            existing.suspected_region_detected = result["suspected_region_detected"]
            existing.image_quality = result["quality"]["image_quality"]
            existing.model_uncertainty = (
                f"mc_std={result['uncertainty']['foreground_predictive_std']}"
            )
            existing.review_status = "unreviewed"
            existing.caveat_note = (
                "Simulated intraoperative ultrasound frame assessment (uncalibrated 2D frame; "
                "no total 3D tumour volume computed)."
            )
            db.commit()

    payload = {
        "type": "frame_update",
        "frame_id": frame.frame_id,
        "sequence_id": frame.sequence_id,
        "frame_index": frame.frame_index,
        "total_frames": frame.total_frames,
        "timestamp_iso": frame.timestamp_iso,
        "source_label": frame.source_label,
        "is_synthetic": frame.is_synthetic,
        "is_simulated": frame.is_simulated,
        "is_ordered_demo_sequence": frame.is_ordered_demo_sequence,
        "processing_status": "completed",
        "model_name": result["model_name"],
        "model_version": result["model_version"],
        "inference_type": result["inference_type"],
        "is_trained": result["is_trained"],
        "processing_time_ms": result["processing_time_ms"],
        "suspected_region_detected": result["suspected_region_detected"],
        "quality": result["quality"],
        "uncertainty": result["uncertainty"],
        "prediction_status": "unreviewed",
        "mask_png_base64": result["mask_png_base64"],
        "contour_png_base64": result["contour_png_base64"],
    }
    if include_original:
        payload["original_png_base64"] = result["original_png_base64"]
    return payload
