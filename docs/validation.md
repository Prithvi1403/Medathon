# TumorTwin 4D — Validation & Testing Log

## Phase 1 Verification Results (2026-12-10)
- [x] **Frontend TypeScript & Vite Build:** `npm run build` (`tsc -b && vite build`) exited with code `0`.
- [x] **Backend Pytest Suite:** `backend/.venv/Scripts/pytest.exe -v` passed (`tests/test_foundation.py::test_health_and_routers PASSED`).
- [x] **Live Backend & Proxy:** Verified `/api/health`, `/api/cases`, `/api/ai/models` via `127.0.0.1:5173/api/*`.

## Phase 2 Verification Results (2026-12-10)
- [x] **Medical Imaging Loaders & `TT-001` Tests:** `backend/.venv/Scripts/pytest.exe -v` passed (`2 passed` including `tests/test_phase2_imaging.py::test_tt001_case_and_imaging_metadata`):
  - Verified `TT-001` seeded with `is_synthetic = True` and `data_source = "SYNTHETIC_DEMO"`.
  - Verified 3D NIfTI MRI phantom (`64 x 64 x 48`) loads via `nibabel` and metadata is preserved.
  - Verified 3 synthetic 2D NIfTI ultrasound frames (`128 x 128`) and masks load and pass spatial correspondence validation (`spatial_match = True`, `foreground_pixels > 0`).
  - Verified `tt001_manifest.json` records `paired_mri_us = False` and `temporal_type = "independent_frames"`.
- [x] **Phase 2 Frontend Build:** `tsc -b && vite build` including `CaseDetailPage.tsx` verified.

## Phase 3 Verification Results (2026-12-10)
- [x] **3D Brain Twin GLB Export & APIs:** `backend/.venv/Scripts/pytest.exe -v` passed (`3 passed` including `tests/test_phase3_brain_twin.py::test_brain_twin_model_and_missing_case`):
  - Verified `TT001_brain_twin_synthetic_demo.glb` exports cleanly from NIfTI masks with `glTF` binary magic header.
  - Verified `GET /api/brain-twin/{id}` reports `has_model = True`, `is_synthetic = True`, and serves `model/gltf-binary`.
  - Verified missing-model case returns `has_model = False` and `404` on `/model` without fabricating anatomy.
- [ ] **Live Browser WebGL / FPS Check:** Automated Chrome inspection unavailable (`DevToolsActivePort` not enabled).

## Phase 4 Verification Results (2026-12-10)
- [x] **MRI AI Segmentation & Metrics Suite:** `backend/.venv/Scripts/pytest.exe -v` (`tests/test_phase4_mri_ai.py`):
  - Verified deterministic patient-level train/val/test split (`split_patients`).
  - Verified `compute_segmentation_metrics` (Dice, IoU, HD95, Sensitivity, Precision).
  - Verified `POST /api/mri/studies/{id}/segment` executes MONAI 3D U-Net inference on CPU, exports `.nii.gz` mask, and returns `untrained_architecture_demo` status cleanly.
  - Verified `GET /api/mri/studies/{id}/slice/24` returns both MRI PNG and segmentation overlay PNG.
- [x] **Phase 4 Frontend Build:** `tsc -b && vite build` exited with code `0`.
