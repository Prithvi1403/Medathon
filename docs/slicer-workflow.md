# TumorTwin 4D — 3D Slicer Medical Model Preparation Workflow

This document defines the repeatable workflow for preparing 3D brain and tumour surface meshes using **3D Slicer** (or the automated NIfTI-to-GLB fallback exporter for synthetic phantom verification).

## 1. Loading Preoperative MRI
1. Open **3D Slicer** (`5.6+`).
2. Drag and drop the preoperative NIfTI volume (e.g., `T1c.nii.gz` or `FLAIR.nii.gz`) or DICOM series into the 3D Slicer window.
3. Confirm the volume loads in **Volume Rendering** / **Slice Views** (Axial, Sagittal, Coronal) and verify RAS/LPS orientation.

## 2. Loading Segmentation Masks
1. Drag and drop the corresponding segmentation mask (e.g., `seg.nii.gz`), selecting **Description: Segmentation** in the *Add Data* dialog.
2. Open the **Segmentations** module to inspect individual label segments:
   - Label `1`: Necrotic / Non-Enhancing Core (`NCR/NET`)
   - Label `2`: Peritumoral Edema (`ED`)
   - Label `4`: Enhancing Tumour (`ET`)

## 3. Preparing Brain & Tumour Surfaces
1. For the **Brain Surface**, use **Segment Editor** -> *Threshold* (or *SwissSkullStripper* / *HD-BET* mask) to isolate the cortical parenchyma, then apply **Smoothing** (*Median* or *Gaussian*, kernel `2.0 mm`) to remove staircase artifacts.
2. For the **Tumour Surface**, select the tumour segments (`ET`, `NCR/NET`, `ED`) and apply mild surface smoothing (`1.0–1.5 mm`) without altering clinically relevant boundaries.
3. Click **Show 3D** in Segmentations to inspect the closed surface representation.

## 4. Exporting as GLB / GLTF
1. In the **Segmentations** module, expand **Export to files**.
2. Set **File format** to `glTF` / `GLB` (or export `.obj`/`.stl` and convert via `trimesh` to `.glb`).
3. Ensure node names clearly identify structures (`Brain_Shell`, `Tumour_Core`, `Peritumoral_Edema`).
4. Place the exported `.glb` file in:
   - `data/public_datasets/<CASE_CODE>/models/<CASE_CODE>_brain_twin.glb` (for real de-identified research datasets)
   - `data/synthetic_demo/<CASE_CODE>/models/<CASE_CODE>_brain_twin_synthetic_demo.glb` (for synthetic demonstration phantoms)
5. Never label synthetic phantom geometries as real patient anatomy.

## 5. Importing into TumorTwin 4D

1. Create a separate research case in **Patient Cases**. `TT-001` remains the synthetic demo.
2. In **3D Brain Twin**, select that case and import matching, de-identified 3D MRI and tumour segmentation NIfTI files. An optional anatomy labelmap may contain `1` brain, `10` cerebellum, `11` brainstem, and `12` ventricles. These labels are a TumorTwin convention, not a universal atlas convention.
3. All volumes must have identical shape and affine. The importer reorients axis-aligned images to RAS. Resample oblique or sheared images and their masks together before import. Mismatched geometry is rejected rather than silently displayed as aligned.
4. The optimized GLB samples the surface more coarsely than the high-detail GLB. Review both against the source MRI slices; smoothing and mesh sampling cannot recover anatomy absent from the source images or masks.
