"""Dedicated MONAI 3D U-Net MRI segmentation model, inference, and mask export."""

import time
from pathlib import Path
from typing import Any, Dict, Optional
import nibabel as nib
import numpy as np
import torch
from monai.inferers import sliding_window_inference
from monai.networks.nets import UNet

from app.ai.mri.config import MRISegmentationConfig
from app.ai.mri.preprocessing import preprocess_mri_volume


def build_monai_3d_unet(cfg: MRISegmentationConfig) -> UNet:
    """Instantiate the MONAI 3D U-Net architecture."""
    return UNet(
        spatial_dims=cfg.spatial_dims,
        in_channels=cfg.in_channels,
        out_channels=cfg.out_channels,
        channels=cfg.channels,
        strides=cfg.strides,
        num_res_units=cfg.num_res_units,
    )


def load_mri_model(
    cfg: MRISegmentationConfig,
    checkpoint_path: Optional[Path] = None,
) -> tuple[UNet, bool]:
    """Load MONAI 3D U-Net weights if checkpoint exists; otherwise return untrained model."""
    model = build_monai_3d_unet(cfg).to(cfg.device)
    is_trained = False
    if checkpoint_path is not None and checkpoint_path.exists():
        state = torch.load(str(checkpoint_path), map_location=cfg.device, weights_only=True)
        model_state = state.get("model_state_dict", state)
        model.load_state_dict(model_state)
        is_trained = True
    model.eval()
    return model, is_trained


def run_mri_inference(
    nifti_path: Path,
    output_mask_path: Path,
    cfg: Optional[MRISegmentationConfig] = None,
    checkpoint_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run 3D MRI segmentation inference and export a NIfTI mask."""
    cfg = cfg or MRISegmentationConfig()
    start_t = time.perf_counter()

    prep = preprocess_mri_volume(nifti_path, target_spacing_mm=cfg.target_spacing_mm)
    model, is_trained = load_mri_model(cfg, checkpoint_path=checkpoint_path)

    with torch.no_grad():
        inp = prep["tensor"].to(cfg.device)
        logits = sliding_window_inference(
            inputs=inp,
            roi_size=cfg.roi_size,
            sw_batch_size=1,
            predictor=model,
            overlap=0.25,
        )
        pred_classes = torch.argmax(logits, dim=1).squeeze(0).cpu().numpy().astype(np.uint8)

    # Map internal class 3 -> BraTS Enhancing Tumour label 4
    pred_brats = pred_classes.copy()
    pred_brats[pred_classes == 3] = 4

    output_mask_path.parent.mkdir(parents=True, exist_ok=True)
    nib.save(nib.Nifti1Image(pred_brats, prep["canonical_affine"]), str(output_mask_path))

    unique_vals, counts = np.unique(pred_brats, return_counts=True)
    label_counts = {int(k): int(v) for k, v in zip(unique_vals, counts)}
    tumour_labels = [int(k) for k in unique_vals if int(k) != 0]

    elapsed_ms = round((time.perf_counter() - start_t) * 1000.0, 2)

    return {
        "segmentation_path": str(output_mask_path),
        "model_name": cfg.model_name,
        "model_version": cfg.model_version,
        "device": cfg.device,
        "is_trained": is_trained,
        "inference_status": "completed_trained" if is_trained else "completed_untrained_architecture_demo",
        "inference_type": "actual_ai_checkpoint" if is_trained else "untrained_architecture_demo",
        "processing_time_ms": elapsed_ms,
        "available_tumour_labels": [
            {"label_id": lid, "name": cfg.label_map.get(lid, f"Label {lid}")}
            for lid in tumour_labels
        ],
        "label_voxel_counts": label_counts,
        "preprocessing": {
            "original_shape": prep["original_shape"],
            "resampled_shape": prep["resampled_shape"],
            "canonical_orientation": prep["canonical_orientation"],
            "normalization": prep["normalization"],
        },
    }
