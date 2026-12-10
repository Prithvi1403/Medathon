"""Reproducible 3D Slicer Python script for MRI-derived Brain & Tumour reconstruction.

Run via:
  "C:\\Users\\HP\\AppData\\Local\\slicer.org\\3D Slicer 5.12.4\\Slicer.exe" ^
    --no-main-window --no-splash --python-script backend\\scripts\\slicer_reconstruct_remind.py
"""

import json
import os
import traceback
from pathlib import Path

import slicer


def main() -> None:
    repo_root = Path(os.environ.get("TUMORTWIN_ROOT", Path(__file__).resolve().parents[2]))
    case_dir = repo_root / "data" / "public_datasets" / "ReMIND" / "ReMIND-048"
    mri_path = case_dir / "mri" / "ReMIND-048_3D_AX_T1_postcontrast.nii.gz"
    seg_dir = case_dir / "segmentations"
    out_dir = case_dir / "models" / "slicer_meshes"
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "slicer_log.txt"
    log_path.write_text("Starting 3D Slicer reconstruction...\n", encoding="utf-8")

    try:
        slicer.mrmlScene.Clear(0)
        ref_vol = slicer.util.loadVolume(str(mri_path))

        layers = [
            ("Cerebrum", seg_dir / "ReMIND-048_cerebrum_T1c.nii.gz", (0.82, 0.78, 0.74), 0.35),
            ("Primary_Tumour", seg_dir / "ReMIND-048_tumor_in_T1c.nii.gz", (0.86, 0.24, 0.24), 0.25),
            ("Residual_Tumour", seg_dir / "ReMIND-048_tumor_residual_in_T1c.nii.gz", (0.94, 0.56, 0.15), 0.25),
            ("Previous_Cavity", seg_dir / "ReMIND-048_cavity_T1c.nii.gz", (0.24, 0.58, 0.88), 0.25),
        ]

        exported = []
        for name, mask_path, color_rgb, smooth_factor in layers:
            if not mask_path.exists():
                continue
            with open(log_path, "a", encoding="utf-8") as lf:
                lf.write(f"Processing {name} from {mask_path.name}...\n")
            label_vol = slicer.util.loadLabelVolume(str(mask_path))
            seg_node = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLSegmentationNode", f"Seg_{name}")
            seg_node.SetReferenceImageGeometryParameterFromVolumeNode(ref_vol)
            slicer.modules.segmentations.logic().ImportLabelmapToSegmentationNode(label_vol, seg_node)

            segmentation = seg_node.GetSegmentation()
            segmentation.SetConversionParameter("Smoothing factor", str(smooth_factor))
            segmentation.SetConversionParameter("Decimation factor", "0.25")
            seg_node.CreateClosedSurfaceRepresentation()

            if segmentation.GetNumberOfSegments() > 0:
                seg_id = segmentation.GetNthSegmentID(0)
                seg_obj = segmentation.GetSegment(seg_id)
                seg_obj.SetName(name)
                seg_obj.SetColor(*color_rgb)

            slicer.modules.segmentations.logic().ExportSegmentsClosedSurfaceRepresentationToFiles(
                str(out_dir),
                seg_node,
                None,
                "STL",
                False,  # False = keep RAS coordinates
                1.0,
                False,
            )
            stl_files = list(out_dir.glob(f"*{name}*.stl"))
            if stl_files:
                exported.append({
                    "name": name,
                    "stl_file": stl_files[0].name,
                    "source_mask": str(mask_path),
                    "color_rgb": list(color_rgb),
                    "smoothing_factor": smooth_factor,
                })

        meta = {
            "case_code": "ReMIND-048",
            "tool": f"3D Slicer {slicer.app.applicationVersion}",
            "reference_mri": str(mri_path),
            "coordinate_system": "RAS (mm)",
            "exported_structures": exported,
        }
        (out_dir / "slicer_export_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        with open(log_path, "a", encoding="utf-8") as lf:
            lf.write("3D Slicer export completed.\n")
    except Exception:
        with open(log_path, "a", encoding="utf-8") as lf:
            lf.write(traceback.format_exc())
    finally:
        slicer.util.exit()


if __name__ == "__main__":
    main()
