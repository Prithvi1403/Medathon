"""NIfTI-to-GLB 3D surface mesh exporter for TumorTwin 4D."""

from pathlib import Path
from typing import Any, Dict, Optional
import nibabel as nib
import numpy as np
from skimage.measure import marching_cubes
import trimesh


def _extract_surface(
    binary_mask: np.ndarray,
    spacing: tuple[float, float, float],
    center_offset: np.ndarray,
    scale_factor: float,
    color_rgba: list[int],
) -> Optional[trimesh.Trimesh]:
    if np.count_nonzero(binary_mask) < 8:
        return None
    verts, faces, _, _ = marching_cubes(binary_mask.astype(np.float32), level=0.5, spacing=spacing)
    verts = (verts - center_offset) * scale_factor
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=True)
    mesh.visual.face_colors = np.tile(np.array(color_rgba, dtype=np.uint8), (len(mesh.faces), 1))
    return mesh


def export_nifti_phantom_to_glb(
    mri_volume_path: Path,
    seg_mask_path: Path,
    output_glb_path: Path,
    is_synthetic: bool = True,
) -> Dict[str, Any]:
    """Generate a multi-node GLB scene (Brain + Tumour) from NIfTI masks."""
    mri_img = nib.load(str(mri_volume_path))
    seg_img = nib.load(str(seg_mask_path))

    mri_data = np.asarray(mri_img.dataobj)
    seg_data = np.asarray(seg_img.dataobj)
    zooms = tuple(float(z) for z in mri_img.header.get_zooms()[:3])

    brain_mask = mri_data > 10.0
    tumour_mask = seg_data > 0

    # Center around brain mask centroid and normalize scale to ~2.4 Three.js units
    coords = np.argwhere(brain_mask)
    if len(coords) == 0:
        raise ValueError("Cannot export GLB: empty brain mask volume.")
    physical_coords = coords * np.array(zooms)
    center_offset = physical_coords.mean(axis=0)
    max_extent = float(np.max(physical_coords.max(axis=0) - physical_coords.min(axis=0)))
    scale_factor = 2.6 / max(max_extent, 1.0)

    scene = trimesh.Scene()
    nodes_meta = []

    brain_mesh = _extract_surface(
        brain_mask,
        zooms,
        center_offset,
        scale_factor,
        color_rgba=[56, 189, 248, 95],  # Translucent clinical cyan
    )
    if brain_mesh is not None:
        node_name = "Brain_Shell_Synthetic" if is_synthetic else "Brain_Shell"
        scene.add_geometry(brain_mesh, node_name=node_name, geom_name=node_name)
        nodes_meta.append(
            {
                "name": node_name,
                "role": "brain",
                "vertices": int(len(brain_mesh.vertices)),
                "faces": int(len(brain_mesh.faces)),
            }
        )

    tumour_mesh = _extract_surface(
        tumour_mask,
        zooms,
        center_offset,
        scale_factor,
        color_rgba=[244, 63, 94, 235],  # High-contrast tumour highlight
    )
    if tumour_mesh is not None:
        node_name = "Tumour_Phantom_Synthetic" if is_synthetic else "Tumour_Segmentation"
        scene.add_geometry(tumour_mesh, node_name=node_name, geom_name=node_name)
        nodes_meta.append(
            {
                "name": node_name,
                "role": "tumour",
                "vertices": int(len(tumour_mesh.vertices)),
                "faces": int(len(tumour_mesh.faces)),
            }
        )

    output_glb_path.parent.mkdir(parents=True, exist_ok=True)
    glb_bytes = scene.export(file_type="glb")
    output_glb_path.write_bytes(glb_bytes)

    return {
        "glb_path": str(output_glb_path),
        "file_name": output_glb_path.name,
        "format": "GLB",
        "is_synthetic": is_synthetic,
        "nodes": nodes_meta,
    }
