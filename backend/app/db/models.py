"""SQLAlchemy ORM models for TumorTwin 4D."""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PatientCase(Base):
    """Represents a surgical or demonstration patient case."""

    __tablename__ = "patient_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(128))
    age_years: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sex: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    clinical_summary: Mapped[str] = mapped_column(Text, default="")
    primary_region: Mapped[str] = mapped_column(String(128), default="Unspecified")
    scan_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active")
    review_status: Mapped[str] = mapped_column(String(32), default="unreviewed")
    data_source: Mapped[str] = mapped_column(String(64), default="SYNTHETIC_DEMO")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    studies: Mapped[list["ImagingStudy"]] = relationship(back_populates="case", cascade="all, delete-orphan")
    assessments: Mapped[list["Assessment"]] = relationship(back_populates="case", cascade="all, delete-orphan")
    timeline_events: Mapped[list["TimelineEvent"]] = relationship(back_populates="case", cascade="all, delete-orphan")


class ImagingStudy(Base):
    """Represents a preoperative MRI or intraoperative ultrasound study/sequence."""

    __tablename__ = "imaging_studies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("patient_cases.id"), index=True)
    modality: Mapped[str] = mapped_column(String(32), index=True)  # MRI | ULTRASOUND
    sequence_name: Mapped[str] = mapped_column(String(64))  # e.g., T1c, FLAIR, iUS-2D
    file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    original_file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    file_format: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    processing_status: Mapped[str] = mapped_column(String(64), default="ready")
    orientation: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    origin_mm: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    spatial_calibrated: Mapped[bool] = mapped_column(Boolean, default=False)
    voxel_spacing_mm: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    dimensions: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    data_source: Mapped[str] = mapped_column(String(64), default="SYNTHETIC_DEMO")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    acquired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped["PatientCase"] = relationship(back_populates="studies")
    segmentations: Mapped[list["Segmentation"]] = relationship(back_populates="study", cascade="all, delete-orphan")


class AIModel(Base):
    """Model registry entry for separate MRI and Ultrasound AI pipelines."""

    __tablename__ = "ai_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    model_name: Mapped[str] = mapped_column(String(128), unique=True)
    model_version: Mapped[str] = mapped_column(String(32))
    input_modality: Mapped[str] = mapped_column(String(32))  # MRI | ULTRASOUND
    status: Mapped[str] = mapped_column(String(32), default="registered_not_loaded")
    training_status: Mapped[str] = mapped_column(String(64), default="not_trained")
    model_file_location: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    inference_mode: Mapped[str] = mapped_column(String(32), default="demo_placeholder")
    notes: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Segmentation(Base):
    """Stores AI-generated or clinician-edited segmentation metadata."""

    __tablename__ = "segmentations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    study_id: Mapped[int] = mapped_column(ForeignKey("imaging_studies.id"), index=True)
    model_id: Mapped[Optional[int]] = mapped_column(ForeignKey("ai_models.id"), nullable=True)
    inference_type: Mapped[str] = mapped_column(String(32), default="demo_placeholder")
    mask_file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    suspected_region_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    uncertainty_note: Mapped[str] = mapped_column(String(256), default="Pending Phase 4 AI pipeline")
    review_status: Mapped[str] = mapped_column(String(32), default="pending_review")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    study: Mapped["ImagingStudy"] = relationship(back_populates="segmentations")
    reviews: Mapped[list["ClinicianReview"]] = relationship(back_populates="segmentation", cascade="all, delete-orphan")


class Assessment(Base):
    """Image-based tumour assessment measurements (never fabricated)."""

    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("patient_cases.id"), index=True)
    segmentation_id: Mapped[Optional[int]] = mapped_column(ForeignKey("segmentations.id"), nullable=True)
    modality: Mapped[str] = mapped_column(String(32))
    suspected_region_detected: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    estimated_area_mm2: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    calibrated_dimensions_mm: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    volume_cm3: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    image_quality: Mapped[str] = mapped_column(String(32), default="unassessed")
    model_uncertainty: Mapped[str] = mapped_column(String(64), default="unassessed")
    review_status: Mapped[str] = mapped_column(String(32), default="pending_review")
    caveat_note: Mapped[str] = mapped_column(
        Text,
        default="Research prototype only. Measurements require calibrated imaging and clinician review.",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped["PatientCase"] = relationship(back_populates="assessments")


class ClinicianReview(Base):
    """Clinician review actions preserving original AI output vs clinician edits."""

    __tablename__ = "clinician_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    segmentation_id: Mapped[int] = mapped_column(ForeignKey("segmentations.id"), index=True)
    case_id: Mapped[Optional[int]] = mapped_column(ForeignKey("patient_cases.id"), nullable=True, index=True)
    source_image: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    frame_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    model_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    decision: Mapped[str] = mapped_column(String(32))  # accept | edit | reject | flag
    review_status: Mapped[str] = mapped_column(String(32), default="reviewed")
    reviewer_name: Mapped[str] = mapped_column(String(128))
    original_ai_summary: Mapped[str] = mapped_column(Text, default="")
    clinician_edits_summary: Mapped[str] = mapped_column(Text, default="")
    clinician_adjusted_mask_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    clinician_notes: Mapped[str] = mapped_column(Text, default="")
    spatial_mapping_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    segmentation: Mapped["Segmentation"] = relationship(back_populates="reviews")


class TimelineEvent(Base):
    """Chronological surgical imaging and review audit event."""

    __tablename__ = "timeline_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("patient_cases.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(64))  # case_created | mri_loaded | us_frame | ai_run | review
    title: Mapped[str] = mapped_column(String(256))
    description: Mapped[str] = mapped_column(Text, default="")
    actor: Mapped[str] = mapped_column(String(128), default="system")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    case: Mapped["PatientCase"] = relationship(back_populates="timeline_events")


class FrameAssessment(Base):
    """Per-frame intraoperative ultrasound assessment record."""

    __tablename__ = "frame_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[Optional[int]] = mapped_column(ForeignKey("patient_cases.id"), nullable=True, index=True)
    source_frame: Mapped[str] = mapped_column(String(128), index=True)
    timestamp_iso: Mapped[str] = mapped_column(String(64))
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    detection_status: Mapped[str] = mapped_column(String(64))
    detection_label: Mapped[str] = mapped_column(String(128))
    review_status: Mapped[str] = mapped_column(String(64), default="awaiting_clinician_review")
    pixel_area: Mapped[int] = mapped_column(Integer, default=0)
    pixel_dimensions: Mapped[str] = mapped_column(String(64), default="0 x 0 px")
    physical_area_mm2: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    physical_dimensions_mm: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    measurement_availability: Mapped[str] = mapped_column(String(64), default="pixels_only_uncalibrated")
    volume_cm3: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    volume_availability: Mapped[str] = mapped_column(String(64), default="unavailable_isolated_2d_frame")
    image_quality: Mapped[str] = mapped_column(String(32), default="unassessed")
    uncertainty: Mapped[str] = mapped_column(String(128), default="unassessed")
    model_version: Mapped[str] = mapped_column(String(64), default="unknown")
    caveat: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

