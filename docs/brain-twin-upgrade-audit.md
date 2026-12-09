# TumorTwin 4D — 3D Brain Twin Upgrade Audit Report (Stage 1)

## 1. Existing 3D Rendering & Model-Loading Pipeline
- **Frontend Stack:** Three.js (`0.169.0`), `@react-three/fiber` (`8.17.10`), `@react-three/drei` (`9.114.3`), loaded via `GLTFLoader` in `frontend/src/pages/BrainTwinPage.tsx`.
- **Backend Pipeline:** `backend/app/api/routers/brain_twin.py` serves `.glb`/`.gltf` files from `data/{synthetic_demo|public_datasets}/{case_code}/models/` via `GET /api/brain-twin/{case_id}` and `/model`.
- **Mesh Generation:** `backend/app/imaging/mesh_exporter.py` uses `skimage.measure.marching_cubes` and `trimesh` to export a multi-node `.glb` from NIfTI volumes.

## 2. Current Model Provenance & Anatomical Assessment
- **Model Format:** Binary `GLB`.
- **Current Source (`TT-001`):** `TT001_brain_twin_synthetic_demo.glb` generated from `TT001_T1c_synthetic_demo.nii.gz` (`64 x 64 x 48`, `1.00 x 1.00 x 1.00 mm`) and `TT001_seg_synthetic_demo.nii.gz`.
- **Anatomical Fidelity Finding:** The current `TT-001` NIfTI phantom is a smooth mathematical ellipsoid + sphere (`demo_assets.py`), **not** a real cortical brain MRI. Consequently, the exported mesh lacks cerebral hemispheres, longitudinal fissure, gyri/sulci, cerebellum, brainstem, and ventricles.
- **Mesh Quality Finding:** Raw marching cubes without Taubin/Laplacian smoothing produces faceted/staircase normals; `trimesh` face colors are exported as cyan (`[56, 189, 248, 95]`) and bright rose (`[244, 63, 94, 235]`) rather than restrained clinical anatomical PBR materials.

## 3. Coordinate Systems, Transforms & Segmentation Mapping
- `mesh_exporter.py` centers vertices around the brain mask physical centroid (`coords * zooms`) and normalizes scale (`2.6 / max_extent`), preserving relative spatial alignment between brain and tumour masks in normalized scene units.
- However, the voxel-to-scene transform (`center_offset`, `scale_factor`, `voxel_spacing_mm`, `shape`) is not returned to the frontend, preventing synchronized 3D clipping planes / MRI slice planes (Axial, Coronal, Sagittal) and physical mm distance measurements.

## 4. Camera Controls, Materials, Lighting & UI Gaps
- **Preserved:** `OrbitControls` (rotate, zoom, pan), Reset Camera, Brain/Tumour/Wireframe/Grid toggles, Brain opacity slider, case switcher, missing-model empty state, and click-to-select mesh inspection.
- **Gaps to Upgrade:**
  - Missing anatomical camera presets (Anterior, Posterior, Left/Right Lateral, Superior, Inferior).
  - Missing three surgical view modes (Anatomical View, Tumour Inspection, Surgical Context).
  - Missing clipping planes / cross-sectional inspection, 3D point-to-point distance measurement (in calibrated mm), orientation indicator, and tumour volume readout.
  - Missing synchronized Axial / Coronal / Sagittal MRI slice views linked to 3D slice planes.
  - Missing modular anatomy layer system (supporting multi-label tumour subregions `NCR/NET`, `ED`, `ET`, plus cerebellum/brainstem/ventricles when present in segmentation, and honest "unsupported/unavailable" status when absent).
  - Missing GPU resource disposal (`geometry.dispose()`, `material.dispose()`) on model switch/unmount.

## 5. Upgrade Plan (Preserving All Existing Functionality)
1. **Stage 2–4 (Backend Geometry & Layers):** Upgrade `mesh_exporter.py` to support:
   - Real MRI-derived multi-label extraction (brain parenchyma, tumour subregions `1: NCR/NET`, `2: ED`, `4: ET`, plus optional cerebellum/brainstem/ventricles if present in multi-structure segmentation),
   - Taubin smoothing (`trimesh.smoothing.filter_taubin`) preserving volume/boundaries without staircase artifacts, plus vertex normal recomputation and mesh decimation option (`high` vs `optimized` LOD),
   - Full spatial metadata (`voxel_spacing_mm`, `dimensions`, `center_offset_mm`, `scale_factor`, per-structure `volume_cm3`, `is_synthetic`, `provenance`) returned by `GET /api/brain-twin/{case_id}`!
   - Also upgrade `TT-001`'s synthetic NIfTI phantom (`demo_assets.py`) so it has clearly-labelled **Synthetic Anatomical Phantom** proportions (left/right cerebral hemispheres separated by a longitudinal fissure, cerebellar lobes, brainstem, ventricles, and an irregular multi-subregion tumour core + edema), **explicitly tagged `is_synthetic = True` and `SYNTHETIC_DEMO`**, while keeping the pipeline 100% ready for real BraTS / 3D Slicer `.nii.gz` / `.glb` files!
2. **Stage 5–6 (Three.js PBR Materials, Camera Presets & Surgical Tools):**
   - Restrained clinical PBR materials (muted anatomical grey-ivory brain, warm coral-red tumour core, distinct clinical subregion tones, dark charcoal `#0B0F17` surgical environment, 3-point directional + hemisphere lighting + soft shadows).
   - Camera presets (Anterior, Posterior, Left/Right Lateral, Superior, Inferior, Reset), 3 View Modes (Anatomical, Tumour Inspection, Surgical Context), X/Y/Z Clipping Planes, 3D Point-to-Point Distance Measurement tool (converted to `mm` via `scale_factor`!), Isolate structure, and Anatomical Orientation Cube/Gizmo.
3. **Stage 7–8 (Linked Axial/Coronal/Sagittal MRI + Performance):**
   - Multi-planar MRI endpoint (`GET /api/mri/studies/{study_id}/mpr?plane=axial|coronal|sagittal&idx=...`) + synchronized 3D slice plane indicator in the 3D Brain Twin viewer!
   - Proper Three.js `dispose()` cleanup on unmount/case switch and LOD toggle.
