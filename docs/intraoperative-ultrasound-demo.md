# TumorTwin 4D — Realistic Intraoperative Ultrasound Demonstration

## 1. Dataset Sources, Licences & Provenance
| Sequence ID | Dataset Source | Licence | Provenance & Ordering |
|---|---|---|---|
| `BRATIOUS-001` (6 frames) | **BraTioUS** (Zenodo Record `16887363`, Patient `BraTioUS-001`) | **CC BY 4.0** | Authentic 2D B-mode intraoperative ultrasound (`Esaote`, linear probe, `3–11 MHz`, Grade 4 glioma). Ordered demonstration sequence of independent frames. |
| `BRATIOUS-002` (6 frames) | **BraTioUS** (Zenodo Record `16887363`, Patient `BraTioUS-002`) | **CC BY 4.0** | Authentic 2D B-mode intraoperative ultrasound (`Esaote`, linear probe, `3–11 MHz`, Grade 4 glioma). Ordered demonstration sequence of independent frames. |
| `TT-001-DEMO-SEQ` (3 frames) | TumorTwin 4D Synthetic Phantom | Internal Prototype | Explicitly labelled `SYNTHETIC_DEMO` geometric phantom for software testing only. |

- **Other Investigated Datasets:**
  - **RESECT** (NIRD `10.11582/2017.00004`, CC BY 4.0; RESECT-SEG on OSF, CC BY-NC-SA 4.0): 3D iUS + MRI low-grade glioma dataset. Documented for future 3D iUS expansion; not bulk-downloaded.
  - **ReMIND** (TCIA): Multimodal surgical imaging research dataset; documented in `docs/datasets.md`.

## 2. Available Annotations
- Each of the 12 downloaded BraTioUS images includes its corresponding **EXPERT REFERENCE ANNOTATION** mask from `tumor-segmentation-BraTioUS-dataset.zip`, aligned pixel-for-pixel (`arr.T`) with the source B-mode image (`~2015 x 1398 px`).
- Expert reference annotations are always labelled **EXPERT REFERENCE ANNOTATION** and are never presented as AI predictions.

## 3. Recorded vs. Simulated Functionality
- **Authentic Images:** The 12 BraTioUS NIfTI frames and 12 expert masks are authentic clinical research images.
- **Simulated Input Playback:** Playback, timeline scrubbing, and WebSocket streaming are driven by `SimulatedInputAdapter` (`SIMULATED INPUT`). No physical ultrasound probe or OEM SDK is connected.
- **Independent Frames vs. Video:** BraTioUS frames are independent 2D captures per patient; sequences are explicitly labelled **Ordered Demonstration Sequence** rather than continuous surgical video.

## 4. Optional AI Model Status
- **Investigation Result:** BraTioUS benchmarks use nnU-Net v2, but no official standalone pretrained BraTioUS PyTorch checkpoint is distributed as a drop-in model artifact.
- **Current Behaviour:** By default, AI inference is disabled (`ai_unavailable_no_trained_weights`). An optional toggle allows testing the untrained `PyTorch-2D-UNet-iUS` architecture in clearly labelled demo mode without fabricating clinical accuracy.

## 5. Known Limitations
- **Uncalibrated 2D Frames:** BraTioUS NIfTI headers use `(1.0, 1.0)` nominal spacing; physical area (`mm²`), depth, and 3D tumour volume are intentionally withheld (`Uncalibrated`).
- **No 3D Probe Pose:** 2D BraTioUS frames cannot be spatially registered to 3D MRI or projected onto the 3D Brain Twin (`Registration: Unavailable`).
