"""Idempotent synthetic demonstration data seeder (Phase 1 + Phase 2 TT-001)."""

from pathlib import Path
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import (
    AIModel,
    Assessment,
    ClinicianReview,
    ImagingStudy,
    PatientCase,
    Segmentation,
    TimelineEvent,
)
from app.imaging.demo_assets import ensure_tt001_demo_assets
from app.imaging.mri_loader import load_nifti_volume
from app.imaging.ultrasound_loader import load_ultrasound_image


def seed_demo_data(db: Session) -> None:
    """Populate AI model registry and TT-001 synthetic demonstration case idempotently."""
    # 1. AI Model Registry
    if db.query(AIModel).first() is None:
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

    # 2. Phase 2 Primary Demonstration Case: TT-001
    if db.query(PatientCase).filter(PatientCase.case_code == "TT-001").first() is None:
        manifest = ensure_tt001_demo_assets(Path(settings.DATA_DIR))
        mri_path = Path(manifest["mri"]["volume_path"])
        mri_meta = load_nifti_volume(mri_path)

        us_first_path = Path(manifest["ultrasound"]["frames"][0]["image_path"])
        us_meta = load_ultrasound_image(us_first_path)

        tt001 = PatientCase(
            case_code="TT-001",
            display_name="SYNTHETIC-PT-001 — TumorTwin Demonstration Case",
            age_years=52,
            sex="F",
            clinical_summary=(
                "Clearly labelled synthetic demonstration case (SYNTHETIC-PT-001). "
                "Uses synthetic geometric NIfTI phantom volumes for pipeline verification; "
                "not a real patient or real clinical scan."
            ),
            primary_region="Left Frontal Lobe (Synthetic Phantom)",
            status="ready_for_demo",
            data_source="SYNTHETIC_DEMO",
            is_synthetic=True,
        )
        db.add(tt001)
        db.flush()

        study_mri = ImagingStudy(
            case_id=tt001.id,
            modality="MRI",
            sequence_name="T1c-Synthetic-Phantom",
            file_path=str(mri_path),
            spatial_calibrated=True,
            voxel_spacing_mm=mri_meta["voxel_spacing_mm"],
            dimensions=mri_meta["dimensions"],
            data_source="SYNTHETIC_DEMO",
            is_synthetic=True,
        )
        study_us = ImagingStudy(
            case_id=tt001.id,
            modality="ULTRASOUND",
            sequence_name="iUS-2D-Synthetic-Frames (3 frames)",
            file_path=str(us_first_path),
            spatial_calibrated=False,
            voxel_spacing_mm="1.00 x 1.00 mm (phantom)",
            dimensions=us_meta["dimensions"],
            data_source="SYNTHETIC_DEMO",
            is_synthetic=True,
        )
        db.add_all([study_mri, study_us])
        db.flush()

        mri_model = db.query(AIModel).filter(AIModel.input_modality == "MRI").first()
        seg = Segmentation(
            study_id=study_mri.id,
            model_id=mri_model.id if mri_model else None,
            inference_type="demo_placeholder",
            mask_file_path=manifest["mri"]["segmentation_path"],
            suspected_region_detected=True,
            confidence_score=None,
            uncertainty_note="Synthetic phantom mask attached for Phase 2 validation; AI inference pending Phase 4.",
            review_status="pending_review",
        )
        db.add(seg)
        db.flush()

        db.add(
            Assessment(
                case_id=tt001.id,
                segmentation_id=seg.id,
                modality="MRI",
                suspected_region_detected=None,
                estimated_area_mm2=None,
                calibrated_dimensions_mm=None,
                volume_cm3=None,
                image_quality="synthetic_phantom",
                model_uncertainty="pending_phase_4",
                review_status="pending_review",
                caveat_note="TT-001 uses synthetic demonstration phantom data. Quantitative AI measurements await Phase 4.",
            )
        )

        db.add(
            ClinicianReview(
                segmentation_id=seg.id,
                decision="flag",
                reviewer_name="Demo Clinician",
                original_ai_summary="Synthetic phantom mask (Phase 2 data validation).",
                clinician_notes="TT-001 demonstration case initialized and validated.",
                spatial_mapping_approved=False,
            )
        )

        db.add_all(
            [
                TimelineEvent(
                    case_id=tt001.id,
                    event_type="case_created",
                    title="Demonstration Case TT-001 Created",
                    description="Synthetic patient identifier SYNTHETIC-PT-001 initialized.",
                    actor="system",
                ),
                TimelineEvent(
                    case_id=tt001.id,
                    event_type="mri_loaded",
                    title="Synthetic MRI Phantom NIfTI Loaded",
                    description=f"Loaded {mri_meta['file_name']} ({mri_meta['dimensions']}, {mri_meta['voxel_spacing_mm']}).",
                    actor="system",
                ),
                TimelineEvent(
                    case_id=tt001.id,
                    event_type="us_frame",
                    title="Synthetic iUS Frames Indexed (3 frames)",
                    description="3 independent synthetic 2D NIfTI frames & masks validated in tt001_manifest.json.",
                    actor="system",
                ),
            ]
        )

    db.commit()
