# TumorTwin 4D — System Architecture

## 1. High-Level Overview
TumorTwin 4D uses a decoupled client-server architecture designed for local workstation execution on Windows (and cross-platform compatibility):

- **Frontend (`frontend/`)**: React 18+, TypeScript, Vite, Tailwind CSS, React Router, Axios, Three.js (`@react-three/fiber`, `@react-three/drei`).
- **Backend (`backend/`)**: Python FastAPI, Pydantic v2, SQLAlchemy ORM, Uvicorn, SQLite (`data/tumortwin.db`), local filesystem storage for imaging volumes and segmentation masks.
- **Communication**: REST API (`/api/...`) over HTTP and WebSockets (`/ws/...`) for real-time ultrasound frame streaming and inference status updates in later phases.

## 2. Backend Architecture (`backend/app/`)
- `main.py`: FastAPI application factory, CORS middleware, centralized exception handlers, lifespan DB initialization, and router registration.
- `core/config.py`: Pydantic Settings for environment configuration (`DATABASE_URL`, `DATA_DIR`, `CORS_ORIGINS`, `LOG_LEVEL`).
- `core/logging.py`: Structured application logging.
- `db/database.py`: SQLAlchemy engine, session factory, and `Base` declarative class.
- `db/models.py`: ORM models (`PatientCase`, `ImagingStudy`, `AIModel`, `Segmentation`, `Assessment`, `ClinicianReview`, `TimelineEvent`).
- `schemas/`: Pydantic request/response schemas for all domain entities.
- `api/routers/`: Modular routers for `health`, `cases`, `imaging`, `mri`, `ultrasound`, `ai`, `assessment`, `review`, and `timeline`.
- `db/seed.py`: Idempotent synthetic demonstration data seeder (clearly marked as synthetic).

## 3. Frontend Architecture (`frontend/src/`)
- `styles/index.css` & `tailwind.config.js`: Dark clinical workstation theme (deep navy `#070B14`, charcoal `#0D1422`, cyan `#22D3EE` accents, clinical semantic status colors).
- `components/layout/`: `AppLayout`, `Sidebar`, `TopBar` with workstation status indicators and research-prototype disclaimer banner.
- `components/ui/`: Reusable clinical UI primitives (`Button`, `Card`, `Badge`, `Dialog`, `Table`, `StatusIndicator`, `LoadingState`, `ErrorState`).
- `services/api.ts`: Configured Axios client with error normalization and typed API helpers.
- `pages/`: Dedicated workstation views for Dashboard, Patient Cases, MRI Workspace, 3D Brain Twin, Intraoperative Workspace, AI Assessment, Comparison, Clinician Review, Surgical Timeline, and Settings.

## 4. Modular Ultrasound Input Architecture (Planned for Phase 3+)
All ultrasound sources will implement a common internal frame representation (`UltrasoundFrame`) via:
- `SimulatedInputAdapter` (Phase 1+ foundation, Phase 3+ active playback)
- `ExternalVideoInputAdapter` (future hardware frame-grabber interface)
- `DeviceSDKInputAdapter` (future OEM ultrasound SDK interface)
