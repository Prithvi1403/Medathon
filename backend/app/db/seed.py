"""Idempotent synthetic demonstration data seeder for Phase 1."""

from sqlalchemy.orm import Session
from app.db.models import (
    AIModel,
    Assessment,
    ClinicianReview,
    ImagingStudy,
    PatientCase,
    Segmentation,
    TimelineEvent,
)


def seed_demo_data(db: Session) -> None:
    """Populate initial synthetic demonstration cases and model registry if empty."""
    if db.query(PatientCase).first() is not None:
        return

    # 1. AI Model Registry (separate MRI and Ultrasound pipelines)
    mri_model = AIModel(
        model_name="MONAI-3D-UNet-BraTS",
        model_version="0.1.0-stub",
        input_modality="MRI",
        status="registered_not_loaded",
        training_status="pending_phase_4",
        model_file_location="models/mri/monai_3d_unet_placeholder",
        inference_mode="demo_placeholder",
        notes="Dedicated 3D MRI segmentation pipeline. Never reused for ultrasound.",
    )
    us_model = AIModel(
        model_name="PyTorch-2D-UNet-iUS",
        model_version="0.1.0-stub",
        input_modality="ULTRASOUND",
        status="registered_not_loaded",
        training_status="pending_phase_4",
        model_file_location="models/ultrasound/pytorch_2d_unet_placeholder",
        inference_mode="demo_placeholder",
        notes="Dedicated 2D intraoperative ultrasound segmentation pipeline.",
    )
    db.add_all([mri_model, us_model])
    db.flush()

    # 2. Synthetic Patient Cases
    case1 = PatientCase(
        case_code="CASE-DEMO-001",
        display_name="Synthetic Demo Case 01 (Glioma Workflow)",
        age_years=54,
        sex="F",
        clinical_summary="Synthetic demonstration case for preoperative MRI and simulated iUS workflow verification.",
        primary_region="Left Frontal Lobe",
        status="active",
        data_source="SYNTHETIC_DEMO",
        is_synthetic=True,
    )
    case2 = PatientCase(
        case_code="CASE-DEMO-002",
        display_name="Synthetic Demo Case 02 (Temporal Lesion)",
        age_years=61,
        sex="M",
        clinical_summary="Secondary synthetic demonstration case for multi-case navigation and timeline testing.",
        primary_region="Right Temporal Lobe",
        status="review_pending",
        data_source="SYNTHETIC_DEMO",
        is_synthetic=True,
    )
    db.add_all([case1, case2])
    db.flush()

    # 3. Synthetic Imaging Studies
    study_mri = ImagingStudy(
        case_id=case1.id,
        modality="MRI",
        sequence_name="T1c-Preop (Synthetic Placeholder)",
        file_path=None,
        spatial_calibrated=False,
        voxel_spacing_mm=None,
        dimensions=None,
        data_source="SYNTHETIC_DEMO",
        is_synthetic=True,
    )
    study_us = ImagingStudy(
        case_id=case1.id,
        modality="ULTRASOUND",
        sequence_name="iUS-2D-Sweep (Simulated Adapter Pending)",
        file_path=None,
        spatial_calibrated=False,
        voxel_spacing_mm=None,
        dimensions=None,
        data_source="SYNTHETIC_DEMO",
        is_synthetic=True,
    )
    db.add_all([study_mri, study_us])
    db.flush()

    # 4. Placeholder Segmentation & Assessment (no fabricated measurements)
    seg = Segmentation(
        study_id=study_mri.id,
        model_id=mri_model.id,
        inference_type="demo_placeholder",
        suspected_region_detected=False,
        confidence_score=None,
        uncertainty_note="Phase 1 foundation: AI inference not yet executed.",
        review_status="pending_review",
    )
    db.add(seg)
    db.flush()

    assessment = Assessment(
        case_id=case1.id,
        segmentation_id=seg.id,
        modality="MRI",
        suspected_region_detected=None,
        estimated_area_mm2=None,
        calibrated_dimensions_mm=None,
        volume_cm3=None,
        image_quality="unassessed",
        model_uncertainty="unassessed",
        review_status="pending_review",
        caveat_note="No physical measurements computed in Phase 1 foundation. Awaiting calibrated dataset & AI pipeline.",
    )
    db.add(assessment)

    review = ClinicianReview(
        segmentation_id=seg.id,
        decision="flag",
        reviewer_name="Demo Clinician",
        original_ai_summary="Phase 1 placeholder segmentation record (no AI output yet).",
        clinician_notes="Awaiting Phase 2 dataset loading and Phase 4 AI inference.",
        spatial_mapping_approved=False,
    )
    db.add(review)

    # 5. Timeline Events
    events = [
        TimelineEvent(
            case_id=case1.id,
            event_type="case_created",
            title="Synthetic Demonstration Case Initialized",
            description="CASE-DEMO-001 created for TumorTwin 4D Phase 1 workstation verification.",
            actor="system",
        ),
        TimelineEvent(
            case_id=case1.id,
            event_type="mri_loaded",
            title="Preoperative MRI Study Registered (Placeholder)",
            description="T1c-Preop study metadata registered. Volume loading scheduled for Phase 2.",
            actor="system",
        ),
        TimelineEvent(
            case_id=case1.id,
            event_type="review",
            title="Flagged for Phase 2/4 Pipeline",
            description="Placeholder record flagged by Demo Clinician pending real dataset & AI integration.",
            actor="Demo Clinician",
        ),
    ]
    db.add_all(events)
    db.commit()
