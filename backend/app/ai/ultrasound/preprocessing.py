"""Ultrasound preprocessing, validation, and training augmentation."""

from pathlib import Path
from typing import Any, Dict, Optional, Tuple
import cv2
import nibabel as nib
import numpy as np
import torch

SUPPORTED_EXTENSIONS = {".nii", ".gz", ".png", ".jpg", ".jpeg", ".bmp"}


def load_raw_ultrasound_2d(file_path: Path) -> np.ndarray:
    """Load a 2D ultrasound image from .nii/.nii.gz or standard image formats."""
    if not file_path.exists():
        raise FileNotFoundError(f"Ultrasound file not found: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS and not file_path.name.endswith(".nii.gz"):
        raise ValueError(f"Unsupported ultrasound image format: {file_path.name}")

    if file_path.name.endswith(".nii.gz") or suffix == ".nii":
        arr = np.asarray(nib.load(str(file_path)).dataobj, dtype=np.float32)
        if arr.ndim == 3:
            arr = arr[:, :, arr.shape[2] // 2]
        elif arr.ndim != 2:
            raise ValueError(f"Expected 2D ultrasound frame, got shape {arr.shape}")
        return arr

    arr = cv2.imread(str(file_path), cv2.IMREAD_GRAYSCALE)
    if arr is None:
        raise ValueError(f"Failed to decode ultrasound image: {file_path.name}")
    return arr.astype(np.float32)


def preprocess_ultrasound_frame(
    file_path: Path,
    target_size: Tuple[int, int] = (128, 128),
) -> Dict[str, Any]:
    """Validate, resize, normalize, and prepare a (1, 1, H, W) tensor."""
    raw = load_raw_ultrasound_2d(file_path)
    if raw.size == 0 or not np.all(np.isfinite(raw)):
        raise ValueError("Invalid ultrasound frame: empty or contains NaN/Inf.")

    orig_shape = [int(raw.shape[0]), int(raw.shape[1])]
    resized = cv2.resize(raw, (target_size[1], target_size[0]), interpolation=cv2.INTER_LINEAR)

    vmin, vmax = float(np.min(resized)), float(np.max(resized))
    mean_v, std_v = float(np.mean(resized)), float(np.std(resized))
    norm = (resized - mean_v) / max(std_v, 1e-6)

    tensor = torch.from_numpy(norm.astype(np.float32)).unsqueeze(0).unsqueeze(0).contiguous()
    display_u8 = ((resized - vmin) / max(vmax - vmin, 1e-6) * 255.0).clip(0, 255).astype(np.uint8)

    return {
        "tensor": tensor,
        "display_u8": display_u8,
        "raw": raw,
        "original_shape": orig_shape,
        "target_size": list(target_size),
    }


def preprocess_ultrasound_mask(
    mask_path: Path,
    target_size: Tuple[int, int] = (128, 128),
) -> np.ndarray:
    """Load and binarize a 2D ultrasound segmentation mask."""
    raw_mask = load_raw_ultrasound_2d(mask_path)
    resized = cv2.resize(raw_mask, (target_size[1], target_size[0]), interpolation=cv2.INTER_NEAREST)
    return (resized > 0).astype(np.uint8)


def augment_ultrasound_pair(
    image_tensor: torch.Tensor,
    mask_tensor: torch.Tensor,
    rng: Optional[np.random.Generator] = None,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Apply simple training augmentations (horizontal flip + intensity jitter)."""
    rng = rng or np.random.default_rng()
    img = image_tensor.clone()
    msk = mask_tensor.clone()
    if rng.random() < 0.5:
        img = torch.flip(img, dims=[-1])
        msk = torch.flip(msk, dims=[-1])
    gain = float(rng.uniform(0.9, 1.1))
    bias = float(rng.uniform(-0.1, 0.1))
    img = img * gain + bias
    return img, msk
