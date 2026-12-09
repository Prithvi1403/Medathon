# TumorTwin 4D — Development Log

## 2026-12-10 — Phase 1: Application Foundation
- **Environment Inspection:** Workspace `Catalyst` contains an existing `Medathon` git repository (`README.md`, `LICENSE`). Created TumorTwin 4D project structure (`frontend/`, `backend/`, `docs/`, `data/`) at workspace root without modifying `Medathon`.
- **Runtime Detected:** Windows, Python 3.13.7, Node v24.14.0, npm 11.9.0.
- **Decisions:**
  - Use Python 3.13.7 virtual environment (`backend/.venv`) with compatible FastAPI, SQLAlchemy 2.x, Pydantic v2, and Uvicorn versions.
  - Use SQLite (`data/tumortwin.db`) for Phase 1 persistence with synthetic demonstration records clearly flagged (`is_synthetic = True`).
  - Use React 18 + TypeScript + Vite + Tailwind CSS + React Router + Axios + Three.js (`@react-three/fiber`, `@react-three/drei`) for the clinical dark-mode workstation UI.
- **Verification:**
  - `pytest` (`test_health_and_routers`) passed.
  - `npm run build` (`tsc -b && vite build`) passed after adding `src/vite-env.d.ts`.
  - Verified live `uvicorn` + `vite` servers and `/api/*` proxy communication.
  - Note: Automated Chrome DevTools browser verification could not connect (`DevToolsActivePort` ENOENT).

## 2026-12-10 — Phase 2: Medical Imaging Data & Demonstration Cases
- **Dataset Investigation:**
  - Investigated **BraTS** (`.nii.gz` T1/T1ce/T2/FLAIR, labels 0/1/2/4, Synapse `syn51156910` requiring Synapse account + DUA).
  - Investigated **BraTioUS** (1,669 2D B-mode `.nii`/`.nii.gz` ioUS frames + masks + `.xlsx` metadata across 142 glioma patients, CC BY 4.0 on Zenodo; independent frames, not paired with BraTS).
- **Medical Imaging Infrastructure:**
  - Installed `nibabel`, `pydicom`, `SimpleITK`, `numpy`, `pillow`, and `opencv-python-headless` in `backend/.venv`.
  - Implemented `backend/app/imaging/mri_loader.py`, `ultrasound_loader.py`, and `demo_assets.py`.
  - Created synthetic demonstration case `TT-001` (`SYNTHETIC-PT-001`) with valid NIfTI phantom assets stored in `data/synthetic_demo/TT-001/` (separate from `data/public_datasets/`) and indexed in `data/manifests/tt001_manifest.json`.
- **Frontend & API:**
  - Added `/api/cases/{case_id}` detail endpoint, `/api/mri/studies/{id}/metadata`, `/api/mri/discover`, `/api/ultrasound/studies/{id}/metadata`, and `/api/ultrasound/manifest`.
  - Added `CaseDetailPage.tsx` and linked `Open Case` from `CasesPage.tsx`.

## 2026-12-10 — Phase 3: Interactive 3D Brain Twin
- **3D Preparation & Export:**
  - Documented repeatable 3D Slicer surface preparation and GLB/GLTF export workflow in `docs/slicer-workflow.md`.
  - Installed `scikit-image` and `trimesh` in `backend/.venv` and built `backend/app/imaging/mesh_exporter.py` to export `TT001_brain_twin_synthetic_demo.glb` (`Brain_Shell_Synthetic` + `Tumour_Phantom_Synthetic`) from `TT-001` NIfTI volumes.
- **Backend & Frontend Integration:**
  - Added `backend/app/api/routers/brain_twin.py` (`GET /api/brain-twin/{case_id}` and `/model`).
  - Upgraded `frontend/src/pages/BrainTwinPage.tsx` with `GLTFLoader` scene rendering, `OrbitControls` (rotate/pan/zoom/reset camera), Brain/Tumour/Wireframe/Grid toggles, opacity slider, click-to-inspect mesh selection, case switcher, and missing-model empty state.

## 2026-12-10 — Phase 4: MRI AI Segmentation Pipeline
- **Environment:** Detected no NVIDIA GPU (`nvidia-smi` absent); installed `torch 2.15.0+cpu` and `monai 1.6.2` in `backend/.venv`.
- **MRI AI Module (`backend/app/ai/mri/`):**
  - Implemented `config.py`, `preprocessing.py` (RAS orientation, resampling, foreground Z-score normalization), `model.py` (MONAI 3D U-Net + sliding window inference + NIfTI mask export), `metrics.py` (Dice, IoU, HD95, Sensitivity, Precision), and `train.py` (patient-level split + DiceCELoss training).
- **API & UI:**
  - Added `POST /api/mri/studies/{id}/segment` and `GET /api/mri/studies/{id}/slice/{idx}` in `mri.py`.
  - Upgraded `MriWorkspacePage.tsx` with axial slice viewer, Original vs Segmented overlay toggle, and model metadata/status display.

## 2026-12-10 — Phase 5: Intraoperative Ultrasound AI
- **Ultrasound AI Module (`backend/app/ai/ultrasound/`):**
  - Implemented `config.py`, `model.py` (`UltrasoundUNet2D` with `Dropout2d`), `preprocessing.py`, `quality.py` (contrast/sharpness flags + MC-Dropout uncertainty summary), `train.py` (patient-level split + BCE/Dice training), and `inference.py` (mask + `cv2.findContours` boundary overlay).
- **API & UI:**
  - Added `/api/ultrasound/frames`, `/frames/{idx}/render`, and `/frames/{idx}/segment` in `ultrasound.py`.
  - Upgraded `IntraoperativePage.tsx` with frame stepping, Play/Pause sequence playback, Original vs Overlay toggle, Boundary Contour toggle, Overlay Opacity slider, `Unreviewed Prediction` badge, and Image Quality / MC-Dropout Uncertainty panel.

## 2026-12-10 — Phase 6: Simulated Intraoperative Ultrasound Input
- **Modular Input Architecture (`backend/app/ultrasound_input/`):**
  - Created `UltrasoundFrame` & `UltrasoundInputAdapter` (`base.py`), `SimulatedInputAdapter` (`simulated.py`), `ExternalVideoInputAdapter` (`external_video.py`), `DeviceSDKInputAdapter` (`device_sdk.py`), and `process_ultrasound_frame` (`processor.py`).
- **WebSocket & Frontend:**
  - Added `/api/ws/ultrasound` in `ultrasound_ws.py` with playback loop, `start`/`pause`/`resume`/`stop`/`step`/`set_speed`, and original-frame deduplication.
  - Enabled `ws: true` on `/api` proxy in `frontend/vite.config.ts`.
  - Upgraded `IntraoperativePage.tsx` with dual Original + AI Overlay view, WebSocket connection status/reconnect, playback controls, progress bar, and live telemetry.

## 2026-12-10 — Phase 7: Tumour Assessment Engine
- **Assessment Engine (`backend/app/assessment_engine/engine.py`):**
  - Implemented `determine_detection_status`, `assess_2d_mask`, `assess_3d_volume`, and `compute_temporal_comparison`.
  - Enforced strict calibration rules: uncalibrated 2D frames report pixel area/dimensions only (`physical_area_mm2 = None`), and isolated 2D frames report `volume_cm3 = None` (`unavailable_isolated_2d_frame`).
- **Database, API & UI:**
  - Added `FrameAssessment` ORM model (`models.py`), integrated with `process_ultrasound_frame` (`processor.py`), and added `GET /api/assessment/frames` (`assessment.py`).
  - Upgraded `AssessmentPage.tsx` with the Latest Frame Assessment Panel, Temporal Comparison table, and clinical caveats.

## 2026-12-10 — Phase 8: Clinician Review & Multimodal Comparison
- **Clinician Review & Audit (`review.py`, `models.py`, `database.py`):**
  - Added audit columns (`case_id`, `source_image`, `frame_id`, `model_version`, `review_status`, `clinician_edits_summary`, `clinician_adjusted_mask_path`) with idempotent SQLite migration.
  - Preserved original AI masks untouched; saved clinician brush/eraser mask adjustments separately under `data/segmentations/clinician_edits/`.
- **Spatial Registration & Comparison (`registration.py`, `comparison.py`, `ComparisonPage.tsx`):**
  - Implemented SimpleITK 3D rigid mutual-information registration (`register_3d_volumes_sitk`) and explicit 2D iUS pose guard (`assess_mri_us_spatial_correspondence`).
  - Built side-by-side MRI–Ultrasound Comparison workspace with case switching and 3D Brain Twin update guard.

## 2026-12-10 — Phase 9: Complete Integration & Final Demonstration
- **Timeline & Navigation:** Wired `3d_model_loaded`, `ultrasound_input_started`, `prediction_reviewed`, `segmentation_edited`, and `assessment_approved` events into SQLite; upgraded `TimelinePage.tsx` with case filtering, chronological ordering, and module links.
- **Verification:** `pytest` passed 14/14 tests (`26.91s`) including `test_phase9_e2e.py`; `tsc -b && vite build` passed.

## 2026-12-10 — Advanced Surgical 3D Brain Twin Realism Upgrade
- **Stage 1 Audit:** Created `docs/brain-twin-upgrade-audit.md` documenting existing GLB pipeline, coordinate normalization, and anatomical/UI gaps.
- **Stage 2–4 (Geometry & Layers):** Upgraded `mesh_exporter.py` with Taubin smoothing, normal fixing, multi-layer extraction (Cerebral Hemispheres, Cerebellum, Brainstem, Ventricles, Tumour `ET`/`NCR`/`ED`), calibrated `volume_cm3`, and `.meta.json` spatial transforms. Upgraded `TT-001` synthetic phantom in `demo_assets.py` while keeping `(64, 64, 48)` compatibility.
- **Stage 5–8 (PBR Viewer, Surgical Tools & MPR Sync):** Added `SurgicalScene.tsx` (`MeshPhysicalMaterial`, hemisphere + directional lighting, 6 anatomical camera presets, 3 view modes, clipping planes synced to Axial/Coronal/Sagittal MRI via `/api/mri/studies/{id}/mpr`, 3D point-to-point distance measurement in mm, orientation gizmo, and GPU resource disposal).
- **Verification:** `pytest` passed 15/15 tests (`46.22s`).

## 2026-12-10 — Resource-Efficient Advanced Surgical Imaging Upgrade
- **Phase A Audit:** Created `docs/resource-and-implementation-audit.md` (`7.36 MB` `data/`, no trained checkpoints, 12 authentic BraTioUS frames).
- **Phase B–I Implementation:**
  - Added bounded LRU frame cache (`MAX_CACHED_FRAMES = 16`) in `processor.py`.
  - Added `Blended` reference annotation mode and explicit untrained-AI guard in `IntraoperativePage.tsx`.
  - Added Baseline vs. Cavity Comparison (`Pin Baseline`, side-by-side view, `POST /api/ultrasound/baseline-comparison`, timeline event).
  - Added `OpenIGTLinkInputAdapter` interface stub (`openigtl.py`).
  - Benchmarked latency (`364.68 ms` cold mean, `121.56 ms` warm cache-hit mean) and documented in `docs/resource-usage.md`, `docs/advanced-imaging-upgrade.md`, and `docs/dataset-provenance.md`.

