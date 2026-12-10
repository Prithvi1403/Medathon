"""FastAPI application entry point for TumorTwin 4D."""

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routers import (
    ai,
    assessment,
    brain_twin,
    cases,
    comparison,
    fluorescence,
    health,
    imaging,
    mri,
    review,
    timeline,
    ultrasound,
    ultrasound_ws,
)
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger
from app.db.database import Base, SessionLocal, engine, ensure_schema_migrations
from app.db.demo_import import import_parity_demo_bundle
from app.db.seed import seed_demo_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize SQLite tables and seed synthetic demo data on startup."""
    logger.info("Starting %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.ENVIRONMENT)
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations()
    if settings.SEED_DEMO_DATA and settings.ENVIRONMENT != "production":
        db = SessionLocal()
        try:
            seed_demo_data(db)
        finally:
            db.close()
    else:
        logger.info("Skipping synthetic demo seeding (ENVIRONMENT=%s, SEED_DEMO_DATA=%s)", settings.ENVIRONMENT, settings.SEED_DEMO_DATA)

    if settings.ENABLE_PARITY_DEMO_BUNDLE:
        db = SessionLocal()
        try:
            import_parity_demo_bundle(db)
        finally:
            db.close()
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="AI-assisted intraoperative brain tumour visualization and assessment prototype API.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    api_prefix = "/api"
    app.include_router(health.router, prefix=api_prefix)
    app.include_router(cases.router, prefix=api_prefix)
    app.include_router(brain_twin.router, prefix=api_prefix)
    app.include_router(imaging.router, prefix=api_prefix)
    app.include_router(mri.router, prefix=api_prefix)
    app.include_router(ultrasound.router, prefix=api_prefix)
    app.include_router(ai.router, prefix=api_prefix)
    app.include_router(assessment.router, prefix=api_prefix)
    app.include_router(review.router, prefix=api_prefix)
    app.include_router(timeline.router, prefix=api_prefix)
    app.include_router(ultrasound_ws.router, prefix=api_prefix)
    app.include_router(comparison.router, prefix=api_prefix)
    app.include_router(fluorescence.router, prefix=api_prefix)

    # Serve built Vite frontend in single-container production deployments (Render / Docker)
    frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    if (frontend_dist / "index.html").exists():
        assets_dir = frontend_dist / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API endpoint not found")
            candidate = (frontend_dist / full_path).resolve()
            if full_path and candidate.is_file() and frontend_dist.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(frontend_dist / "index.html")

    return app


app = create_app()
