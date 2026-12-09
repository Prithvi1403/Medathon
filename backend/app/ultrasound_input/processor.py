"""Hardware-agnostic ultrasound frame processor connecting adapters to 2D U-Net AI & Assessment Engine."""

from pathlib import Path
from typing import Any, Dict, Optional
import cv2
import numpy as np
from PIL import Image
from sqlalchemy.orm import Session

from app.ai.ultrasound.config import UltrasoundSegmentationConfig
from app.ai.ultrasound.inference import _encode_png_b64, run_ultrasound_inference
from app.ai.ultrasound.preprocessing import preprocess_ultrasound_frame
from app.ai.ultrasound.quality import assess_ultrasound_quality
from app.assessment_engine.engine import assess_2d_mask
from app.core.config import settings
from app.db.models import Assessment, FrameAssessment, PatientCase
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

    mask_arr = cv2.imread(str(out_mask_path), cv2.IMREAD_GRAYSCALE)
    mask_bin = (mask_arr > 0) if mask_arr is not None else np.zeros(cfg.target_size, dtype=bool)

    frame_assessment = assess_2d_mask(
        mask_bin=mask_bin,
        frame_id=frame.frame_id,
        timestamp_iso=frame.timestamp_iso,
        model_version=result["model_version"],
        image_quality=result["quality"]["image_quality"],
        uncertain_prediction=result["uncertainty"]["uncertain_prediction"],
        uncertainty_detail=f"mc_std={result['uncertainty']['foreground_predictive_std']}",
        pixel_spacing_mm=None,
        spatial_calibrated=False,
        processing_failed=False,
        is_synthetic=frame.is_synthetic,
    )

    if db is not None:
        tt_case = db.query(PatientCase).filter(PatientCase.case_code == "TT-001").first()
        case_id = tt_case.id if tt_case else None

        db.add(
            FrameAssessment(
                case_id=case_id,
                source_frame=frame_assessment["source_frame"],
                timestamp_iso=frame_assessment["timestamp_iso"],
                is_synthetic=frame_assessment["is_synthetic"],
                detection_status=frame_assessment["detection_status"],
                detection_label=frame_assessment["detection_label"],
                review_status=frame_assessment["review_status"],
                pixel_area=frame_assessment["pixel_area"],
                pixel_dimensions=frame_assessment["pixel_dimensions"],
                physical_area_mm2=frame_assessment["physical_area_mm2"],
                physical_dimensions_mm=frame_assessment["physical_dimensions_mm"],
                measurement_availability=frame_assessment["measurement_availability"],
                volume_cm3=frame_assessment["volume_cm3"],
                volume_availability=frame_assessment["volume_availability"],
                image_quality=frame_assessment["image_quality"],
                uncertainty=frame_assessment["uncertainty"],
                model_version=frame_assessment["model_version"],
                caveat=frame_assessment["caveat"],
            )
        )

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
            existing.image_quality = frame_assessment["image_quality"]
            existing.model_uncertainty = frame_assessment["uncertainty"]
            existing.review_status = frame_assessment["review_status"]
            existing.caveat_note = frame_assessment["caveat"]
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
        "prediction_status": frame_assessment["review_status"],
        "assessment": frame_assessment,
        "mask_png_base64": result["mask_png_base64"],
        "contour_png_base64": result["contour_png_base64"],
    }
    if include_original:
        payload["original_png_base64"] = result["original_png_base64"]
    return payload
