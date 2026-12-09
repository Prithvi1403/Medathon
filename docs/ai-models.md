# TumorTwin 4D — AI Models & Registry

> **Policy:** MRI AI and Ultrasound AI are strictly separate pipelines. MRI model weights must never be reused for ultrasound inference.

## 1. MRI Segmentation Pipeline (`MONAI-3D-UNet-BraTS`)
- **Architecture:** MONAI 3D U-Net (`spatial_dims=3`, channels `(16, 32, 64, 128)`, strides `(2, 2, 2)`, `num_res_units=2`)
- **Version:** `0.2.0-monai-3dunet`
- **Input Modality:** 3D MRI NIfTI volumes (canonical RAS reorientation, `1.0 mm³` resampling, foreground Z-score normalization)
- **Output Labels:** `0` (Background), `1` (NCR/NET), `2` (ED), `4` (ET)
- **Execution Mode:** CPU (`torch 2.15.0+cpu`, `monai 1.6.2`, sliding-window inference)
- **Training & Evaluation:** Reproducible patient-level split (`split_patients`), `DiceCELoss` + `AdamW` training loop (`train.py`), and `Dice`, `IoU`, `HD95`, `Sensitivity`, `Precision` evaluation (`metrics.py`).
- **Known Limitation:** No trained BraTS checkpoint is bundled; without a checkpoint at `data/models/mri/monai_3d_unet.pt`, inference runs in clearly labelled `untrained_architecture_demo` mode.

## 2. Ultrasound Segmentation Pipeline (`PyTorch-2D-UNet-iUS`)
- **Architecture:** Dedicated PyTorch 2D U-Net (`UltrasoundUNet2D` with `Dropout2d` layers for Monte Carlo uncertainty estimation; strictly separate from MRI weights)
- **Version:** `0.2.0-pytorch-2dunet`
- **Input Modality:** 2D Intraoperative Ultrasound frames (`.nii`/`.nii.gz`, `.png`, `.jpg`, `.bmp`)
- **Preprocessing & Augmentation:** Resizing (`128x128`), per-frame Z-score normalization, horizontal flip & intensity jitter for training, format & finite-value validation
- **Training & Metrics:** Patient-level split (`split_us_patients`), hybrid BCE + Soft Dice loss, tracking train/val loss, Dice, IoU, Sensitivity, Precision, and HD95
- **Quality & Uncertainty:** Contrast/dynamic-range/Laplacian sharpness quality flags + 5-pass MC-Dropout predictive std (explicitly labelled as uncalibrated relative stability indicator)
- **Known Limitation:** No trained BraTioUS checkpoint is bundled; without a checkpoint at `data/models/ultrasound/pytorch_2d_unet.pt`, inference runs in `untrained_architecture_demo` mode.
