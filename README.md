# TumorTwin 4D

> **Research & Demonstration Prototype:** TumorTwin 4D is an AI-assisted intraoperative brain tumour visualization and assessment workstation prototype. It is **not** a clinically validated or FDA/CE-cleared medical device and must not be used for clinical diagnosis or surgical decision-making.

## Overview
TumorTwin 4D integrates preoperative brain MRI, MONAI 3D U-Net MRI segmentation, interactive Three.js 3D Brain Twin visualization, simulated intraoperative ultrasound (iUS) streaming over WebSockets, dedicated PyTorch 2D U-Net ultrasound segmentation with MC-Dropout uncertainty, image-based tumour measurements, SimpleITK spatial registration checks, clinician-controlled review with separate mask-edit preservation, and a chronological surgical timeline.

## Tech Stack
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, React Router, Axios, Three.js (`@react-three/fiber`, `@react-three/drei`)
- **Backend:** Python 3.13, FastAPI, Pydantic v2, Uvicorn, SQLAlchemy, SQLite (`data/tumortwin.db`), WebSockets
- **Medical Imaging & AI (CPU-supported):** PyTorch (`2.15.0+cpu`), MONAI (`1.6.2`), SimpleITK, NiBabel, pydicom, OpenCV, NumPy, scikit-image, trimesh

## Quick Start (Windows)

### Option 1: Unified Development Script
From the project root:
```powershell
.\start-dev.ps1
```

### Option 2: Manual Setup

#### Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env -ErrorAction SilentlyContinue
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

#### Frontend
```powershell
cd frontend
npm install
Copy-Item .env.example .env -ErrorAction SilentlyContinue
npm run dev
```

## Reproducible `TT-001` Demonstration Walkthrough
1. Open **Patient Cases** (`/cases`) and open **TT-001** (`SYNTHETIC-PT-001`).
2. Open **MRI Workspace** (`/mri`), inspect axial NIfTI slices, and run **Run MRI AI Segmentation** (MONAI 3D U-Net, `untrained_architecture_demo` mode).
3. Open **3D Brain Twin** (`/brain-twin`), select **TT-001**, rotate/pan/zoom/reset camera, toggle Brain/Tumour/Wireframe, and click meshes to inspect geometry.
4. Open **Intraoperative iUS** (`/intraoperative`), verify the **Simulated Input** banner & WebSocket status, and use **Start / Pause / Stop / Prev / Next** to stream `TT-001-DEMO-SEQ` through the PyTorch 2D U-Net.
5. Open **AI Assessment** (`/assessment`) to inspect pixel area, uncalibrated physical status, `unavailable_isolated_2d_frame` volume status, and temporal frame comparison.
6. Open **Clinician Review** (`/review`) to **Accept**, **Save Edit** (with Canvas brush/eraser), **Reject**, or **Flag** predictions while preserving original AI output.
7. Open **MRI–iUS Comparison** (`/comparison`) to view side-by-side MRI and iUS overlays with the SimpleITK spatial registration guard.
8. Open **Surgical Timeline** (`/timeline`) to inspect the chronological audit trail across all modules.

## Running Tests
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```
```powershell
cd frontend
npm run build
```

## Documentation
- [Product Requirements (PRD)](docs/PRD.md)
- [System Architecture](docs/architecture.md)
- [3D Slicer Workflow](docs/slicer-workflow.md)
- [Datasets & Provenance](docs/datasets.md)
- [AI Models](docs/ai-models.md)
- [Validation Log](docs/validation.md)
- [Development Log](docs/development-log.md)
- [Known Limitations](docs/known-limitations.md)
- [Implementation Checklist](docs/checklist.md)
