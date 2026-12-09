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

