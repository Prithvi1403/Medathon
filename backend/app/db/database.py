"""SQLAlchemy database engine and session management."""

from pathlib import Path
from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session

from app.core.config import settings


def _ensure_sqlite_dir() -> None:
    if settings.DATABASE_URL.startswith("sqlite:///"):
        db_path = settings.DATABASE_URL.replace("sqlite:///", "", 1)
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)


_ensure_sqlite_dir()

connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_schema_migrations() -> None:
    """Idempotently add Phase 8 & Preoperative Upload columns to existing SQLite tables."""
    migrations = {
        "clinician_reviews": [
            ("case_id", "INTEGER"),
            ("source_image", "VARCHAR(256)"),
            ("frame_id", "VARCHAR(128)"),
            ("model_version", "VARCHAR(64)"),
            ("review_status", "VARCHAR(32) DEFAULT 'reviewed'"),
            ("clinician_edits_summary", "TEXT DEFAULT ''"),
            ("clinician_adjusted_mask_path", "VARCHAR(512)"),
        ],
        "patient_cases": [
            ("scan_date", "VARCHAR(32)"),
            ("review_status", "VARCHAR(32) DEFAULT 'unreviewed'"),
        ],
        "imaging_studies": [
            ("original_file_path", "VARCHAR(512)"),
            ("file_format", "VARCHAR(32)"),
            ("processing_status", "VARCHAR(64) DEFAULT 'ready'"),
            ("orientation", "VARCHAR(16)"),
            ("origin_mm", "VARCHAR(64)"),
        ],
    }
    with engine.begin() as conn:
        for table, cols in migrations.items():
            existing = {
                row[1] for row in conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
            }
            for col_name, col_type in cols:
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_type}"))

