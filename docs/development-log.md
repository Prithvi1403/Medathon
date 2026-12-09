# TumorTwin 4D — Development Log

## 2026-12-10 — Phase 1: Application Foundation
- **Environment Inspection:** Workspace `Catalyst` contains an existing `Medathon` git repository (`README.md`, `LICENSE`). Created TumorTwin 4D project structure (`frontend/`, `backend/`, `docs/`, `data/`) at workspace root without modifying `Medathon`.
- **Runtime Detected:** Windows, Python 3.13.7, Node v24.14.0, npm 11.9.0.
- **Decisions:**
  - Use Python 3.13.7 virtual environment (`backend/.venv`) with compatible FastAPI, SQLAlchemy 2.x, Pydantic v2, and Uvicorn versions.
  - Use SQLite (`data/tumortwin.db`) for Phase 1 persistence with synthetic demonstration records clearly flagged (`is_synthetic = True`).
  - Use React 18 + TypeScript + Vite + Tailwind CSS + React Router + Axios + Three.js (`@react-three/fiber`, `@react-three/drei`) for the clinical dark-mode workstation UI.
- **Verification:**
  - `pytest` (`test_health_and_routers`) passed.
  - `npm run build` (`tsc -b && vite build`) passed after adding `src/vite-env.d.ts`.
  - Verified live `uvicorn` + `vite` servers and `/api/*` proxy communication.
  - Note: Automated Chrome DevTools browser verification could not connect (`DevToolsActivePort` ENOENT).
