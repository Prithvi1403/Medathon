"""Fluorescence preprocessing, ROI intensity analysis, and experimental margin service."""

import base64
import io
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import cv2
import numpy as np
from PIL import Image

from app.fluorescence.adapters import FluorescenceFrame
from app.fluorescence.agents import AGENT_PROFILES


def _encode_png(arr: np.ndarray, mode: str) -> str:
    buf = io.BytesIO()
    Image.fromarray(arr, mode=mode).save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _extract_agent_channel(image_bgr: np.ndarray, agent_id: str) -> np.ndarray:
    """Extract agent-relevant optical intensity channel without inventing missing spectral bands."""
    b, g, r = cv2.split(image_bgr)
    if agent_id == "5-ALA":
        # PpIX red/pink emission relative to blue/green background
        return np.clip(r.astype(np.float32) - 0.35 * g.astype(np.float32), 0, 255).astype(np.uint8)
    if agent_id == "FLUORESCEIN":
        # Green/yellow emission channel
        return np.clip(0.65 * g.astype(np.float32) + 0.35 * r.astype(np.float32) - 0.25 * b.astype(np.float32), 0, 255).astype(np.uint8)
    # ICG NIR grayscale luminance
    return cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)


def _sample_roi_stats(channel: np.ndarray, roi: Optional[Dict[str, float]]) -> Optional[Dict[str, Any]]:
    if not roi:
        return None
    h, w = channel.shape
    x = max(0, min(w - 1, int(roi.get("x", 0.0) * w)))
    y = max(0, min(h - 1, int(roi.get("y", 0.0) * h)))
    rw = max(1, min(w - x, int(roi.get("w", 0.0) * w)))
    rh = max(1, min(h - y, int(roi.get("h", 0.0) * h)))
    if rw < 2 or rh < 2:
        return None
    patch = channel[y : y + rh, x : x + rw]
    return {
        "mean_intensity": round(float(np.mean(patch)), 2),
        "max_intensity": round(float(np.max(patch)), 2),
        "pixel_count": int(patch.size),
        "bbox_px": [x, y, rw, rh],
    }


def analyze_fluorescence_frame(
    frame: FluorescenceFrame,
    agent_id: str,
    signal_roi: Optional[Dict[str, float]] = None,
    background_roi: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Run modular preprocessing + ROI measurement + clearly labelled experimental intensity map."""
    if agent_id not in AGENT_PROFILES:
        raise ValueError(f"Unsupported fluorescence agent: {agent_id}")

    t0 = time.perf_counter()
    channel = _extract_agent_channel(frame.image_bgr, agent_id)
    h, w = channel.shape

    # Generate displayable intensity contour overlay (explicitly labelled experimental, NOT AI cancer detection)
    blur = cv2.GaussianBlur(channel, (5, 5), 0)
    high_thresh = max(45.0, float(np.percentile(blur, 92.0)))
    candidate_mask = (blur >= high_thresh).astype(np.uint8)
    contours, _ = cv2.findContours(candidate_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    color_map = {
        "5-ALA": (244, 63, 94),       # rose-pink contour
        "FLUORESCEIN": (234, 179, 8), # yellow-green contour
        "ICG": (34, 211, 238),        # cyan NIR contour
    }
    cr, cg, cb = color_map[agent_id]
    rgba[candidate_mask > 0] = [cr, cg, cb, 75]
    contour_img = np.zeros((h, w, 4), dtype=np.uint8)
    cv2.drawContours(contour_img, contours, -1, (cr, cg, cb, 230), 2)
    mask_alpha = contour_img[:, :, 3] > 0
    rgba[mask_alpha] = contour_img[mask_alpha]

    sig_stats = _sample_roi_stats(channel, signal_roi)
    bg_stats = _sample_roi_stats(channel, background_roi)
    sbr = None
    if sig_stats and bg_stats and bg_stats["mean_intensity"] >= 0.5:
        sbr = round(sig_stats["mean_intensity"] / bg_stats["mean_intensity"], 2)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "agent_id": agent_id,
        "source_name": frame.source_name,
        "adapter_name": frame.adapter_name,
        "hardware_connected": frame.hardware_connected,
        "frame_index": frame.frame_index,
        "timestamp_sec": frame.timestamp_sec,
        "dimensions": [w, h],
        "ai_status": "experimental_intensity_visualization",
        "model_name": "Experimental-Channel-Intensity-Filter",
        "model_version": "0.1.0-experimental",
        "calibrated_confidence_available": False,
        "disclaimer": (
            "Experimental optical intensity visualisation only. NOT a trained cancer classifier and "
            "NOT histopathological confirmation."
        ),
        "signal_roi_stats": sig_stats,
        "background_roi_stats": bg_stats,
        "signal_to_background_ratio": sbr,
        "candidate_region_pixels": int(np.count_nonzero(candidate_mask)),
        "overlay_png_base64": _encode_png(rgba, "RGBA"),
        "intensity_map_png_base64": _encode_png(channel, "L"),
        "processing_ms": elapsed_ms,
        "analyzed_at_iso": datetime.now(timezone.utc).isoformat(),
    }
