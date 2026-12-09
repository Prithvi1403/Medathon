# TumorTwin 4D — Resource-Efficient Advanced Surgical Imaging Upgrade

## 1. Upgrade Summary
This upgrade enhances TumorTwin 4D into a realistic, resource-efficient intraoperative brain tumour imaging and assessment prototype without training new AI models or downloading full multi-GB datasets.

## 2. Real vs. Simulated vs. Unavailable vs. Experimental
| Capability | Classification | Details |
|---|---|---|
| **BraTioUS 2D iUS Images & Expert Masks** | **Real** | 12 authentic 2D B-mode NIfTI frames + 12 expert tumor masks (`BraTioUS-001`, `BraTioUS-002`, CC BY 4.0) |
| **Preoperative MRI Upload (NIfTI/NRRD/DICOM)** | **Real** | Validated local processing preserving voxel spacing, orientation & origin |
| **Clinician Annotation, Review & Timeline** | **Real** | Brush/eraser with Undo/Redo, separate mask-edit storage, SQLite audit log |
| **Baseline vs. Cavity Comparison** | **Real Workflow / Demo Pairs** | Pins any frame as baseline and compares side-by-side with another frame; saves to timeline |
| **Ultrasound Probe Input** | **Simulated** | `SimulatedInputAdapter` over WebSockets; no physical probe connected |
| **OpenIGTLink / Frame Grabber / OEM SDK** | **Unavailable (Interface Stubs)** | `OpenIGTLinkInputAdapter`, `ExternalVideoInputAdapter`, `DeviceSDKInputAdapter` |
| **2D iUS & 3D MRI AI Inference** | **Experimental / Untrained** | `PyTorch-2D-UNet-iUS` & `MONAI-3D-UNet-BraTS` have no trained checkpoints; disabled/demo-only |
