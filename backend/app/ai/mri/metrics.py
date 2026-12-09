"""Segmentation evaluation metrics: Dice, IoU, HD95, Sensitivity, Precision."""

from typing import Dict, Optional
import numpy as np
from scipy.ndimage import binary_erosion, distance_transform_edt


def compute_segmentation_metrics(
    pred_mask: np.ndarray,
    gt_mask: np.ndarray,
    spacing_mm: Optional[tuple[float, ...]] = None,
) -> Dict[str, Optional[float]]:
    """Compute binary whole-tumour segmentation metrics (pred > 0 vs gt > 0)."""
    pred = pred_mask > 0
    gt = gt_mask > 0
    eff_spacing = spacing_mm[: pred.ndim] if spacing_mm is not None else (1.0,) * pred.ndim

    tp = int(np.count_nonzero(pred & gt))
    fp = int(np.count_nonzero(pred & ~gt))
    fn = int(np.count_nonzero(~pred & gt))

    dice = (2.0 * tp) / (2.0 * tp + fp + fn) if (2 * tp + fp + fn) > 0 else 1.0
    iou = tp / (tp + fp + fn) if (tp + fp + fn) > 0 else 1.0
    sensitivity = tp / (tp + fn) if (tp + fn) > 0 else None
    precision = tp / (tp + fp) if (tp + fp) > 0 else None

    hd95: Optional[float] = None
    if np.any(pred) and np.any(gt):
        pred_surf = pred ^ binary_erosion(pred)
        gt_surf = gt ^ binary_erosion(gt)
        dt_gt = distance_transform_edt(~gt_surf, sampling=eff_spacing)
        dt_pred = distance_transform_edt(~pred_surf, sampling=eff_spacing)
        dists = np.concatenate([dt_gt[pred_surf], dt_pred[gt_surf]])
        if dists.size > 0:
            hd95 = float(np.percentile(dists, 95))

    return {
        "dice": round(float(dice), 4),
        "iou": round(float(iou), 4),
        "hd95_mm": round(hd95, 4) if hd95 is not None else None,
        "sensitivity": round(float(sensitivity), 4) if sensitivity is not None else None,
        "precision": round(float(precision), 4) if precision is not None else None,
    }
