"""Modular MRI & Ultrasound margin segmentation and colour-coded overlay service."""

import base64
import io
from pathlib import Path
from typing import Any, Dict, Optional
import cv2
import nibabel as nib
import numpy as np
from PIL import Image

from app.ai.ultrasound.config import UltrasoundSegmentationConfig
from app.ai.ultrasound.inference import load_ultrasound_model
from app.ai.ultrasound.preprocessing import preprocess_ultrasound_frame
from app.ultrasound_input.processor import get_cached_display_pair


def _encode_png(arr: np.ndarray, mode: str) -> str:
    buf = io.BytesIO()
    Image.fromarray(arr, mode=mode).save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def render_margin_overlay_rgba(
    tumour_mask: np.ndarray,
    uncertain_band: Optional[np.ndarray] = None,
    ref_anatomy_mask: Optional[np.ndarray] = None,
) -> str:
    """Render colour-coded RGBA overlay:
    - Red: Tumour / suspected residual tumour
    - Green: Proposed tumour boundary contour
    - Yellow: Uncertain boundary band
    - Blue: Reference anatomy
    """
    h, w = tumour_mask.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)

    # Blue: Reference anatomy (ventricles / reference structure)
    if ref_anatomy_mask is not None and ref_anatomy_mask.shape == (h, w):
        rgba[ref_anatomy_mask > 0] = [59, 130, 246, 135]

    # Yellow: Uncertain boundary band
    if uncertain_band is not None and uncertain_band.shape == (h, w):
        rgba[uncertain_band > 0] = [245, 158, 11, 165]

    # Red: Tumour / suspected residual tumour
    tum_bin = (tumour_mask > 0).astype(np.uint8)
    rgba[tum_bin > 0] = [239, 68, 68, 150]

    # Green: Proposed tumour boundary contour
    contours, _ = cv2.findContours(tum_bin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(rgba, contours, -1, (16, 185, 129, 255), thickness=2)

    return _encode_png(rgba, "RGBA")


def build_mri_margin_slice(
    mri_path: Path,
    seg_path: Optional[Path],
    anatomy_path: Optional[Path],
    plane: str = "axial",
    slice_idx: Optional[int] = None,
) -> Dict[str, Any]:
    """Extract MRI slice + colour-coded margin & reference anatomy overlay."""
    img = nib.load(str(mri_path))
    vol = np.asarray(img.dataobj, dtype=np.float32)
    if vol.ndim == 4:
        vol = vol[..., 0]

    axis = 2 if plane == "axial" else 1 if plane == "coronal" else 0
    max_slices = int(vol.shape[axis])
    clamped = max(0, min(slice_idx if slice_idx is not None else max_slices // 2, max_slices - 1))

    def slc2d(arr: np.ndarray) -> np.ndarray:
        if plane == "axial":
            return np.rot90(arr[:, :, clamped])
        if plane == "coronal":
            return np.rot90(arr[:, clamped, :])
        return np.rot90(arr[clamped, :, :])

    raw2d = slc2d(vol)
    vmin, vmax = float(np.min(vol)), float(np.max(vol))
    u8 = ((raw2d - vmin) / max(vmax - vmin, 1e-6) * 255.0).clip(0, 255).astype(np.uint8)
    img_b64 = _encode_png(u8, "L")

    tumour_2d = None
    uncertain_2d = None
    ref_2d = None

    if seg_path and seg_path.exists():
        mvol = np.asarray(nib.load(str(seg_path)).dataobj)
        if mvol.shape[:3] == vol.shape[:3]:
            mslc = slc2d(mvol)
            tumour_2d = ((mslc == 1) | (mslc == 4) | ((mslc > 0) & (mslc != 2))).astype(np.uint8)
            uncertain_2d = (mslc == 2).astype(np.uint8)

    if anatomy_path and anatomy_path.exists():
        avol = np.asarray(nib.load(str(anatomy_path)).dataobj)
        if avol.shape[:3] == vol.shape[:3]:
            aslc = slc2d(avol)
            ref_2d = (aslc == 12).astype(np.uint8)  # Lateral ventricles reference

    overlay_b64 = (
        render_margin_overlay_rgba(tumour_2d, uncertain_2d, ref_2d)
        if tumour_2d is not None
        else None
    )

    return {
        "plane": plane,
        "slice_idx": clamped,
        "max_slices": max_slices,
        "orientation": "".join(nib.aff2axcodes(img.affine)),
        "image_png_base64": img_b64,
        "overlay_png_base64": overlay_b64,
    }


def build_ultrasound_margin_overlay(
    image_path: Path,
    expert_mask_path: Optional[Path],
    checkpoint_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Generate ultrasound margin overlay (Green boundary, Red region, Yellow uncertain band)."""
    prep_disp, cache_hit = get_cached_display_pair(image_path, expert_mask_path)
    h, w = prep_disp["display_u8"].shape if "display_u8" in prep_disp else (0, 0)
    if h == 0:
        img_pil = Image.open(io.BytesIO(__import__("base64").b64decode(prep_disp["display_png_base64"])))
        w, h = img_pil.size

    cfg = UltrasoundSegmentationConfig()
    has_trained = checkpoint_path is not None and checkpoint_path.exists()

    if has_trained:
        model, _ = load_ultrasound_model(cfg, checkpoint_path=checkpoint_path)
        model.eval()
        prep = preprocess_ultrasound_frame(image_path, target_size=cfg.target_size)
        import torch

        with torch.no_grad():
            prob = torch.sigmoid(model(prep["tensor"].to(cfg.device))).squeeze().cpu().numpy()
        prob_resized = cv2.resize(prob, (w, h), interpolation=cv2.INTER_LINEAR)
        tum_bin = (prob_resized >= 0.5).astype(np.uint8)
        unc_bin = ((prob_resized >= 0.3) & (prob_resized < 0.5)).astype(np.uint8)
        mode_label = "actual_ai_checkpoint"
        confidence_text = f"Trained 2D U-Net (mean fg prob {float(prob_resized[tum_bin > 0].mean()) if np.any(tum_bin) else 0.0:.2f})"
    elif expert_mask_path and expert_mask_path.exists() and prep_disp["expert_mask_png_base64"]:
        # Derive boundary + morphological uncertainty rim from dataset expert mask (demo margin visualization)
        m_img = Image.open(io.BytesIO(base64.b64decode(prep_disp["expert_mask_png_base64"]))).convert("RGBA")
        alpha = np.asarray(m_img)[:, :, 3]
        tum_bin = (alpha > 0).astype(np.uint8)
        kernel = np.ones((7, 7), np.uint8)
        dilated = cv2.dilate(tum_bin, kernel, iterations=1)
        eroded = cv2.erode(tum_bin, kernel, iterations=1)
        unc_bin = ((dilated - eroded) > 0).astype(np.uint8)
        mode_label = "expert_reference_margin_demo"
        confidence_text = "Expert Reference Annotation + 7px boundary uncertainty demo band (AI weights not trained)"
    else:
        tum_bin = np.zeros((h, w), dtype=np.uint8)
        unc_bin = np.zeros((h, w), dtype=np.uint8)
        mode_label = "ai_unavailable"
        confidence_text = "AI segmentation unavailable (no trained weights or reference mask)"

    overlay_b64 = render_margin_overlay_rgba(tum_bin, unc_bin, None) if np.any(tum_bin) else None
    return {
        "cache_hit": cache_hit,
        "dimensions_px": prep_disp["orig_dimensions_px"],
        "image_png_base64": prep_disp["display_png_base64"],
        "overlay_png_base64": overlay_b64,
        "segmentation_mode": mode_label,
        "confidence_info": confidence_text,
        "is_clinically_validated": False,
    }
