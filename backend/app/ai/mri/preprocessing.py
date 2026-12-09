"""MRI preprocessing: orientation check, resampling, z-score normalization, tensor prep."""

from pathlib import Path
from typing import Any, Dict, Tuple
import nibabel as nib
import numpy as np
from scipy.ndimage import zoom
import torch


def preprocess_mri_volume(
    nifti_path: Path,
    target_spacing_mm: Tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> Dict[str, Any]:
    """Load and preprocess an MRI NIfTI volume while preserving the original file."""
    if not nifti_path.exists():
        raise FileNotFoundError(f"MRI volume not found: {nifti_path}")

    orig_img = nib.load(str(nifti_path))
    orig_shape = tuple(int(s) for s in orig_img.shape[:3])
    orig_axcodes = "".join(nib.aff2axcodes(orig_img.affine))

    # Canonical RAS reorientation
    canon_img = nib.as_closest_canonical(orig_img)
    canon_axcodes = "".join(nib.aff2axcodes(canon_img.affine))
    data = np.asarray(canon_img.get_fdata(dtype=np.float32))
    if data.ndim == 4:
        data = data[..., 0]
    if data.ndim != 3 or data.size == 0:
        raise ValueError(f"Expected 3D MRI volume, got shape {data.shape}")
    if not np.all(np.isfinite(data)):
        raise ValueError("MRI volume contains NaN or Inf values.")

    orig_zooms = tuple(float(z) for z in canon_img.header.get_zooms()[:3])
    zoom_factors = tuple(oz / tz for oz, tz in zip(orig_zooms, target_spacing_mm))

    if any(abs(zf - 1.0) > 0.05 for zf in zoom_factors):
        resampled = zoom(data, zoom_factors, order=1)
        was_resampled = True
    else:
        resampled = data
        was_resampled = False

    # Foreground Z-score normalization
    fg_mask = resampled > 0
    if np.any(fg_mask):
        mean_val = float(np.mean(resampled[fg_mask]))
        std_val = float(np.std(resampled[fg_mask]))
        norm = np.zeros_like(resampled, dtype=np.float32)
        norm[fg_mask] = (resampled[fg_mask] - mean_val) / max(std_val, 1e-6)
    else:
        norm = resampled.astype(np.float32)

    # Shape: (B=1, C=1, D, H, W)
    tensor = torch.from_numpy(norm).unsqueeze(0).unsqueeze(0).contiguous()

    return {
        "tensor": tensor,
        "canonical_affine": canon_img.affine,
        "original_shape": list(orig_shape),
        "resampled_shape": [int(s) for s in resampled.shape],
        "original_orientation": orig_axcodes,
        "canonical_orientation": canon_axcodes,
        "original_spacing_mm": [round(z, 3) for z in orig_zooms],
        "target_spacing_mm": list(target_spacing_mm),
        "was_resampled": was_resampled,
        "normalization": "foreground_z_score",
    }
