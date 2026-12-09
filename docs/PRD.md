# TumorTwin 4D — Product Requirements Document (PRD)

> **Status:** Research & Demonstration Prototype (Not a Clinically Validated Medical Device)

## 1. Purpose
TumorTwin 4D is an AI-assisted intraoperative brain tumour visualization and assessment workstation prototype. It integrates preoperative MRI, AI-assisted MRI tumour segmentation, interactive 3D brain visualization, simulated intraoperative ultrasound (iUS) imaging, dedicated ultrasound tumour-region segmentation, image-based measurements, spatial MRI-ultrasound comparison, clinician review with audit history, and a surgical imaging timeline.

## 2. Core Clinical & Research Principles
- **Honest Medical Software Behaviour:** Never claim autonomous surgical guidance, confirmed tumour removal, complete biological margin detection, fabricated accuracy, or real-time hardware connections when running in simulation.
- **Clear Provenance:** Explicitly distinguish real public dataset images, synthetic demonstration data, actual AI inference, demo/placeholder inference, and clinician-approved results.
- **Clinician-in-the-Loop:** Every AI-generated prediction supports Accept, Edit, Reject, and Flag for Review actions, preserving original AI output alongside clinician edits in an immutable audit log.
- **No Uncalibrated Claims:** Never calculate total 3D tumour volume from a single 2D ultrasound frame or invent physical dimensions without spatial calibration metadata.

## 3. Core Modules
1. **Dashboard** — Workstation overview, active case summary, system/model readiness, recent timeline activity.
2. **Patient Cases** — Case management, synthetic/public dataset provenance, study association.
3. **MRI Workspace** — Preoperative multi-sequence MRI viewer (slice navigation, window/level, metadata).
4. **MRI AI Segmentation** — Dedicated 3D MRI segmentation pipeline interface & overlay controls.
5. **3D Brain Twin** — Interactive Three.js / R3F 3D visualization of brain anatomy, tumour meshes, and spatial planes.
6. **Intraoperative Ultrasound Workspace** — Modular ultrasound input (`SimulatedInputAdapter` initially, with `ExternalVideoInputAdapter` and `DeviceSDKInputAdapter` interfaces) with play/pause/step and timestamps.
7. **Ultrasound AI Segmentation** — Dedicated 2D ultrasound tumour-region segmentation pipeline interface.
8. **Tumour Assessment Panel** — Suspected region status, 2D area, calibrated dimensions, 3D volume (when 3D data is available), image quality, uncertainty, and review status.
9. **MRI-Ultrasound Comparison** — Side-by-side / overlay comparison when spatial correspondence is established.
10. **Clinician Review** — Accept / Edit / Reject / Flag workflow with audit trail.
11. **Surgical Timeline** — Chronological log of imaging, AI inference, and clinician review events.
12. **Settings & Model Information** — Model registry, hardware/CPU/GPU mode, dataset manifest, and system configuration.
