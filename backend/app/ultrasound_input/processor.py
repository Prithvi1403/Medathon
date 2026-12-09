"""Hardware-agnostic ultrasound frame processor supporting Expert Reference Masks & Optional AI."""

from collections import OrderedDict
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional
import cv2
import nibabel as nib
import numpy as np
from PIL import Image
from sqlalchemy.orm import Session

from app.ai.ultrasound.config import UltrasoundSegmentationConfig
from app.ai.ultrasound.inference import _encode_png_b64, render_mask_and_contour, run_ultrasound_inference
from app.ai.ultrasound.preprocessing import load_raw_ultrasound_2d
from app.ai.ultrasound.quality import assess_ultrasound_quality
from app.assessment_engine.engine import assess_2d_mask
from app.core.config import settings
from app.db.models import Assessment, FrameAssessment, PatientCase
from app.ultrasound_input.base import UltrasoundFrame


MAX_CACHED_FRAMES = int(os.environ.get("TUMORTWIN_FRAME_CACHE_SIZE", "16"))
_FRAME_CACHE: "OrderedDict[tuple[str, str], Dict[str, Any]]" = OrderedDict()
_CACHE_LOCK = threading.Lock()


def get_cached_display_pair(
    image_path: Path,
    mask_path: Optional[Path],
    max_width: int = 768,
) -> tuple[Dict[str, Any], bool]:
    """Return display pair from bounded LRU cache, loading from disk on cache miss."""
    key = (str(image_path), str(mask_path or ""))
    with _CACHE_LOCK:
        if key in _FRAME_CACHE:
            _FRAME_CACHE.move_to_end(key)
            return _FRAME_CACHE[key], True

    computed = _prepare_display_pair(image_path, mask_path, max_width=max_width)
    with _CACHE_LOCK:
        _FRAME_CACHE[key] = computed
        _FRAME_CACHE.move_to_end(key)
        while len(_FRAME_CACHE) > max(1, MAX_CACHED_FRAMES):
            _FRAME_CACHE.popitem(last=False)
    return computed, False


def _prepare_display_pair(
    image_path: Path,
    mask_path: Optional[Path],
    max_width: int = 768,
) -> Dict[str, Any]:
    """Load original 2D ultrasound (transposing NIfTI X,Y -> H,W) and aligned expert mask."""
    raw = load_raw_ultrasound_2d(image_path)
    if image_path.name.endswith(".nii.gz") or image_path.suffix.lower() == ".nii":
        raw = raw.T
    orig_h, orig_w = int(raw.shape[0]), int(raw.shape[1])

    vmin, vmax = float(np.min(raw)), float(np.max(raw))
    full_u8 = ((raw - vmin) / max(vmax - vmin, 1e-6) * 255.0).clip(0, 255).astype(np.uint8)

    scale = min(1.0, max_width / max(orig_w, 1))
    disp_w = max(1, int(round(orig_w * scale)))
    disp_h = max(1, int(round(orig_h * scale)))
    disp_u8 = (
        cv2.resize(full_u8, (disp_w, disp_h), interpolation=cv2.INTER_AREA)
        if scale < 1.0
        else full_u8
    )

    expert_mask_full: Optional[np.ndarray] = None
    expert_mask_b64: Optional[str] = None
    expert_contour_b64: Optional[str] = None
    expert_pixel_area: Optional[int] = None
    expert_dimensions_px: Optional[str] = None

    if mask_path is not None and mask_path.exists():
        m_arr = load_raw_ultrasound_2d(mask_path)
        if mask_path.name.endswith(".nii.gz") or mask_path.suffix.lower() == ".nii":
            m_arr = m_arr.T
        if m_arr.shape[:2] == raw.shape[:2]:
            expert_mask_full = (m_arr > 0).astype(np.uint8)
            expert_pixel_area = int(np.count_nonzero(expert_mask_full))
            if expert_pixel_area > 0:
                ys, xs = np.where(expert_mask_full > 0)
                expert_dimensions_px = f"{int(xs.max() - xs.min() + 1)} x {int(ys.max() - ys.min() + 1)} px"
            else:
                expert_dimensions_px = "0 x 0 px"

            disp_mask = (
                cv2.resize(expert_mask_full, (disp_w, disp_h), interpolation=cv2.INTER_NEAREST)
                if scale < 1.0
                else expert_mask_full
            )
            # Emerald-teal for Expert Reference Annotation (distinct from AI cyan)
            h, w = disp_mask.shape
            mask_rgba = np.zeros((h, w, 4), dtype=np.uint8)
            mask_rgba[disp_mask > 0] = [16, 185, 129, 130]
            contour_rgba = np.zeros((h, w, 4), dtype=np.uint8)
            contours, _ = cv2.findContours(disp_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(contour_rgba, contours, -1, (16, 185, 129, 255), thickness=2)
            expert_mask_b64 = _encode_png_b64(Image.fromarray(mask_rgba, mode="RGBA"))
            expert_contour_b64 = _encode_png_b64(Image.fromarray(contour_rgba, mode="RGBA"))

    return {
        "raw": raw,
        "orig_dimensions_px": f"{orig_w} x {orig_h} px",
        "orig_width": orig_w,
        "orig_height": orig_h,
        "display_png_base64": _encode_png_b64(Image.fromarray(disp_u8, mode="L")),
        "expert_available": expert_mask_full is not None,
        "expert_mask_png_base64": expert_mask_b64,
        "expert_contour_png_base64": expert_contour_b64,
        "expert_pixel_area": expert_pixel_area,
        "expert_dimensions_px": expert_dimensions_px,
    }


def process_ultrasound_frame(
    frame: UltrasoundFrame,
    run_ai: bool = False,
    include_original: bool = True,
    db: Optional[Session] = None,
) -> Dict[str, Any]:
    """Process a single UltrasoundFrame: preserve pixels, load expert mask, and optionally run AI."""
    t0 = time.perf_counter()
    data_dir = Path(settings.DATA_DIR)
    cfg = UltrasoundSegmentationConfig()

    prep_disp, cache_hit = get_cached_display_pair(frame.image_path, frame.expert_mask_path)
    quality = assess_ultrasound_quality(prep_disp["raw"])

    ai_available = cfg.default_checkpoint_path(data_dir).exists()
    ai_mask_b64 = None
    ai_contour_b64 = None
    ai_status = "ai_unavailable_no_trained_weights" if not ai_available else "ai_ready"
    ai_duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    uncertainty = None
    frame_assessment = None

    if run_ai:
        out_mask_path = (
            data_dir
            / "segmentations"
            / "ultrasound"
            / f"ws_{frame.sequence_id}_frame_{frame.frame_index:03d}_mask.png"
        )
        checkpoint_path = cfg.default_checkpoint_path(data_dir)
        result = run_ultrasound_inference(
            image_path=frame.image_path,
            output_mask_path=out_mask_path,
            cfg=cfg,
            checkpoint_path=checkpoint_path,
        )
        ai_mask_b64 = result["mask_png_base64"]
        ai_contour_b64 = result["contour_png_base64"]
        ai_status = result["inference_type"]
        ai_duration_ms = result["processing_time_ms"]
        uncertainty = result["uncertainty"]

        mask_arr = cv2.imread(str(out_mask_path), cv2.IMREAD_GRAYSCALE)
        mask_bin = (mask_arr > 0) if mask_arr is not None else np.zeros(cfg.target_size, dtype=bool)
        frame_assessment = assess_2d_mask(
            mask_bin=mask_bin,
            frame_id=frame.frame_id,
            timestamp_iso=frame.timestamp_iso,
            model_version=result["model_version"],
            image_quality=quality["image_quality"],
            uncertain_prediction=result["uncertainty"]["uncertain_prediction"],
            uncertainty_detail=f"mc_std={result['uncertainty']['foreground_predictive_std']}",
            pixel_spacing_mm=None,
            spatial_calibrated=False,
            processing_failed=False,
            is_synthetic=frame.is_synthetic,
        )
    elif prep_disp["expert_available"]:
        # Record factual assessment from Expert Reference Annotation (clearly labelled)
        frame_assessment = {
            "source_frame": frame.frame_id,
            "timestamp_iso": frame.timestamp_iso,
            "is_synthetic": frame.is_synthetic,
            "detection_status": "expert_reference_annotation",
            "detection_label": "Expert Reference Annotation",
            "review_status": "reference_ground_truth",
            "pixel_area": prep_disp["expert_pixel_area"],
            "pixel_dimensions": prep_disp["expert_dimensions_px"],
            "physical_area_mm2": None,
            "physical_dimensions_mm": None,
            "measurement_availability": "pixels_only_uncalibrated",
            "volume_cm3": None,
            "volume_availability": "unavailable_isolated_2d_frame",
            "image_quality": quality["image_quality"],
            "uncertainty": "N/A (Expert Reference)",
            "model_version": "Expert Annotation",
            "caveat": "Measurements reflect dataset expert reference annotation in pixels; physical calibration & 3D volume are unavailable from 2D frames.",
        }

    if db is not None and frame_assessment is not None:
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
                pixel_area=frame_assessment["pixel_area"] or 0,
                pixel_dimensions=frame_assessment["pixel_dimensions"] or "0 x 0 px",
                physical_area_mm2=None,
                physical_dimensions_mm=None,
                measurement_availability=frame_assessment["measurement_availability"],
                volume_cm3=None,
                volume_availability=frame_assessment["volume_availability"],
                image_quality=frame_assessment["image_quality"],
                uncertainty=frame_assessment["uncertainty"],
                model_version=frame_assessment["model_version"],
                caveat=frame_assessment["caveat"],
            )
        )
        db.commit()

    payload: Dict[str, Any] = {
        "type": "frame_update",
        "frame_id": frame.frame_id,
        "sequence_id": frame.sequence_id,
        "frame_index": frame.frame_index,
        "total_frames": frame.total_frames,
        "file_name": frame.image_path.name,
        "timestamp_iso": frame.timestamp_iso,
        "dataset_name": frame.dataset_name,
        "license_name": frame.license_name,
        "source_label": frame.source_label,
        "is_synthetic": frame.is_synthetic,
        "is_simulated": frame.is_simulated,
        "is_ordered_demo_sequence": frame.is_ordered_demo_sequence,
        "acquisition_metadata": frame.acquisition_metadata,
        "dimensions_px": prep_disp["orig_dimensions_px"],
        "pixel_spacing_status": "Uncalibrated (2D image)",
        "processing_status": "completed",
        "cache_hit": cache_hit,
        "processing_time_ms": ai_duration_ms,
        "quality": quality,
        "expert_annotation": {
            "available": prep_disp["expert_available"],
            "label": "EXPERT REFERENCE ANNOTATION" if prep_disp["expert_available"] else "Unavailable",
            "pixel_area": prep_disp["expert_pixel_area"],
            "dimensions_px": prep_disp["expert_dimensions_px"],
            "mask_png_base64": prep_disp["expert_mask_png_base64"],
            "contour_png_base64": prep_disp["expert_contour_png_base64"],
        },
        "ai_status": ai_status,
        "ai_trained_weights_available": ai_available,
        "uncertainty": uncertainty,
        "prediction_status": frame_assessment["review_status"] if frame_assessment else "not_run",
        "assessment": frame_assessment,
        "mask_png_base64": ai_mask_b64,
        "contour_png_base64": ai_contour_b64,
    }
    if include_original:
        payload["original_png_base64"] = prep_disp["display_png_base64"]
    return payload
