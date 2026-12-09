# TumorTwin 4D — Datasets & Provenance Manifest

> **Policy:** Never assume separate public datasets belong to the same patient. Clearly distinguish synthetic demonstration data from public research datasets.

## Phase 1 Status
- **Synthetic Demonstration Cases:** Seeded in SQLite for UI/API verification (`CASE-DEMO-001`, `CASE-DEMO-002`). All patient metadata, ages, clinical notes, and placeholder study records are explicitly tagged `is_synthetic = true` and `data_source = "SYNTHETIC_DEMO"`.
- **Public Medical Imaging Datasets (Planned for Phase 2+):**
  - **BraTS** (Preoperative Brain MRI segmentation) — pending subset selection & manifest entry.
  - **BraTioUS / ReMIND** (Intraoperative Ultrasound / Multimodal surgical imaging) — pending format/license inspection & subset selection.
