"""Ultrasound image quality assessment and MC-Dropout uncertainty checks."""

from typing import Any, Dict, List
import cv2
import numpy as np


def assess_ultrasound_quality(raw_frame: np.ndarray) -> Dict[str, Any]:
    """Evaluate basic ultrasound frame quality (contrast, dynamic range, sharpness)."""
    flags: List[str] = []
    std_val = float(np.std(raw_frame))
    dyn_range = float(np.max(raw_frame) - np.min(raw_frame))

    u8 = ((raw_frame - np.min(raw_frame)) / max(dyn_range, 1e-6) * 255.0).astype(np.uint8)
    lap_var = float(cv2.Laplacian(u8, cv2.CV_64F).var())

    if dyn_range < 10.0 or std_val < 3.0:
        flags.append("low_contrast_or_flat_signal")
    if lap_var < 15.0:
        flags.append("low_sharpness_blur")

    quality_label = "acceptable" if not flags else "low_quality"
    return {
        "image_quality": quality_label,
        "quality_flags": flags,
        "contrast_std": round(std_val, 3),
        "dynamic_range": round(dyn_range, 3),
        "sharpness_laplacian_var": round(lap_var, 3),
    }


def summarize_mc_uncertainty(
    prob_samples: np.ndarray,
    uncertainty_threshold: float = 0.08,
) -> Dict[str, Any]:
    """Summarize Monte Carlo Dropout predictive variance across stochastic passes."""
    mean_prob = np.mean(prob_samples, axis=0)
    std_map = np.std(prob_samples, axis=0)
    pred_mask = mean_prob >= 0.5

    mean_std_all = float(np.mean(std_map))
    fg_std = float(np.mean(std_map[pred_mask])) if np.any(pred_mask) else mean_std_all
    uncertain = fg_std > uncertainty_threshold

    return {
        "mean_predictive_std": round(mean_std_all, 4),
        "foreground_predictive_std": round(fg_std, 4),
        "uncertain_prediction": uncertain,
        "uncertainty_note": (
            "Uncalibrated MC-Dropout variance is a relative stability indicator, "
            "not a calibrated clinical probability."
        ),
    }
