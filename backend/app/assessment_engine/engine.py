"""Pure measurement, detection-status, and temporal-comparison logic (no fabricated values)."""

from typing import Any, Dict, List, Optional, Tuple
import numpy as np


DETECTION_LABELS = {
    "suspected_tumour_region_detected": "Suspected tumour region detected",
    "no_region_detected_in_frame": "No region detected in this frame",
    "prediction_uncertain": "Prediction uncertain",
    "image_quality_insufficient": "Image quality insufficient",
    "processing_failed": "Processing failed",
    "awaiting_clinician_review": "Awaiting clinician review",
}


def determine_detection_status(
    processing_failed: bool,
    image_quality: str,
    uncertain_prediction: bool,
    pixel_area: int,
) -> Dict[str, str]:
    """Determine honest detection status without equating no-detection to no-tumour."""
    if processing_failed:
        code = "processing_failed"
        caveat = "Frame processing failed; no segmentation assessment available."
    elif image_quality == "low_quality":
        code = "image_quality_insufficient"
        caveat = "Image quality insufficient for reliable segmentation assessment."
    elif uncertain_prediction:
        code = "prediction_uncertain"
        caveat = "Model prediction exhibits elevated uncertainty; clinician review required."
    elif pixel_area > 0:
        code = "suspected_tumour_region_detected"
        caveat = "Suspected region detected by AI; awaiting clinician review. Not a histologically confirmed margin."
    else:
        code = "no_region_detected_in_frame"
        caveat = "No region detected in this frame. Absence of detection does NOT prove absence of tumour."

    return {
        "status_code": code,
        "status_label": DETECTION_LABELS[code],
        "review_status_label": DETECTION_LABELS["awaiting_clinician_review"],
        "caveat": caveat,
    }


def assess_2d_mask(
    mask_bin: np.ndarray,
    frame_id: str,
    timestamp_iso: str,
    model_version: str,
    image_quality: str,
    uncertain_prediction: bool,
    uncertainty_detail: str,
    pixel_spacing_mm: Optional[Tuple[float, float]] = None,
    spatial_calibrated: bool = False,
    processing_failed: bool = False,
    is_synthetic: bool = True,
) -> Dict[str, Any]:
    """Compute 2D pixel area, pixel/calibrated dimensions, and explicit 2D volume unavailability."""
    fg = mask_bin > 0
    pixel_area = int(np.count_nonzero(fg))

    if pixel_area > 0:
        ys, xs = np.where(fg)
        height_px = int(ys.max() - ys.min() + 1)
        width_px = int(xs.max() - xs.min() + 1)
    else:
        height_px = 0
        width_px = 0

    valid_cal = (
        spatial_calibrated
        and pixel_spacing_mm is not None
        and len(pixel_spacing_mm) == 2
        and pixel_spacing_mm[0] > 0
        and pixel_spacing_mm[1] > 0
    )

    if valid_cal:
        sy, sx = float(pixel_spacing_mm[0]), float(pixel_spacing_mm[1])
        physical_area_mm2: Optional[float] = round(pixel_area * sy * sx, 2)
        physical_dimensions_mm: Optional[str] = f"{width_px * sx:.1f} x {height_px * sy:.1f} mm"
        measurement_availability = "calibrated_2d_physical"
    else:
        physical_area_mm2 = None
        physical_dimensions_mm = None
        measurement_availability = "pixels_only_uncalibrated"

    det = determine_detection_status(
        processing_failed=processing_failed,
        image_quality=image_quality,
        uncertain_prediction=uncertain_prediction,
        pixel_area=pixel_area,
    )

    return {
        "source_frame": frame_id,
        "timestamp_iso": timestamp_iso,
        "is_synthetic": is_synthetic,
        "detection_status": det["status_code"],
        "detection_label": det["status_label"],
        "review_status": "awaiting_clinician_review",
        "review_status_label": det["review_status_label"],
        "pixel_area": pixel_area,
        "pixel_dimensions": f"{width_px} x {height_px} px" if pixel_area > 0 else "0 x 0 px",
        "physical_area_mm2": physical_area_mm2,
        "physical_dimensions_mm": physical_dimensions_mm,
        "measurement_availability": measurement_availability,
        "volume_cm3": None,
        "volume_availability": "unavailable_isolated_2d_frame",
        "image_quality": image_quality,
        "uncertainty": uncertainty_detail,
        "model_version": model_version,
        "caveat": det["caveat"],
    }


def assess_3d_volume(
    mask_3d: np.ndarray,
    voxel_spacing_mm: Tuple[float, float, float],
    spatial_calibrated: bool,
) -> Dict[str, Any]:
    """Compute 3D tumour volume ONLY when calibrated 3D voxel spacing is available."""
    voxel_count = int(np.count_nonzero(mask_3d > 0))
    if not spatial_calibrated or any(s <= 0 for s in voxel_spacing_mm):
        return {
            "voxel_count": voxel_count,
            "volume_cm3": None,
            "volume_availability": "unavailable_uncalibrated_3d",
        }
    voxel_vol_mm3 = float(voxel_spacing_mm[0] * voxel_spacing_mm[1] * voxel_spacing_mm[2])
    volume_cm3 = round((voxel_count * voxel_vol_mm3) / 1000.0, 3)
    return {
        "voxel_count": voxel_count,
        "volume_cm3": volume_cm3,
        "volume_availability": "calibrated_3d_volume",
    }


def compute_temporal_comparison(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compare segmentation changes across frames without claiming proven tumour burden change."""
    if not records:
        return {
            "frame_count": 0,
            "spatial_correspondence_known": False,
            "entries": [],
            "caveat": "No recorded frames available for temporal comparison.",
        }

    entries = []
    prev_px: Optional[int] = None
    for idx, rec in enumerate(records):
        px = int(rec.get("pixel_area", 0))
        delta_px = None if prev_px is None else px - prev_px
        pct_change = (
            round(((px - prev_px) / prev_px) * 100.0, 1)
            if (prev_px is not None and prev_px > 0)
            else None
        )
        entries.append(
            {
                "sequence_order": idx + 1,
                "source_frame": rec.get("source_frame"),
                "timestamp_iso": rec.get("timestamp_iso"),
                "pixel_area": px,
                "delta_pixel_area": delta_px,
                "pct_change_segmentation_area": pct_change,
                "detection_label": rec.get("detection_label"),
                "image_quality": rec.get("image_quality"),
            }
        )
        prev_px = px

    return {
        "frame_count": len(entries),
        "spatial_correspondence_known": False,
        "entries": entries,
        "caveat": (
            "Temporal differences reflect AI segmentation changes across ordered frames, "
            "NOT proven changes in actual tumour burden. Consecutive frames are not assumed "
            "to represent the same physical slice unless spatial tracking is established."
        ),
    }
