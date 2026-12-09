# TumorTwin 4D — Current 3D Brain Twin Analysis & Classification

## 1. Per-Structure Origin Classification
| Structure | Current Origin | Classification |
|---|---|---|
| `Brain_Parenchyma_Synthetic` | Generated from `TT001_anatomy_synthetic_demo.nii.gz` (`demo_assets.py`) | **Case B** (Synthetic mathematical phantom, not real patient MRI) |
| `Cerebellum_Synthetic` | Generated from `TT001_anatomy_synthetic_demo.nii.gz` | **Case B** (Synthetic mathematical phantom) |
| `Brainstem_Synthetic` | Generated from `TT001_anatomy_synthetic_demo.nii.gz` | **Case B** (Synthetic mathematical phantom) |
| `Ventricles_Synthetic` | Generated from `TT001_anatomy_synthetic_demo.nii.gz` | **Case B** (Synthetic mathematical phantom) |
| `Tumour_ET_Synthetic`, `NCR`, `ED` | Generated from `TT001_seg_synthetic_demo.nii.gz` | **Case B** (Synthetic mathematical phantom) |
| Reconstruction & Viewer Pipeline | `mesh_exporter.py` + `brain_twin.py` + `SurgicalScene.tsx` | **Production-ready NIfTI/3D-Slicer GLB Pipeline** |

## 2. Selected Conditional Strategy: **CASE B**
- **Reason:** All current `TT-001` meshes originate from a synthetic `(64, 64, 48)` mathematical NIfTI phantom, not a real de-identified human MRI scan.
- **Action Plan (Step 3):**
  1. Preserve the existing 9-phase application, React Three Fiber viewer, and NIfTI-to-GLB pipeline.
  2. Add **3D Textured Orthogonal MRI Slice Planes** (Axial, Coronal, Sagittal) directly inside the 3D scene so the 3D tumour, ventricles, and brain intersect the actual MRI slices (matching the neuronavigation workstation reference).
  3. Add a **NIfTI / 3D Slicer GLB Import** endpoint so real de-identified MRI + segmentation volumes (e.g., BraTS / 3D Slicer exports) can be loaded directly without modifying source code.
  4. Clearly label `TT-001` as synthetic and never fabricate real cortical gyri, arteries (TOF), or DWI tracts.
