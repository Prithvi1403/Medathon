# TumorTwin 4D — Implementation Checklist

Status Legend: `Not started` | `In progress` | `Implemented` | `Tested` | `Blocked`

## Phase 1 — Application Foundation
| Item | Status | Notes |
|---|---|---|
| Project directory structure & documentation | Tested | `docs/`, `README.md`, `.env.example` |
| Python virtual environment & backend dependencies | Tested | `backend/.venv` on Python 3.13.7 |
| FastAPI app, config, CORS, logging, error handling | Tested | `backend/app/main.py` |
| SQLite database & SQLAlchemy models | Tested | `data/tumortwin.db` |
| Initial API routers | Tested | `health`, `cases`, `imaging`, `mri`, `ultrasound`, `ai`, `assessment`, `review`, `timeline` |
| React + TypeScript + Vite + Tailwind CSS + 10 pages | Tested | `tsc -b && vite build` passed |

## Phase 2 — Medical Imaging Data & Demonstration Cases
| Item | Status | Notes |
|---|---|---|
| BraTS & BraTioUS dataset investigation | Implemented | Documented in `docs/datasets.md` |
| Medical imaging libraries (`nibabel`, `pydicom`, `SimpleITK`, `numpy`, `opencv-python-headless`, `pillow`) | Tested | Installed in `backend/.venv` |
| MRI discovery, NIfTI loader, DICOM import & validation | Tested | `backend/app/imaging/mri_loader.py` |
| Ultrasound image/mask loader, manifest & correspondence validation | Tested | `backend/app/imaging/ultrasound_loader.py` |
| Synthetic demonstration case `TT-001` & phantom NIfTI assets | Tested | `data/synthetic_demo/TT-001/`, `data/manifests/tt001_manifest.json` |
| Case detail & MRI/iUS metadata API endpoints | Tested | `GET /api/cases/{id}`, `/api/mri/studies/{id}/metadata`, `/api/ultrasound/manifest` |
| Frontend `TT-001` Case Overview page | Implemented | `CasesPage.tsx` -> `CaseDetailPage.tsx`; verified in TypeScript/Vite build |

## Phase 3 — Interactive 3D Brain Twin
| Item | Status | Notes |
|---|---|---|
| Repeatable 3D Slicer GLB/GLTF export workflow | Implemented | Documented in `docs/slicer-workflow.md` |
| NIfTI-to-GLB surface mesh exporter (`scikit-image` + `trimesh`) | Tested | `backend/app/imaging/mesh_exporter.py` |
| 3D Brain Twin model info & binary GLB serving APIs | Tested | `GET /api/brain-twin/{case_id}` & `/model` |
| Interactive R3F 3D Brain Twin viewer (`OrbitControls`, reset camera, toggles, mesh selection) | Implemented | `frontend/src/pages/BrainTwinPage.tsx` |
| Case switching & missing model empty state | Tested | Verified via `pytest` (`TT-001` vs `TT-NO-MODEL-TEST`) & TypeScript build |

## Phase 4 — MRI AI Segmentation Pipeline
| Item | Status | Notes |
|---|---|---|
| CPU PyTorch & MONAI installation | Tested | `torch 2.15.0+cpu`, `monai 1.6.2` |
| MRI preprocessing (RAS orientation, resampling, Z-score normalization) | Tested | `backend/app/ai/mri/preprocessing.py` |
| MONAI 3D U-Net model, sliding-window inference & mask export | Tested | `backend/app/ai/mri/model.py` |
| Patient-level split, training loop & Dice/IoU/HD95/Sensitivity/Precision metrics | Tested | `backend/app/ai/mri/train.py`, `metrics.py` |
| MRI segmentation & axial slice overlay APIs | Tested | `POST /api/mri/studies/{id}/segment`, `GET /api/mri/studies/{id}/slice/{idx}` |
| MRI Workspace slice viewer & Original vs Segmented toggle | Implemented | `frontend/src/pages/MriWorkspacePage.tsx`; verified in TypeScript/Vite build |

## Future Phases
| Phase | Status | Notes |
|---|---|---|
| Phase 3: Ultrasound Input Adapters & Playback | Not started | |
| Phase 4: Dedicated MRI & Ultrasound AI Pipelines | Not started | |
| Phase 5: Tumour Assessment, Comparison & Clinician Review | Not started | |
