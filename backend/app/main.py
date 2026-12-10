"""FastAPI application entry point for TumorTwin 4D."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
from app.db.seed import seed_demo_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize SQLite tables and seed synthetic demo data on startup."""
    logger.info("Starting %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.ENVIRONMENT)
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations()
    db = SessionLocal()
    try:
        seed_demo_data(db)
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

    return app


app = create_app()
