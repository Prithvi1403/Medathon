# TumorTwin 4D

> **Research & Demonstration Prototype:** TumorTwin 4D is an AI-assisted intraoperative brain tumour visualization and assessment workstation prototype. It is **not** a clinically validated medical device and must not be used for clinical diagnosis or surgical decision-making.

## Overview
TumorTwin 4D integrates preoperative brain MRI, AI-assisted segmentation interfaces, interactive 3D brain visualization, simulated intraoperative ultrasound imaging, tumour assessment metrics, MRI-ultrasound comparison, clinician-controlled review, and a surgical imaging timeline.

## Tech Stack
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, React Router, Axios, Three.js (`@react-three/fiber`, `@react-three/drei`)
- **Backend:** Python 3.13, FastAPI, Pydantic, Uvicorn, SQLAlchemy, SQLite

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
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

#### Frontend
```powershell
cd frontend
npm install
Copy-Item .env.example .env -ErrorAction SilentlyContinue
npm run dev
```

## Endpoints & URLs
- **Frontend Workstation:** `http://localhost:5173`
- **Backend API:** `http://127.0.0.1:8000`
- **Health Check:** `http://127.0.0.1:8000/api/health`
- **OpenAPI Docs:** `http://127.0.0.1:8000/docs`

## Documentation
- [Product Requirements (PRD)](docs/PRD.md)
- [System Architecture](docs/architecture.md)
- [Datasets & Provenance](docs/datasets.md)
- [AI Models](docs/ai-models.md)
- [Validation Log](docs/validation.md)
- [Development Log](docs/development-log.md)
- [Known Limitations](docs/known-limitations.md)
- [Implementation Checklist](docs/checklist.md)
