"""Idempotent parity demonstration importer for curated BraTioUS assets.

Runs when ENABLE_PARITY_DEMO_BUNDLE=true (even with SEED_DEMO_DATA=false).
Never overwrites existing user-uploaded data or clinician-created reviews,
never uses Windows-specific paths, and never fabricates AI predictions or
clinician approvals.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import nibabel as nib
import numpy as np
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT, settings
from app.db.models import (
    AIModel,
    Assessment,
    FrameAssessment,
    ImagingStudy,
    PatientCase,
    Segmentation,
    TimelineEvent,
)


def _resolve_bratious_dir(data_dir: Path) -> Path | None:
    for candidate in (
        data_dir / "public_datasets" / "BraTioUS",
        PROJECT_ROOT / "demo_bundle" / "BraTioUS",
    ):
        if candidate.exists() and (candidate / "images").exists():
            return candidate
    return None


def _rel_or_posix(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def import_parity_demo_bundle(db: Session) -> None:
    """Idempotently populate curated BraTioUS iUS, AI registry, assessments, review queue, and timeline."""
    data_dir = Path(settings.DATA_DIR)

    # 1. AI Model Registry (verify actual checkpoint files before marking available)
    mri_ckpt = data_dir / "models" / "mri" / "monai_3d_unet.pt"
    us_ckpt = data_dir / "models" / "ultrasound" / "pytorch_2d_unet.pt"

    if db.query(AIModel).filter(AIModel.model_name == "MONAI-3D-UNet-BraTS").first() is None:
        db.add(
            AIModel(
                model_name="MONAI-3D-UNet-BraTS",
                model_version="0.2.0-arch",
                input_modality="MRI",
                status="loaded_cpu" if mri_ckpt.exists() else "registered_not_loaded",
                training_status="trained_checkpoint" if mri_ckpt.exists() else "untrained_weights_not_bundled",
                model_file_location="models/mri/monai_3d_unet.pt",
                inference_mode="trained_checkpoint" if mri_ckpt.exists() else "untrained_architecture_only",
                notes="Dedicated 3D MRI segmentation pipeline. Weights not bundled in lightweight deployment.",
            )
        )

    if db.query(AIModel).filter(AIModel.model_name == "PyTorch-2D-UNet-iUS").first() is None:
        db.add(
            AIModel(
                model_name="PyTorch-2D-UNet-iUS",
                model_version="0.2.0-arch",
                input_modality="ULTRASOUND",
                status="loaded_cpu" if us_ckpt.exists() else "registered_not_loaded",
                training_status="trained_checkpoint" if us_ckpt.exists() else "untrained_weights_not_bundled",
                model_file_location="models/ultrasound/pytorch_2d_unet.pt",
                inference_mode="trained_checkpoint" if us_ckpt.exists() else "untrained_architecture_only",
                notes="Dedicated 2D intraoperative ultrasound pipeline. Weights not bundled in lightweight deployment.",
            )
        )
    db.flush()

    bratious_dir = _resolve_bratious_dir(data_dir)
    if bratious_dir is None:
        db.commit()
        return

    # 2. Curated BraTioUS Intraoperative Ultrasound Case (ULTRASOUND only -> MRI/3D/Comparison remain blank)
    demo_case = db.query(PatientCase).filter(PatientCase.case_code == "BRATIOUS-DEMO").first()
    if demo_case is None:
        demo_case = PatientCase(
            case_code="BRATIOUS-DEMO",
            display_name="BraTioUS Intraoperative Ultrasound Subset (CC BY 4.0)",
            age_years=None,
            sex="De-identified",
            clinical_summary=(
                "Curated 12-frame intraoperative 2D B-mode ultrasound subset from BraTioUS "
                "(Zenodo 16887363, CC BY 4.0) with expert reference annotations. "
                "Demonstration sequences only; not paired with preoperative MRI."
            ),
            primary_region="Intraoperative B-mode Ultrasound (BraTioUS-001 & BraTioUS-002)",
            status="ready_for_demo",
            review_status="reference_ground_truth",
            data_source="BraTioUS_CC_BY_4.0",
            is_synthetic=False,
        )
        db.add(demo_case)
        db.flush()

        # 3. Studies & Expert Reference Segmentations (no fabricated AI predictions or fake clinician reviews)
        total_imported_frames = 0
        for pid in ("BraTioUS-001", "BraTioUS-002"):
            imgs = sorted((bratious_dir / "images").glob(f"{pid}_*.nii.gz"))
            if not imgs:
                continue
            first_img = imgs[0]
            study = ImagingStudy(
                case_id=demo_case.id,
                modality="ULTRASOUND",
                sequence_name=f"{pid} — Authentic 2D B-mode iUS ({len(imgs)} frames, CC BY 4.0)",
                file_path=_rel_or_posix(first_img),
                original_file_path=_rel_or_posix(first_img),
                file_format="NIFTI",
                processing_status="ready",
                spatial_calibrated=False,
                voxel_spacing_mm="Uncalibrated 2D iUS",
                dimensions="2D B-mode",
                data_source="BraTioUS_CC_BY_4.0",
                is_synthetic=False,
            )
            db.add(study)
            db.flush()

            for idx, img_p in enumerate(imgs):
                mask_p = bratious_dir / "labels" / img_p.name
                if not mask_p.exists():
                    continue
                mask_arr = np.asarray(nib.load(str(mask_p)).dataobj)
                px_area = int(np.count_nonzero(mask_arr > 0))
                total_imported_frames += 1

                # Add first frame of each patient to Segmentation review queue as expert reference
                if idx == 0:
                    db.add(
                        Segmentation(
                            study_id=study.id,
                            model_id=None,
                            inference_type="expert_reference_annotation",
                            mask_file_path=_rel_or_posix(mask_p),
                            suspected_region_detected=px_area > 0,
                            confidence_score=None,
                            uncertainty_note=(
                                f"Expert reference annotation for {img_p.name} (BraTioUS CC BY 4.0); "
                                "not an AI prediction."
                            ),
                            review_status="pending_review",
                        )
                    )

                h, w = mask_arr.shape[:2]
                db.add(
                    FrameAssessment(
                        case_id=demo_case.id,
                        source_frame=f"{pid.upper()}-f{idx:03d} ({img_p.name})",
                        timestamp_iso=datetime.now(timezone.utc).isoformat(),
                        is_synthetic=False,
                        detection_status="expert_reference_annotation",
                        detection_label="Expert Reference Annotation (BraTioUS CC BY 4.0)",
                        review_status="reference_ground_truth",
                        pixel_area=px_area,
                        pixel_dimensions=f"{w} x {h} px",
                        physical_area_mm2=None,
                        physical_dimensions_mm=None,
                        measurement_availability="pixels_only_uncalibrated",
                        volume_cm3=None,
                        volume_availability="unavailable_isolated_2d_frame",
                        image_quality="acceptable",
                        uncertainty="expert_reference_only_no_trained_weights",
                        model_version="Expert Annotation (BraTioUS CC BY 4.0)",
                        caveat=(
                            "BraTioUS expert reference annotation (not an AI prediction). "
                            "Physical area and 3D volume unavailable without spatial calibration."
                        ),
                    )
                )

        db.add(
            Assessment(
                case_id=demo_case.id,
                segmentation_id=None,
                modality="ULTRASOUND",
                suspected_region_detected=True,
                estimated_area_mm2=None,
                calibrated_dimensions_mm=None,
                volume_cm3=None,
                image_quality="acceptable",
                model_uncertainty="expert_reference_only_no_trained_weights",
                review_status="reference_ground_truth",
                caveat_note=(
                    "Displays BraTioUS CC BY 4.0 expert reference annotations (12 frames). "
                    "Trained 2D U-Net weights are not bundled; absence of AI prediction does not imply absence of tumour."
                ),
            )
        )

        # 4. Clearly labelled Simulated Demonstration Timeline Events (no fake clinical history)
        db.add_all(
            [
                TimelineEvent(
                    case_id=demo_case.id,
                    event_type="case_created",
                    title="[Demonstration Workflow] BraTioUS Subset Indexed (CC BY 4.0)",
                    description=f"Loaded {total_imported_frames} de-identified 2D iUS frames (BraTioUS-001 & BraTioUS-002).",
                    actor="system_demo",
                ),
                TimelineEvent(
                    case_id=demo_case.id,
                    event_type="ultrasound_input_started",
                    title="[Demonstration Workflow] SimulatedInputAdapter Ready",
                    description="Ordered B-mode demonstration playback ready (not a live hardware probe).",
                    actor="SimulatedInputAdapter",
                ),
                TimelineEvent(
                    case_id=demo_case.id,
                    event_type="assessment_recorded",
                    title="[Demonstration Workflow] Reference Mask Pixel Areas Computed",
                    description="Computed uncalibrated 2D pixel areas from BraTioUS expert masks; 3D volume marked unavailable.",
                    actor="system_demo",
                ),
                TimelineEvent(
                    case_id=demo_case.id,
                    event_type="review_ready",
                    title="[Demonstration Workflow] Clinical Review Queue Initialized",
                    description="Expert reference annotations queued for human-in-the-loop review (no pre-fabricated approvals).",
                    actor="system_demo",
                ),
            ]
        )

    db.commit()
