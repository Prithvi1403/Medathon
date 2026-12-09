"""Dedicated 2D Ultrasound AI inference service with MC-Dropout uncertainty & contours."""

import base64
import io
import time
from pathlib import Path
from typing import Any, Dict, Optional
import cv2
import numpy as np
import torch
from PIL import Image

from app.ai.ultrasound.config import UltrasoundSegmentationConfig
from app.ai.ultrasound.model import UltrasoundUNet2D
from app.ai.ultrasound.preprocessing import preprocess_ultrasound_frame
from app.ai.ultrasound.quality import assess_ultrasound_quality, summarize_mc_uncertainty


def _encode_png_b64(img_pil: Image.Image) -> str:
    buf = io.BytesIO()
    img_pil.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def render_mask_and_contour(mask_bin: np.ndarray) -> Dict[str, str]:
    """Render RGBA segmentation overlay and RGBA boundary contour PNGs."""
    h, w = mask_bin.shape
    mask_rgba = np.zeros((h, w, 4), dtype=np.uint8)
    mask_rgba[mask_bin > 0] = [34, 211, 238, 150]  # Clinical cyan overlay

    contour_rgba = np.zeros((h, w, 4), dtype=np.uint8)
    contours, _ = cv2.findContours(mask_bin.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(contour_rgba, contours, -1, (244, 63, 94, 255), thickness=2)

    return {
        "mask_png_base64": _encode_png_b64(Image.fromarray(mask_rgba, mode="RGBA")),
        "contour_png_base64": _encode_png_b64(Image.fromarray(contour_rgba, mode="RGBA")),
    }


def load_ultrasound_model(
    cfg: UltrasoundSegmentationConfig,
    checkpoint_path: Optional[Path] = None,
) -> tuple[UltrasoundUNet2D, bool]:
    """Load PyTorch 2D U-Net weights if available; never reuse MRI weights."""
    model = UltrasoundUNet2D(
        in_channels=cfg.in_channels,
        out_channels=cfg.out_channels,
        base=cfg.base_features,
        dropout_p=cfg.dropout_p,
    ).to(cfg.device)
    is_trained = False
    if checkpoint_path is not None and checkpoint_path.exists():
        state = torch.load(str(checkpoint_path), map_location=cfg.device, weights_only=True)
        model.load_state_dict(state.get("model_state_dict", state))
        is_trained = True
    return model, is_trained


def _enable_mc_dropout(model: UltrasoundUNet2D) -> None:
    """Set Dropout2d layers to train mode while keeping BatchNorm in eval mode."""
    model.eval()
    for mod in model.modules():
        if isinstance(mod, torch.nn.Dropout2d):
            mod.train()


def run_ultrasound_inference(
    image_path: Path,
    output_mask_path: Path,
    cfg: Optional[UltrasoundSegmentationConfig] = None,
    checkpoint_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run 2D U-Net inference with MC-Dropout uncertainty and image quality checks."""
    cfg = cfg or UltrasoundSegmentationConfig()
    start_t = time.perf_counter()

    prep = preprocess_ultrasound_frame(image_path, target_size=cfg.target_size)
    quality = assess_ultrasound_quality(prep["raw"])
    model, is_trained = load_ultrasound_model(cfg, checkpoint_path=checkpoint_path)

    _enable_mc_dropout(model)
    inp = prep["tensor"].to(cfg.device)
    samples = []
    with torch.no_grad():
        for _ in range(cfg.mc_samples):
            probs = torch.sigmoid(model(inp)).squeeze().cpu().numpy()
            samples.append(probs)

    prob_stack = np.stack(samples, axis=0)
    mean_prob = np.mean(prob_stack, axis=0)
    pred_bin = (mean_prob >= 0.5).astype(np.uint8)

    uncertainty = summarize_mc_uncertainty(prob_stack, uncertainty_threshold=cfg.uncertainty_threshold)

    output_mask_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((pred_bin * 255).astype(np.uint8), mode="L").save(output_mask_path)

    overlays = render_mask_and_contour(pred_bin)
    orig_b64 = _encode_png_b64(Image.fromarray(prep["display_u8"], mode="L"))
    elapsed_ms = round((time.perf_counter() - start_t) * 1000.0, 2)

    fg_pixels = int(np.count_nonzero(pred_bin))

    return {
        "mask_path": str(output_mask_path),
        "model_name": cfg.model_name,
        "model_version": cfg.model_version,
        "device": cfg.device,
        "is_trained": is_trained,
        "inference_type": "actual_ai_checkpoint" if is_trained else "untrained_architecture_demo",
        "inference_status": "completed_trained" if is_trained else "completed_untrained_architecture_demo",
        "processing_time_ms": elapsed_ms,
        "suspected_region_detected": fg_pixels > 0,
        "predicted_foreground_pixels": fg_pixels,
        "quality": quality,
        "uncertainty": uncertainty,
        "original_png_base64": orig_b64,
        **overlays,
    }
