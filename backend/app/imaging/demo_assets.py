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


def _generate_tt001_anatomical_phantom(
    mri_vol_path: Path,
    mri_seg_path: Path,
    mri_anat_path: Path,
) -> None:
    """Create a (64, 64, 48) synthetic anatomical phantom with hemispheres, fissure, cerebellum, brainstem, ventricles & multi-subregion tumour."""
    shape = (64, 64, 48)
    xx, yy, zz = np.ogrid[: shape[0], : shape[1], : shape[2]]
    # Coordinates: x = Left-Right (center 32), y = Posterior-Anterior (center 32), z = Inferior-Superior (center 24)
    dx = xx - 32.0
    dy = yy - 32.0
    dz = zz - 22.0

    # Subtle anatomical lobe contour modulation (deterministic synthetic phantom)
    lobe_mod = 1.0 + 0.06 * np.sin(dy / 7.0) * np.cos(dz / 6.0)
    cerebrum_ellipsoid = ((dx / 22.0) ** 2 + (dy / 26.0) ** 2 + ((dz - 3.0) / 17.5) ** 2) <= lobe_mod

    # Longitudinal fissure separating left and right cerebral hemispheres
    fissure = (np.abs(dx) < 1.2) & (dz > -2.0)
    superior_cortex = dz > -6.0
    hemispheres = cerebrum_ellipsoid & superior_cortex & (~fissure)

    # Cerebellum (posterior-inferior bilateral lobes)
    cereb_l = (((dx + 8.5) / 8.5) ** 2 + ((dy + 13.0) / 8.0) ** 2 + ((dz + 9.5) / 6.5) ** 2) <= 1.0
    cereb_r = (((dx - 8.5) / 8.5) ** 2 + ((dy + 13.0) / 8.0) ** 2 + ((dz + 9.5) / 6.5) ** 2) <= 1.0
    cerebellum = (cereb_l | cereb_r) & (~hemispheres)

    # Brainstem (central inferior)
    brainstem = ((dx / 4.2) ** 2 + ((dy + 3.0) / 4.5) ** 2 <= 1.0) & (dz >= -18.0) & (dz <= -2.0)

    # Lateral ventricles (bilateral interior cavities)
    vent_l = (((dx + 4.5) / 2.8) ** 2 + ((dy - 1.0) / 8.5) ** 2 + ((dz - 3.5) / 3.2) ** 2) <= 1.0
    vent_r = (((dx - 4.5) / 2.8) ** 2 + ((dy - 1.0) / 8.5) ** 2 + ((dz - 3.5) / 3.2) ** 2) <= 1.0
    ventricles = (vent_l | vent_r) & hemispheres

    # Irregular multi-subregion tumour phantom in Left Frontal Lobe (x < 32, y > 32)
    tx, ty, tz = xx - 22.0, yy - 41.0, zz - 27.0
    irreg = 1.0 + 0.14 * np.sin(tx * 0.6) * np.cos(ty * 0.5)
    ed_dist = ((tx / 7.5) ** 2 + (ty / 7.2) ** 2 + (tz / 6.2) ** 2) <= irreg
    et_dist = ((tx / 5.2) ** 2 + (ty / 5.0) ** 2 + (tz / 4.4) ** 2) <= irreg
    ncr_dist = ((tx / 2.6) ** 2 + (ty / 2.4) ** 2 + (tz / 2.2) ** 2) <= 1.0

    # Anatomy label map: 1=Brain, 10=Cerebellum, 11=Brainstem, 12=Ventricles
    anat = np.zeros(shape, dtype=np.uint8)
    anat[hemispheres] = 1
    anat[cerebellum] = 10
    anat[brainstem] = 11
    anat[ventricles] = 12

    # Tumour segmentation mask (BraTS labels: 2=ED, 4=ET, 1=NCR)
    seg = np.zeros(shape, dtype=np.uint8)
    seg[ed_dist & hemispheres] = 2
    seg[et_dist & hemispheres] = 4
    seg[ncr_dist & hemispheres] = 1

    # Synthetic T1c intensity volume
    vol = np.zeros(shape, dtype=np.float32)
    vol[anat == 1] = 125.0
    vol[anat == 10] = 110.0
    vol[anat == 11] = 115.0
    vol[anat == 12] = 35.0
    vol[seg == 2] = 90.0
    vol[seg == 4] = 235.0
    vol[seg == 1] = 55.0

    affine = np.eye(4, dtype=np.float32)
    nib.save(nib.Nifti1Image(vol, affine), str(mri_vol_path))
    nib.save(nib.Nifti1Image(seg, affine), str(mri_seg_path))
    nib.save(nib.Nifti1Image(anat, affine), str(mri_anat_path))


def ensure_tt001_demo_assets(data_dir: Path) -> Dict[str, Any]:
    """Generate idempotent synthetic NIfTI phantom volumes, anatomical GLB & iUS frames for TT-001."""
    mri_dir = organize_mri_storage(data_dir, "TT-001", is_synthetic=True)
    us_dir = data_dir / "synthetic_demo" / "TT-001" / "ultrasound"
    us_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = data_dir / "manifests" / "tt001_manifest.json"

    mri_vol_path = mri_dir / "TT001_T1c_synthetic_demo.nii.gz"
    mri_seg_path = mri_dir / "TT001_seg_synthetic_demo.nii.gz"
    mri_anat_path = mri_dir / "TT001_anatomy_synthetic_demo.nii.gz"

    if not mri_vol_path.exists() or not mri_seg_path.exists() or not mri_anat_path.exists():
        _generate_tt001_anatomical_phantom(mri_vol_path, mri_seg_path, mri_anat_path)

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

    glb_out = data_dir / "synthetic_demo" / "TT-001" / "models" / "TT001_brain_twin_synthetic_demo.glb"
    glb_high = data_dir / "synthetic_demo" / "TT-001" / "models" / "TT001_brain_twin_synthetic_demo_high.glb"

    models_meta = export_nifti_phantom_to_glb(
        mri_vol_path,
        mri_seg_path,
        glb_out,
        is_synthetic=True,
        anatomy_mask_path=mri_anat_path,
        smooth_iterations=6,
        step_size=2,
    )
    export_nifti_phantom_to_glb(
        mri_vol_path,
        mri_seg_path,
        glb_high,
        is_synthetic=True,
        anatomy_mask_path=mri_anat_path,
        smooth_iterations=6,
        step_size=1,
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
            "anatomy_path": str(mri_anat_path),
            "format": "NIfTI (.nii.gz)",
        },
        "models_3d": models_meta,
        "ultrasound": {
            "temporal_type": "independent_frames",
            "frame_count": len(us_pairs),
            "format": "NIfTI (.nii.gz)",
            "frames": us_pairs,
        },
    }
    write_dataset_manifest(manifest, manifest_path)
    return manifest
