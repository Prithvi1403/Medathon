"""Ultrasound image/mask loading, correspondence validation, and manifest management."""

import json
from pathlib import Path
from typing import Any, Dict, List
import cv2
import nibabel as nib
import numpy as np


def _load_2d_or_3d_array(file_path: Path) -> Dict[str, Any]:
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    if file_path.name.endswith(".nii.gz") or file_path.suffix.lower() == ".nii":
        img = nib.load(str(file_path))
        arr = np.asarray(img.dataobj)
        zooms = [float(z) for z in img.header.get_zooms()[:2]]
        return {
            "array": arr,
            "format": "NIfTI",
            "shape": [int(s) for s in arr.shape],
            "pixel_spacing_mm": zooms,
        }

    arr = cv2.imread(str(file_path), cv2.IMREAD_UNCHANGED)
    if arr is None:
        raise ValueError(f"Unsupported or unreadable ultrasound image: {file_path}")
    return {
        "array": arr,
        "format": file_path.suffix.lstrip(".").upper(),
        "shape": [int(s) for s in arr.shape],
        "pixel_spacing_mm": None,
    }


def load_ultrasound_image(file_path: Path) -> Dict[str, Any]:
    """Load an ultrasound image (.nii.gz, .nii, .png, .jpg) and extract metadata."""
    loaded = _load_2d_or_3d_array(file_path)
    arr = loaded["array"]
    return {
        "file_path": str(file_path),
        "file_name": file_path.name,
        "format": loaded["format"],
        "shape": loaded["shape"],
        "dimensions": " x ".join(str(s) for s in loaded["shape"][:2]),
        "pixel_spacing_mm": loaded["pixel_spacing_mm"],
        "intensity_min": float(np.min(arr)),
        "intensity_max": float(np.max(arr)),
        "valid": True,
    }


def load_ultrasound_mask(mask_path: Path) -> Dict[str, Any]:
    """Load an ultrasound segmentation mask and inspect label values."""
    loaded = _load_2d_or_3d_array(mask_path)
    arr = loaded["array"]
    unique_labels = [int(v) for v in np.unique(arr)]
    foreground_pixels = int(np.count_nonzero(arr > 0))
    return {
        "file_path": str(mask_path),
        "file_name": mask_path.name,
        "format": loaded["format"],
        "shape": loaded["shape"],
        "unique_labels": unique_labels,
        "foreground_pixels": foreground_pixels,
        "valid": True,
    }


def validate_image_mask_correspondence(image_path: Path, mask_path: Path) -> Dict[str, Any]:
    """Verify that an ultrasound image and its mask exist and share spatial dimensions."""
    img_info = load_ultrasound_image(image_path)
    mask_info = load_ultrasound_mask(mask_path)
    img_spatial = img_info["shape"][:2]
    mask_spatial = mask_info["shape"][:2]
    matches = img_spatial == mask_spatial
    return {
        "image_file": image_path.name,
        "mask_file": mask_path.name,
        "image_shape": img_info["shape"],
        "mask_shape": mask_info["shape"],
        "spatial_match": matches,
        "foreground_pixels": mask_info["foreground_pixels"],
        "valid": matches,
    }


def write_dataset_manifest(manifest: Dict[str, Any], manifest_path: Path) -> Path:
    """Persist dataset provenance & file index manifest to JSON."""
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest_path


def read_dataset_manifest(manifest_path: Path) -> Dict[str, Any]:
    """Read dataset manifest JSON."""
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")
    return json.loads(manifest_path.read_text(encoding="utf-8"))
