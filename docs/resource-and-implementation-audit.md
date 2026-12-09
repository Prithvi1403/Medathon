# TumorTwin 4D — Resource & Implementation Audit (Phase A)

## 1. Existing Implementation Status
| Component | Status | Implementation Notes |
|---|---|---|
| Ultrasound Inference Pipeline | Implemented (CPU) | `backend/app/ai/ultrasound/model.py` (`UltrasoundUNet2D`), `inference.py` |
| Trained Ultrasound Weights | **Not Available** | `data/models/ultrasound/pytorch_2d_unet.pt` does **not** exist (`False`) |
| Trained MRI Weights | **Not Available** | `data/models/mri/monai_3d_unet.pt` does **not** exist (`False`) |
| MC Dropout Uncertainty | Implemented | 5-pass `Dropout2d` variance in `quality.py` / `inference.py`; uncalibrated without trained weights |
| Authentic Ultrasound Data | Implemented | 12 **BraTioUS** (CC BY 4.0) 2D B-mode `.nii.gz` frames + 12 expert masks (`7.36 MB` total `data/`) |
| Preoperative MRI Upload | Implemented | `upload_processor.py` supporting NIfTI, NRRD, DICOM series/ZIP, 2D previews |
| 3D Brain Twin | Implemented | `SurgicalScene.tsx` + `mesh_exporter.py` with 3D textured MRI slice planes |
| Ultrasound Playback | Implemented | `SimulatedInputAdapter` + `/api/ws/ultrasound` with timeline scrub & speed control |
| Clinician Review & Storage | Implemented | SQLite `data/tumortwin.db`, separate `clinician_edits/` PNGs, immutable audit trail |

## 2. Resource & Memory Profile
- **Host Target:** Windows laptop (~16 GB RAM, CPU-only, no NVIDIA GPU).
- **Disk Usage (`data/`):** `7.36 MB` total (12 BraTioUS frames/masks + `TT-001` synthetic phantom + SQLite DB).
- **No Unnecessary Downloads:** Full BraTioUS (228 MB), RESECT, and ReMIND archives were **not** downloaded.

## 3. Features Improved Without Training (Phases B–I)
1. **Bounded LRU Frame Cache (`MAX_CACHED_FRAMES = 16`):** Avoids repeated disk/NIfTI decoding during timeline scrubbing while bounding RAM usage.
2. **Blended Reference Annotation Mode & Untrained AI Guard:** Adds explicit `Blended` view mode and clearly disables clinical prediction claims when trained weights are absent.
3. **Baseline vs. Cavity Comparison Module:** Allows pinning a baseline frame, selecting a comparison frame, viewing expert annotations side-by-side, adding notes, and logging to the surgical timeline.
4. **OpenIGTLink Future Adapter Stub:** Extends `UltrasoundInputAdapter` with `OpenIGTLinkInputAdapter` alongside `ExternalVideoInputAdapter` and `DeviceSDKInputAdapter`.
5. **Lightweight Performance Benchmark:** Measures actual frame load, preprocessing, cache hit/miss latency, and process RSS memory (`MB`).
