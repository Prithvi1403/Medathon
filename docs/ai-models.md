# TumorTwin 4D — AI Models & Registry

> **Policy:** MRI AI and Ultrasound AI are strictly separate pipelines. MRI model weights must never be reused for ultrasound inference.

## Planned Pipelines
1. **MRI Segmentation Pipeline (`mri_segmentation`)**
   - Intended Architecture: MONAI 3D U-Net / nnU-Net
   - Input Modality: 3D MRI Volumes (T1, T1c, T2, FLAIR)
   - Output: 3D tumour sub-region segmentation masks
   - Phase 1 Status: Model registry schema implemented; inference not yet active.

2. **Ultrasound Segmentation Pipeline (`ultrasound_segmentation`)**
   - Intended Architecture: PyTorch 2D U-Net
   - Input Modality: 2D Intraoperative Ultrasound frames
   - Output: Suspected tumour-region 2D masks
   - Phase 1 Status: Model registry schema implemented; inference not yet active.
