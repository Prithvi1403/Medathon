"""Clearly labelled synthetic demonstration imaging assets for case TT-001."""

from pathlib import Path
from typing import Dict, Any
import nibabel as nib
import numpy as np

from app.imaging.mesh_exporter import export_nifti_phantom_to_glb
from app.imaging.mri_loader import organize_mri_storage
from app.imaging.ultrasound_loader import (
    validate_image_mask_correspondence,
    write_dataset_manifest,
)


def ensure_tt001_demo_assets(data_dir: Path) -> Dict[str, Any]:
    """Generate idempotent synthetic NIfTI phantom volumes & iUS frames for TT-001."""
    mri_dir = organize_mri_storage(data_dir, "TT-001", is_synthetic=True)
    us_dir = data_dir / "synthetic_demo" / "TT-001" / "ultrasound"
    us_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = data_dir / "manifests" / "tt001_manifest.json"

    mri_vol_path = mri_dir / "TT001_T1c_synthetic_demo.nii.gz"
    mri_seg_path = mri_dir / "TT001_seg_synthetic_demo.nii.gz"

    if not mri_vol_path.exists() or not mri_seg_path.exists():
        shape = (64, 64, 48)
        zz, yy, xx = np.ogrid[: shape[0], : shape[1], : shape[2]]
        # Synthetic cranial ellipsoid + synthetic hyperintense spherical phantom
        brain_dist = ((zz - 32) / 24.0) ** 2 + ((yy - 32) / 22.0) ** 2 + ((xx - 24) / 18.0) ** 2
        lesion_dist = ((zz - 26) / 6.0) ** 2 + ((yy - 36) / 6.0) ** 2 + ((xx - 26) / 5.0) ** 2

        vol = np.zeros(shape, dtype=np.float32)
        vol[brain_dist <= 1.0] = 120.0
        vol[lesion_dist <= 1.0] = 240.0

        seg = np.zeros(shape, dtype=np.uint8)
        seg[lesion_dist <= 1.0] = 4  # BraTS-style ET label on synthetic phantom

        affine = np.eye(4, dtype=np.float32)
        nib.save(nib.Nifti1Image(vol, affine), str(mri_vol_path))
        nib.save(nib.Nifti1Image(seg, affine), str(mri_seg_path))

    # 3 synthetic 2D NIfTI ultrasound frames (matching BraTioUS .nii.gz structure)
    us_pairs = []
    for idx in range(1, 4):
        img_path = us_dir / f"TT001_ius_frame_{idx:03d}_synthetic_demo.nii.gz"
        mask_path = us_dir / f"TT001_ius_mask_{idx:03d}_synthetic_demo.nii.gz"
        if not img_path.exists() or not mask_path.exists():
            h, w = 128, 128
            yy, xx = np.ogrid[:h, :w]
            cx = 64 + (idx - 2) * 6
            cy = 58
            r2 = ((yy - cy) / 14.0) ** 2 + ((xx - cx) / 18.0) ** 2
            rng = np.random.default_rng(seed=100 + idx)
            frame = rng.normal(loc=45.0, scale=12.0, size=(h, w)).clip(0, 255).astype(np.float32)
            frame[r2 <= 1.0] = np.clip(frame[r2 <= 1.0] + 110.0, 0, 255)
            mask = (r2 <= 1.0).astype(np.uint8)
            affine = np.eye(4, dtype=np.float32)
            nib.save(nib.Nifti1Image(frame, affine), str(img_path))
            nib.save(nib.Nifti1Image(mask, affine), str(mask_path))

        correspondence = validate_image_mask_correspondence(img_path, mask_path)
        us_pairs.append(
            {
                "frame_index": idx,
                "image_path": str(img_path),
                "mask_path": str(mask_path),
                "correspondence": correspondence,
            }
        )

    manifest = {
        "case_code": "TT-001",
        "is_synthetic": True,
        "data_source": "SYNTHETIC_DEMO",
        "license": "Synthetic demonstration phantom generated for TumorTwin 4D prototype",
        "paired_mri_us": False,
        "mri": {
            "volume_path": str(mri_vol_path),
            "segmentation_path": str(mri_seg_path),
            "format": "NIfTI (.nii.gz)",
        },
        "models_3d": export_nifti_phantom_to_glb(
            mri_vol_path,
            mri_seg_path,
            data_dir / "synthetic_demo" / "TT-001" / "models" / "TT001_brain_twin_synthetic_demo.glb",
            is_synthetic=True,
        ),
        "ultrasound": {
            "temporal_type": "independent_frames",
            "frame_count": len(us_pairs),
            "format": "NIfTI (.nii.gz)",
            "frames": us_pairs,
        },
    }
    write_dataset_manifest(manifest, manifest_path)
    return manifest
