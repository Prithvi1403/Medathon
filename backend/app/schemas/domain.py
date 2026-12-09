"""Pydantic schemas for TumorTwin 4D API."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PatientCaseCreate(BaseModel):
    case_code: str
    display_name: str
    age_years: Optional[int] = None
    sex: Optional[str] = None
    scan_date: Optional[str] = None
    clinical_summary: str = ""
    primary_region: str = "Unspecified"
    status: str = "active"
    data_source: str = "CLINICAL_UPLOAD"
    is_synthetic: bool = False


class PatientCaseOut(ORMBase):
    id: int
    case_code: str
    display_name: str
    age_years: Optional[int]
    sex: Optional[str]
    scan_date: Optional[str] = None
    clinical_summary: str
    primary_region: str
    status: str
    review_status: str = "unreviewed"
    data_source: str
    is_synthetic: bool
    created_at: datetime


class ImagingStudyOut(ORMBase):
    id: int
    case_id: int
    modality: str
    sequence_name: str
    file_path: Optional[str]
    original_file_path: Optional[str] = None
    file_format: Optional[str] = None
    processing_status: str = "ready"
    orientation: Optional[str] = None
    origin_mm: Optional[str] = None
    spatial_calibrated: bool
    voxel_spacing_mm: Optional[str]
    dimensions: Optional[str]
    data_source: str
    is_synthetic: bool
    acquired_at: datetime


class AIModelOut(ORMBase):
    id: int
    model_name: str
    model_version: str
    input_modality: str
    status: str
    training_status: str
    model_file_location: Optional[str]
    inference_mode: str
    notes: str
    updated_at: datetime


class AssessmentOut(ORMBase):
    id: int
    case_id: int
    segmentation_id: Optional[int]
    modality: str
    suspected_region_detected: Optional[bool]
    estimated_area_mm2: Optional[float]
    calibrated_dimensions_mm: Optional[str]
    volume_cm3: Optional[float]
    image_quality: str
    model_uncertainty: str
    review_status: str
    caveat_note: str
    created_at: datetime


class ClinicianReviewCreate(BaseModel):
    segmentation_id: int
    decision: str
    reviewer_name: str
    case_id: Optional[int] = None
    source_image: Optional[str] = None
    frame_id: Optional[str] = None
    model_version: Optional[str] = None
    original_ai_summary: str = ""
    clinician_edits_summary: str = ""
    edited_mask_base64: Optional[str] = None
    clinician_notes: str = ""
    spatial_mapping_approved: bool = False


class ClinicianReviewOut(ORMBase):
    id: int
    segmentation_id: int
    case_id: Optional[int] = None
    source_image: Optional[str] = None
    frame_id: Optional[str] = None
    model_version: Optional[str] = None
    decision: str
    review_status: str = "reviewed"
    reviewer_name: str
    original_ai_summary: str
    clinician_edits_summary: str = ""
    clinician_adjusted_mask_path: Optional[str] = None
    clinician_notes: str
    spatial_mapping_approved: bool
    reviewed_at: datetime


class TimelineEventOut(ORMBase):
    id: int
    case_id: int
    event_type: str
    title: str
    description: str
    actor: str
    occurred_at: datetime


class PatientCaseDetailOut(PatientCaseOut):
    studies: list[ImagingStudyOut] = []
    assessments: list[AssessmentOut] = []
    timeline_events: list[TimelineEventOut] = []

