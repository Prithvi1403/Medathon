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

## Phase 5 — Intraoperative Ultrasound AI
| Item | Status | Notes |
|---|---|---|
| Dedicated PyTorch 2D U-Net (`UltrasoundUNet2D`, separate from MRI) | Tested | `backend/app/ai/ultrasound/model.py` |
| Preprocessing, augmentation, mask binarization & format validation | Tested | `backend/app/ai/ultrasound/preprocessing.py` |
| Image quality & MC-Dropout uncertainty framework | Tested | `backend/app/ai/ultrasound/quality.py` |
| Patient-level split, training loop & Dice/IoU/HD95/Sensitivity/Precision tracking | Tested | `backend/app/ai/ultrasound/train.py` |
| Ultrasound frame rendering & 2D U-Net inference APIs | Tested | `GET /api/ultrasound/frames`, `POST /api/ultrasound/frames/{idx}/segment` |
| Intraoperative iUS overlay, boundary contour, opacity & toggle UI | Implemented | `frontend/src/pages/IntraoperativePage.tsx`; verified in TypeScript/Vite build |

## Phase 6 — Simulated Intraoperative Ultrasound Input
| Item | Status | Notes |
|---|---|---|
| Common `UltrasoundFrame` & `UltrasoundInputAdapter` interface | Tested | `backend/app/ultrasound_input/base.py` |
| `SimulatedInputAdapter` (ordered demo sequence, timestamps, speed, stepping) | Tested | `backend/app/ultrasound_input/simulated.py` |
| `ExternalVideoInputAdapter` & `DeviceSDKInputAdapter` future interfaces | Tested | `external_video.py`, `device_sdk.py` |
| Hardware-agnostic frame processor & SQLite assessment updates | Tested | `backend/app/ultrasound_input/processor.py` |
| WebSocket streaming endpoint (`/api/ws/ultrasound`) & Vite WS proxy | Tested | `backend/app/api/routers/ultrasound_ws.py` |
| Intraoperative WS playback, dual original/AI display & telemetry UI | Implemented | `frontend/src/pages/IntraoperativePage.tsx`; verified in TypeScript/Vite build |

## Phase 7 — Tumour Assessment Engine
| Item | Status | Notes |
|---|---|---|
| Detection status classification & clinical caveats | Tested | `backend/app/assessment_engine/engine.py` |
| 2D pixel area, calibrated physical area & dimensions | Tested | `assess_2d_mask` (never invents physical units when uncalibrated) |
| 3D volume estimation & 2D volume unavailability | Tested | `assess_3d_volume`; 2D frames explicitly report `unavailable_isolated_2d_frame` |
| Temporal comparison across ordered frames | Tested | `compute_temporal_comparison` (`spatial_correspondence_known = False`) |
| `FrameAssessment` DB persistence & `/api/assessment/frames` API | Tested | Connected to WebSocket `process_ultrasound_frame` |
| Tumour Assessment Panel & Temporal Comparison UI | Implemented | `frontend/src/pages/AssessmentPage.tsx`; verified in TypeScript/Vite build |

## Phase 8 — Clinician Review & Multimodal Comparison
| Item | Status | Notes |
|---|---|---|
| Clinician Accept / Edit / Reject / Flag & separate mask-edit storage | Tested | `backend/app/api/routers/review.py` |
| Full Audit History schema & SQLite migration | Tested | `ClinicianReview` in `models.py` + `ensure_schema_migrations()` |
| Interactive HTML5 Canvas mask editor & Audit History table | Implemented | `frontend/src/pages/ReviewPage.tsx`; verified in TypeScript/Vite build |
| SimpleITK 3D registration & 2D spatial correspondence guard | Tested | `backend/app/imaging/registration.py` |
| MRI–Ultrasound side-by-side comparison API & UI | Tested | `comparison.py` & `ComparisonPage.tsx` |
## Phase 9 — Complete Integration & Final Demonstration
| Item | Status | Notes |
|---|---|---|
| Full surgical timeline event recording & chronological navigation UI | Tested | `TimelinePage.tsx`, `brain_twin.py`, `ultrasound_ws.py`, `review.py` |
| 14-step `TT-001` end-to-end integration test (`test_phase9_e2e.py`) | Tested | All 14 pytest tests pass (`26.91s`) |
| Final `README.md`, architecture, dataset, AI & limitations docs | Implemented | Updated across `README.md` and `docs/` |
| Automated live Chrome DevTools inspection | Blocked | `DevToolsActivePort` not enabled on host Chrome |
