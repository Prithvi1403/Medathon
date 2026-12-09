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

## Phase 5 Verification Results (2026-12-10)
- [x] **Ultrasound AI Pipeline & MC-Dropout Tests:** `backend/.venv/Scripts/pytest.exe -v` (`tests/test_phase5_ultrasound_ai.py`):
  - Verified `split_us_patients`, low-contrast quality flag (`low_contrast_or_flat_signal`), and `train_ultrasound_unet` checkpoint + JSON config saving.
  - Verified `GET /api/ultrasound/frames`, `/render`, and `POST /api/ultrasound/frames/1/segment` return `PyTorch-2D-UNet-iUS`, `review_status = "unreviewed"`, quality flags, MC-Dropout uncertainty, and base64 mask & boundary contour PNGs.
- [x] **Phase 5 Frontend Build:** `tsc -b && vite build` exited with code `0`.

## Phase 6 Verification Results (2026-12-10)
- [x] **Ultrasound Input Adapters & WebSocket Streaming Tests:** `backend/.venv/Scripts/pytest.exe -v` (`tests/test_phase6_ultrasound_ws.py`):
  - Verified `SimulatedInputAdapter` sequence listing (`is_ordered_demo_sequence = True`), frame reading, and `IndexError` on missing frames.
  - Verified `ExternalVideoInputAdapter` and `DeviceSDKInputAdapter` raise `NotImplementedError`.
  - Verified `/api/ws/ultrasound` WebSocket connection, initial frame delivery, `step`, `pause`, `stop`, and deduplication of `original_png_base64` on repeated frames.
- [x] **Phase 6 Frontend Build:** `tsc -b && vite build` exited with code `0`.

## Phase 7 Verification Results (2026-12-10)
- [x] **Tumour Assessment Engine Tests:** `backend/.venv/Scripts/pytest.exe -v` (`tests/test_phase7_assessment.py`):
  - Verified `assess_2d_mask` on known synthetic mask (`200 px²`, `20 x 10 px`), uncalibrated (`physical_area_mm2 = None`) vs calibrated (`50.0 mm²`, `10.0 x 5.0 mm`), and 2D volume unavailability (`volume_cm3 = None`).
  - Verified empty-mask caveat (`"does NOT prove absence of tumour"`).
  - Verified `assess_3d_volume` (`0.1 cm³` on `100` `1 mm³` voxels) and `compute_temporal_comparison` (`delta_pixel_area = -200`, `spatial_correspondence_known = False`).
  - Verified `/api/assessment/frames` after WebSocket frame processing.
- [x] **Phase 7 Frontend Build:** `tsc -b && vite build` exited with code `0`.

## Phase 8 Verification Results (2026-12-10)
- [x] **Clinician Review, Audit History & Registration Tests:** `backend/.venv/Scripts/pytest.exe -v` (`tests/test_phase8_review_comparison.py`):
  - Verified Accept, Edit (saving clinician-adjusted PNG mask separately while preserving original AI mask), Reject, and Audit History persistence.
  - Verified SimpleITK registration failure on missing files, `unavailable_no_3d_ultrasound_pose` for 2D iUS, and case switching in `/api/comparison/{case_id}` with `twin_3d_update_permitted = False`.
- [x] **Phase 8 Frontend Build:** `tsc -b && vite build` exited with code `0`.

## Phase 9 End-to-End Verification Results (2026-12-10)
- [x] **Full Backend Test Suite:** `backend/.venv/Scripts/pytest.exe -v` passed (**14 passed**, 0 failed in `26.91s`), including `tests/test_phase9_e2e.py::test_full_tt001_end_to_end_workflow` covering all 14 workflow steps and chronological timeline events.
- [x] **Final Frontend Production Build:** `tsc -b && vite build` verified.

## 3D Brain Twin Realism Upgrade Verification (2026-12-10)
- [x] **Multi-Layer GLB & MPR Sync Tests:** `backend/.venv/Scripts/pytest.exe -v` passed (**15 passed**, including `tests/test_brain_twin_upgrade.py::test_multilayer_brain_twin_and_mpr_sync`).
- [x] **Verified Structures:** `Brain_Parenchyma_Synthetic`, `Cerebellum_Synthetic`, `Brainstem_Synthetic`, `Ventricles_Synthetic`, `Tumour_ET_Synthetic`, `Tumour_NCR_Synthetic`, `Tumour_ED_Synthetic`, plus `optimized` and `high` GLB LODs and `axial`/`coronal`/`sagittal` MPR slices.
- [ ] **Live Browser Screenshot Capture:** Automated Chrome DevTools screenshot capture unavailable (`DevToolsActivePort` ENOENT on host Chrome).
