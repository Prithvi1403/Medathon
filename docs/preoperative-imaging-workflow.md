# TumorTwin 4D — Preoperative Medical Imaging Upload & Case Preparation

## 1. Supported Formats & Sequences
- **3D Volumes:**
  - **NIfTI** (`.nii`, `.nii.gz`) via `nibabel`
  - **NRRD** (`.nrrd`, `.nhdr`) via `SimpleITK`
  - **DICOM Series** (multiple `.dcm` files or a `.zip` archive containing a single `SeriesInstanceUID` with `>= 2` consistent slices) via `pydicom` + `SimpleITK`
- **2D Preview Only:** `.png` / `.jpg` / `.jpeg` (explicitly marked `preview_only_not_3d` and `spatial_calibrated = False`; never accepted as a 3D medical volume).
- **Sequences Supported:** `T1`, `T1c` (T1 with contrast), `T2`, `FLAIR`, `Other` (cases do not require all sequences).

## 2. Processing Steps & Spatial Metadata Preservation
1. **Validation:** Sanitizes filenames (`sanitize_token`), prevents ZIP path-traversal (ZipSlip), verifies actual binary contents, checks 3D dimensions, finite voxel values, and DICOM `SeriesInstanceUID` + slice dimension consistency.
2. **Original vs. Processed Separation:**
   - Original files are stored untouched in `data/{public_datasets|synthetic_demo}/<CASE_CODE>/original/<SEQUENCE>/`.
   - Standardized NIfTI representations are stored separately in `data/{public_datasets|synthetic_demo}/<CASE_CODE>/processed/<SEQUENCE>/`.
3. **Metadata Preserved:** Dimensions, voxel spacing (`mm`), orientation (`RAS`/`LPS`), origin (`mm`), file format, and processing status.
4. **Security & Privacy:** Local storage only; no external transmission; application logs record `case_id` / `study_id` and format rather than patient names or ages. Not claimed as HIPAA/GDPR/FDA-certified without formal compliance assessment.

## 3. Segmentation, 3D Brain Twin & Intraoperative Ultrasound Link
- **No Fake 3D Models:** `POST /api/mri/studies/{study_id}/reconstruct-3d` refuses (`400 Bad Request`) if no valid segmentation mask exists for the study.
- **Mask Import & AI:** Clinicians can import an existing `.nii`/`.nii.gz`/`.nrrd` mask (`POST /api/mri/studies/{study_id}/import-mask`) or run the MONAI 3D U-Net pipeline, keeping original and clinician-edited masks separate.
- **Intraoperative Link:** Preoperative cases are selectable in the Intraoperative Ultrasound workspace with explicit registration & brain-shift warnings.

## 4. Acceptance Test Results
Verified in `backend/tests/test_preop_upload.py::test_preoperative_case_upload_mpr_mask_3d_and_delete`:
- Case creation (`POST /api/cases`), invalid file rejection (`400`), NIfTI upload, 4-slice DICOM ZIP upload, Axial/Coronal/Sagittal MPR with Window/Level, refusal of 3D reconstruction without segmentation, mask import, 3D GLB reconstruction, case reopening (`/api/cases/summary`), and case deletion (`DELETE /api/cases/{id}`).
