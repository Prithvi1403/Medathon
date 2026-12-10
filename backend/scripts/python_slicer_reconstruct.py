"""Reproducible 3D Slicer (PythonSlicer + VTK 9.6) anatomical mesh reconstruction for ReMIND-048.

Uses VTK DiscreteFlyingEdges3D + WindowedSincPolyDataFilter + QuadricDecimation + PolyDataNormals
in exact RAS physical coordinates (mm) from the NIfTI sform/qform affine.
"""

import json
import os
from pathlib import Path

import SimpleITK as sitk
import numpy as np
import vtk
from vtk.util import numpy_support


def sitk_mask_to_vtk_ras(mask_path: Path) -> vtk.vtkPolyData:
    pass


def reconstruct_layer(
    mask_path: Path,
    out_stl: Path,
    pass_band: float = 0.05,
    smooth_iters: int = 20,
    target_reduction: float = 0.0,
) -> dict:
    sitk_img = sitk.ReadImage(str(mask_path))
    arr_zyx = (sitk.GetArrayFromImage(sitk_img) > 0).astype(np.uint8)
    if np.count_nonzero(arr_zyx) == 0:
        raise RuntimeError(f"Empty mask in {mask_path}")

    nz, ny, nx = arr_zyx.shape
    vtk_arr = numpy_support.numpy_to_vtk(arr_zyx.ravel(order="C"), deep=True, array_type=vtk.VTK_UNSIGNED_CHAR)
    img = vtk.vtkImageData()
    img.SetDimensions(nx, ny, nz)
    img.SetSpacing(1.0, 1.0, 1.0)
    img.SetOrigin(0.0, 0.0, 0.0)
    img.GetPointData().SetScalars(vtk_arr)

    fe = vtk.vtkDiscreteFlyingEdges3D()
    fe.SetInputData(img)
    fe.SetValue(0, 1)
    fe.ComputeNormalsOff()
    fe.Update()

    poly = fe.GetOutput()
    if poly.GetNumberOfCells() == 0:
        raise RuntimeError(f"Empty surface for {mask_path}")

    # Transform IJK -> LPS (SimpleITK) -> RAS (mm)
    sp = sitk_img.GetSpacing()
    ori = sitk_img.GetOrigin()
    dir_mat = np.array(sitk_img.GetDirection(), dtype=np.float64).reshape(3, 3)
    # LPS_to_RAS = diag(-1, -1, 1)
    lps_to_ras = np.diag([-1.0, -1.0, 1.0])
    ras_rot = lps_to_ras @ (dir_mat * np.array(sp)[None, :])
    ras_ori = lps_to_ras @ np.array(ori)

    ijk_to_ras = vtk.vtkMatrix4x4()
    ijk_to_ras.Identity()
    for r in range(3):
        for c in range(3):
            ijk_to_ras.SetElement(r, c, float(ras_rot[r, c]))
        ijk_to_ras.SetElement(r, 3, float(ras_ori[r]))

    tf = vtk.vtkTransform()
    tf.SetMatrix(ijk_to_ras)
    tf_filter = vtk.vtkTransformPolyDataFilter()
    tf_filter.SetInputData(poly)
    tf_filter.SetTransform(tf)
    tf_filter.Update()
    poly = tf_filter.GetOutput()

    # WindowedSinc smoothing (same family as 3D Slicer ClosedSurface smoothing)
    smoother = vtk.vtkWindowedSincPolyDataFilter()
    smoother.SetInputData(poly)
    smoother.SetNumberOfIterations(smooth_iters)
    smoother.BoundarySmoothingOff()
    smoother.FeatureEdgeSmoothingOff()
    smoother.SetPassBand(pass_band)
    smoother.NonManifoldSmoothingOn()
    smoother.NormalizeCoordinatesOn()
    smoother.Update()
    poly = smoother.GetOutput()

    if target_reduction > 0.0 and poly.GetNumberOfCells() > 5000:
        decimate = vtk.vtkQuadricDecimation()
        decimate.SetInputData(poly)
        decimate.SetTargetReduction(target_reduction)
        decimate.Update()
        poly = decimate.GetOutput()

    normals = vtk.vtkPolyDataNormals()
    normals.SetInputData(poly)
    normals.ComputePointNormalsOn()
    normals.ComputeCellNormalsOn()
    normals.SplittingOff()
    normals.ConsistencyOn()
    normals.AutoOrientNormalsOn()
    normals.Update()
    poly = normals.GetOutput()

    out_stl.parent.mkdir(parents=True, exist_ok=True)
    writer = vtk.vtkSTLWriter()
    writer.SetFileName(str(out_stl))
    writer.SetInputData(poly)
    writer.SetFileTypeToBinary()
    writer.Write()

    bounds = poly.GetBounds()
    return {
        "stl_file": out_stl.name,
        "vertices": int(poly.GetNumberOfPoints()),
        "faces": int(poly.GetNumberOfCells()),
        "bounds_ras_mm": [round(float(b), 2) for b in bounds],
    }


def main() -> None:
    repo_root = Path(os.environ.get("TUMORTWIN_ROOT", Path(__file__).resolve().parents[2]))
    case_dir = repo_root / "data" / "public_datasets" / "ReMIND" / "ReMIND-048"
    seg_dir = case_dir / "segmentations"
    out_dir = case_dir / "models" / "slicer_meshes"
    out_dir.mkdir(parents=True, exist_ok=True)

    specs = [
        ("Brain", seg_dir / "ReMIND-048_cerebrum_T1c.nii.gz", 0.08, 25, 0.72),
        ("Primary_Tumour", seg_dir / "ReMIND-048_tumor_in_T1c.nii.gz", 0.12, 20, 0.25),
        ("Residual_Tumour", seg_dir / "ReMIND-048_tumor_residual_in_T1c.nii.gz", 0.12, 20, 0.20),
        ("Previous_Cavity", seg_dir / "ReMIND-048_cavity_T1c.nii.gz", 0.12, 20, 0.20),
    ]

    exported = []
    for name, mask_path, pass_band, iters, decimate in specs:
        if not mask_path.exists():
            continue
        print(f"Reconstructing {name} via 3D Slicer VTK...")
        info = reconstruct_layer(
            mask_path=mask_path,
            out_stl=out_dir / f"ReMIND-048_{name}.stl",
            pass_band=pass_band,
            smooth_iters=iters,
            target_reduction=decimate,
        )
        exported.append({"name": name, "source_mask": str(mask_path), **info})
        print(f"  -> {info}")

    meta = {
        "case_code": "ReMIND-048",
        "tool": f"3D Slicer 5.12.4 PythonSlicer (VTK {vtk.vtkVersion.GetVTKVersion()})",
        "coordinate_system": "RAS (mm)",
        "exported_structures": exported,
    }
    (out_dir / "slicer_export_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("Slicer VTK reconstruction complete!")


if __name__ == "__main__":
    main()
