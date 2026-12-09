# TumorTwin 4D — Datasets & Provenance Manifest

> **Policy:** Never assume separate public datasets belong to the same patient. Synthetic demonstration assets are stored in `data/synthetic_demo/` and strictly separated from `data/public_datasets/`.

## 1. Synthetic Demonstration Case (`TT-001`)
- **Dataset Source:** TumorTwin 4D Synthetic Geometric Phantom (`SYNTHETIC_DEMO`)
- **Patient Identifier:** `SYNTHETIC-PT-001` (explicitly synthetic; not a real patient)
- **Licence:** Internal Research & Demonstration Prototype Asset
- **Download Status:** Generated locally on startup (`data/synthetic_demo/TT-001/`, manifest at `data/manifests/tt001_manifest.json`)
- **File Formats:**
  - Preoperative MRI Phantom: 3D NIfTI (`TT001_T1c_synthetic_demo.nii.gz`, `64 x 64 x 48`, `1.00 x 1.00 x 1.00 mm`) + matching 3D segmentation mask (`TT001_seg_synthetic_demo.nii.gz`)
  - Intraoperative Ultrasound Phantom: 3 independent 2D NIfTI frames (`128 x 128`) + matching binary masks
- **Selected Cases / Images:** 1 synthetic case (`TT-001`), 1 MRI volume + mask, 3 iUS frames + masks
- **Annotation Availability:** Synthetic geometric masks included for pipeline & correspondence validation
- **Paired vs Independent:** **Independent** (`paired_mri_us: false`; no real spatial registration)
- **Known Limitations:** Geometric phantom only; must never be presented as real clinical imaging.

## 2. Public MRI Dataset Investigated — BraTS (Brain Tumor Segmentation)
- **Dataset Source:** Sage Bionetworks Synapse (`syn51156910` for BraTS 2023) / TCIA
- **Licence:** CC-BY / BraTS Data Use Agreement (DUA) via Synapse account
- **Download Status:** Investigated; not bulk-downloaded in Phase 2 (requires Synapse authentication & DUA acceptance; huge multi-GB archive)
- **File Formats:** Compressed NIfTI (`.nii.gz`) for 4 structural modalities (`T1`, `T1ce/T1Gd`, `T2`, `T2-FLAIR`) + ground-truth masks
- **Annotation Availability:** Expert neuroradiologist labels (`0`: background, `1`: NCR/NET, `2`: ED, `4`: ET)
- **Known Limitations:** Preoperative MRI only; skull-stripped & co-registered to $1\text{ mm}^3$ template; not paired with BraTioUS patients.

## 3. Public Ultrasound Dataset Investigated — BraTioUS
- **Dataset Source:** Zenodo (Brain Tumor Intraoperative Ultrasound — 1,669 B-mode 2D images from 142 glioma patients)
- **Licence:** Creative Commons Attribution 4.0 International (**CC BY 4.0**)
- **Download Status:** Investigated; full Zenodo archive not bulk-downloaded in Phase 2
- **File Formats:** NIfTI (`.nii` / `.nii.gz`) for B-mode 2D images and expert segmentation masks, plus `.xlsx` metadata spreadsheet
- **Annotation Availability:** Expert-supervised 2D tumor segmentation masks corresponding to each ioUS image
- **Paired vs Independent:** **Independent 2D frames** per patient (not continuous 4D temporal video sequences, and not paired with BraTS patients)
- **Known Limitations:** 2D independent frames without continuous probe tracking; separate patient cohort from BraTS.
