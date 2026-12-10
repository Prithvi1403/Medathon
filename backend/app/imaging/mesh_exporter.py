"""NIfTI-to-GLB 3D anatomical surface mesh exporter for TumorTwin 4D."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import nibabel as nib
import numpy as np
from skimage.measure import marching_cubes
import trimesh


def _extract_smoothed_surface(
    binary_mask: np.ndarray,
    affine: np.ndarray,
    center_offset: np.ndarray,
    scale_factor: float,
    color_rgba: List[int],
    smooth_iterations: int = 8,
    step_size: int = 1,
) -> Optional[trimesh.Trimesh]:
    if np.count_nonzero(binary_mask) < 12:
        return None
    try:
        verts, faces, _, _ = marching_cubes(
            binary_mask.astype(np.float32), level=0.5, step_size=step_size
        )
    except ValueError:
        if step_size == 1:
            return None
        verts, faces, _, _ = marching_cubes(binary_mask.astype(np.float32), level=0.5)
    verts = (nib.affines.apply_affine(affine, verts) - center_offset) * scale_factor
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=True)
    if smooth_iterations > 0 and len(mesh.faces) > 20:
        try:
            trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=-0.53, iterations=smooth_iterations)
        except Exception:
            pass
    mesh.fix_normals()
    mesh.visual.face_colors = np.tile(np.array(color_rgba, dtype=np.uint8), (len(mesh.faces), 1))
    return mesh


def export_nifti_phantom_to_glb(
    mri_volume_path: Path,
    seg_mask_path: Path,
    output_glb_path: Path,
    is_synthetic: bool = True,
    anatomy_mask_path: Optional[Path] = None,
    smooth_iterations: int = 8,
    step_size: int = 1,
) -> Dict[str, Any]:
    """Generate a multi-layer anatomical GLB scene from MRI, tumour, and optional anatomy masks."""
    mri_img = nib.load(str(mri_volume_path))
    seg_img = nib.load(str(seg_mask_path))

    mri_data = np.asarray(mri_img.dataobj)
    seg_data = np.asarray(seg_img.dataobj)
    if mri_data.ndim != 3 or seg_data.shape != mri_data.shape:
        raise ValueError("MRI and segmentation must be matching 3D volumes.")
    if not np.all(np.isfinite(mri_data)) or not np.all(np.isfinite(seg_data)):
        raise ValueError("MRI and segmentation must contain finite voxel values.")
    if not np.allclose(mri_img.affine, seg_img.affine, atol=1e-3):
        raise ValueError("MRI and segmentation spatial transforms do not match.")
    affine = np.asarray(mri_img.affine, dtype=np.float64)
    linear = affine[:3, :3]
    if not np.allclose(linear, np.diag(np.diag(linear)), atol=1e-4) or np.any(np.diag(linear) <= 0):
        raise ValueError("Volumes must be reoriented to axis-aligned RAS coordinates before mesh export.")
    zooms = tuple(float(z) for z in np.diag(linear))
    voxel_vol_cm3 = abs(float(np.linalg.det(linear))) / 1000.0

    anatomy_data = None
    if anatomy_mask_path is not None:
        anatomy_img = nib.load(str(anatomy_mask_path))
        anatomy_data = np.asarray(anatomy_img.dataobj)
        if anatomy_data.shape != mri_data.shape or not np.allclose(anatomy_img.affine, affine, atol=1e-3):
            raise ValueError("Anatomy mask must match the MRI shape and spatial transform.")

    if anatomy_data is not None:
        brain_mask = anatomy_data == 1
    else:
        brain_mask = mri_data > 10.0

    coords = np.argwhere(brain_mask | (seg_data > 0))
    if len(coords) == 0:
        raise ValueError("Cannot export GLB: empty brain mask volume.")

    physical_coords = nib.affines.apply_affine(affine, coords)
    center_offset = physical_coords.mean(axis=0)
    max_extent = float(np.max(physical_coords.max(axis=0) - physical_coords.min(axis=0)))
    scale_factor = 2.6 / max(max_extent, 1.0)

    scene = trimesh.Scene()
    structures_meta: List[Dict[str, Any]] = []
    suffix = "_Synthetic" if is_synthetic else ""

    def add_layer(
        mask: np.ndarray,
        node_name: str,
        label: str,
        role: str,
        color_rgba: List[int],
        iters: int,
    ) -> None:
        mesh = _extract_smoothed_surface(
            mask, affine, center_offset, scale_factor, color_rgba,
            smooth_iterations=iters, step_size=step_size
        )
        if mesh is None:
            return
        scene.add_geometry(mesh, node_name=node_name, geom_name=node_name)
        voxels = int(np.count_nonzero(mask))
        structures_meta.append(
            {
                "node_name": node_name,
                "label": label,
                "role": role,
                "vertices": int(len(mesh.vertices)),
                "faces": int(len(mesh.faces)),
                "volume_cm3": round(voxels * voxel_vol_cm3, 3),
                "color_hex": "#{:02x}{:02x}{:02x}".format(*color_rgba[:3]),
                "default_opacity": round(color_rgba[3] / 255.0, 2),
            }
        )

    # 1. Cerebral Parenchyma (muted anatomical grey-ivory)
    add_layer(
        brain_mask,
        f"Brain_Parenchyma{suffix}",
        "Cerebral Hemispheres" + (" (Synthetic)" if is_synthetic else ""),
        "brain",
        [204, 196, 188, 225],
        smooth_iterations,
    )

    # 2. Optional segmented anatomical structures (Cerebellum, Brainstem, Ventricles)
    if anatomy_data is not None:
        add_layer(
            anatomy_data == 10,
            f"Cerebellum{suffix}",
            "Cerebellum" + (" (Synthetic)" if is_synthetic else ""),
            "cerebellum",
            [176, 166, 156, 235],
            smooth_iterations,
        )
        add_layer(
            anatomy_data == 11,
            f"Brainstem{suffix}",
            "Brainstem" + (" (Synthetic)" if is_synthetic else ""),
            "brainstem",
            [190, 178, 164, 240],
            max(4, smooth_iterations // 2),
        )
        add_layer(
            anatomy_data == 12,
            f"Ventricles{suffix}",
            "Lateral Ventricles" + (" (Synthetic)" if is_synthetic else ""),
            "ventricles",
            [98, 148, 192, 200],
            max(4, smooth_iterations // 2),
        )

    # 3. Tumour Subregions from actual segmentation mask (careful mild smoothing)
    tumour_iters = max(2, smooth_iterations // 2)
    add_layer(
        seg_data == 4,
        f"Tumour_ET{suffix}",
        "Enhancing Tumour (ET)",
        "tumour",
        [208, 70, 66, 245],
        tumour_iters,
    )
    add_layer(
        seg_data == 1,
        f"Tumour_NCR{suffix}",
        "Necrotic Core (NCR/NET)",
        "tumour_subregion",
        [142, 48, 45, 245],
        tumour_iters,
    )
    add_layer(
        seg_data == 2,
        f"Tumour_ED{suffix}",
        "Peritumoral Edema (ED)",
        "tumour_subregion",
        [214, 162, 74, 150],
        tumour_iters,
    )
    # Fallback if segmentation uses binary label > 0 without BraTS 1/2/4 classes
    if not np.any((seg_data == 1) | (seg_data == 2) | (seg_data == 4)) and np.any(seg_data > 0):
        add_layer(
            seg_data > 0,
            f"Tumour_Segmentation{suffix}",
            "Segmented Tumour Region",
            "tumour",
            [208, 70, 66, 245],
            tumour_iters,
        )

    output_glb_path.parent.mkdir(parents=True, exist_ok=True)
    glb_bytes = scene.export(file_type="glb")
    output_glb_path.write_bytes(glb_bytes)

    meta = {
        "glb_path": str(output_glb_path),
        "file_name": output_glb_path.name,
        "format": "GLB",
        "is_synthetic": is_synthetic,
        "shape": [int(s) for s in mri_data.shape[:3]],
        "voxel_spacing_mm": [round(z, 3) for z in zooms],
        "center_offset_mm": [round(float(c), 3) for c in center_offset],
        "scale_factor": round(float(scale_factor), 6),
        "scene_origin": [round(float(v), 6) for v in (affine[:3, 3] - center_offset) * scale_factor],
        "scene_axis_step": [round(float(v), 6) for v in np.diag(linear) * scale_factor],
        "mesh_step_size": step_size,
        "structures": structures_meta,
        "nodes": [
            {
                "name": s["node_name"],
                "role": s["role"],
                "vertices": s["vertices"],
                "faces": s["faces"],
            }
            for s in structures_meta
        ],
    }

    meta_path = output_glb_path.with_suffix(".meta.json")
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta
