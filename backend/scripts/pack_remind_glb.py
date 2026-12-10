"""Pack 3D Slicer STL meshes for ReMIND-048 into optimized & high-detail GLB + metadata JSON."""

import json
from pathlib import Path
from typing import Dict, List, Tuple

import nibabel as nib
import numpy as np
import trimesh


def _ras_to_threejs(verts_ras: np.ndarray, center_ras: np.ndarray, scale: float) -> np.ndarray:
    centered = (verts_ras - center_ras) * scale
    # RAS (X=Right, Y=Anterior, Z=Superior) -> Three.js (X=Right, Y=Superior, Z=Anterior)
    return np.column_stack([centered[:, 0], centered[:, 2], centered[:, 1]])


def _build_glb(
    meshes_info: List[Tuple[str, str, str, Path, List[int]]],
    center_ras: np.ndarray,
    scale: float,
    out_glb: Path,
    meta_out: Path,
    brain_target_faces: int | None = None,
) -> Dict:
    scene = trimesh.Scene()
    structures_meta = []

    for name, label, role, stl_path, color_rgba in meshes_info:
        if not stl_path.exists():
            continue
        mesh = trimesh.load(str(stl_path), force="mesh")
        vol_cm3 = round(abs(float(mesh.volume)) / 1000.0, 2) if mesh.is_watertight else None

        if name == "Brain" and brain_target_faces is not None and len(mesh.faces) > brain_target_faces:
            try:
                mesh = mesh.simplify_quadric_decimation(face_count=brain_target_faces)
            except Exception as exc:
                print(f"  [note] decimation skipped ({exc}); using Slicer STL mesh")

        mesh.vertices = _ras_to_threejs(np.asarray(mesh.vertices), center_ras, scale)
        mesh.fix_normals()
        mesh.visual.face_colors = np.tile(np.array(color_rgba, dtype=np.uint8), (len(mesh.faces), 1))
        scene.add_geometry(mesh, node_name=name, geom_name=name)

        structures_meta.append({
            "node_name": name,
            "name": name,
            "label": label,
            "role": role,
            "color_hex": "#{:02x}{:02x}{:02x}".format(*color_rgba[:3]),
            "default_opacity": 0.72 if name == "Brain" else 0.95,
            "vertices": int(len(mesh.vertices)),
            "triangles": int(len(mesh.faces)),
            "volume_cm3": vol_cm3,
        })

    out_glb.parent.mkdir(parents=True, exist_ok=True)
    out_glb.write_bytes(scene.export(file_type="glb"))

    t1c_path = Path("data/public_datasets/ReMIND/ReMIND-048/mri/ReMIND-048_3D_AX_T1_postcontrast.nii.gz")
    t1c_img = nib.load(str(t1c_path))
    zooms = [round(float(z), 4) for z in t1c_img.header.get_zooms()[:3]]

    meta = {
        "case_code": "ReMIND-048",
        "is_synthetic": False,
        "preparation_tool": "3D Slicer 5.12.4 (VTK 9.6 DiscreteFlyingEdges3D + WindowedSinc + QuadricDecimation)",
        "coordinate_system": "RAS (mm) mapped to Three.js (X=R, Y=S, Z=A)",
        "shape": list(t1c_img.shape[:3]),
        "voxel_spacing_mm": zooms,
        "center_ras_mm": [round(float(v), 3) for v in center_ras],
        "scale_factor": round(float(scale), 6),
        "tumour_centroid_norm": [
            round(float(v), 4)
            for v in np.mean(
                [
                    np.mean(scene.geometry["Primary_Tumour"].vertices, axis=0)
                    if "Primary_Tumour" in scene.geometry
                    else np.zeros(3)
                ],
                axis=0,
            )
        ],
        "structures": structures_meta,
        "unsupported_structures": [
            "Cerebral Vasculature (requires angiography/MRA)",
            "White Matter Tracts (requires DWI/DTI tractography)",
        ],
    }
    meta_out.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def main() -> None:
    case_dir = Path("data/public_datasets/ReMIND/ReMIND-048")
    stl_dir = case_dir / "models" / "slicer_meshes"
    models_dir = case_dir / "models"

    brain_stl = stl_dir / "ReMIND-048_Brain.stl"
    brain_mesh = trimesh.load(str(brain_stl), force="mesh")
    bounds = brain_mesh.bounds  # [[min_x, min_y, min_z], [max_x, max_y, max_z]]
    center_ras = (bounds[0] + bounds[1]) / 2.0
    max_extent = float(np.max(bounds[1] - bounds[0]))
    scale = 1.9 / max(max_extent, 1e-6)

    specs = [
        ("Brain", "Cerebral Cortex (3D Slicer Seg)", "anatomy", stl_dir / "ReMIND-048_Brain_opt.stl", [214, 204, 196, 255]),
        ("Primary_Tumour", "Primary Tumour (FLAIR Seg)", "tumour", stl_dir / "ReMIND-048_Primary_Tumour.stl", [220, 62, 62, 255]),
        ("Residual_Tumour", "Residual Tumour (3D FLAIR Seg)", "tumour", stl_dir / "ReMIND-048_Residual_Tumour.stl", [242, 145, 42, 255]),
        ("Previous_Cavity", "Previous Resection Cavity (T1c Seg)", "anatomy", stl_dir / "ReMIND-048_Previous_Cavity.stl", [62, 150, 226, 255]),
    ]

    print("Building optimized ReMIND-048_brain_twin.glb...")
    meta_opt = _build_glb(
        specs,
        center_ras,
        scale,
        models_dir / "ReMIND-048_brain_twin.glb",
        models_dir / "ReMIND-048_brain_twin.meta.json",
        brain_target_faces=None,
    )
    print("  -> Optimized GLB size:", (models_dir / "ReMIND-048_brain_twin.glb").stat().st_size, "bytes")
    print("Structures:", json.dumps(meta_opt["structures"], indent=2))


if __name__ == "__main__":
    main()
