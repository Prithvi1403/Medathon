"""SimpleITK-based spatial registration and correspondence verification."""

from pathlib import Path
from typing import Any, Dict
import SimpleITK as sitk


def register_3d_volumes_sitk(fixed_path: Path, moving_path: Path) -> Dict[str, Any]:
    """Attempt 3D rigid registration between two 3D medical volumes using SimpleITK."""
    if not fixed_path.exists() or not moving_path.exists():
        return {
            "status": "registration_failed",
            "spatial_correspondence_established": False,
            "quality": "failed_missing_file",
            "metric_value": None,
            "reason": "One or both 3D volume files do not exist.",
        }

    try:
        fixed = sitk.ReadImage(str(fixed_path), sitk.sitkFloat32)
        moving = sitk.ReadImage(str(moving_path), sitk.sitkFloat32)
        if fixed.GetDimension() != 3 or moving.GetDimension() != 3:
            return {
                "status": "registration_unavailable_dimension_mismatch",
                "spatial_correspondence_established": False,
                "quality": "unavailable",
                "metric_value": None,
                "reason": (
                    f"3D rigid registration requires two 3D volumes; got "
                    f"{fixed.GetDimension()}D and {moving.GetDimension()}D."
                ),
            }

        initial_tx = sitk.CenteredTransformInitializer(
            fixed,
            moving,
            sitk.Euler3DTransform(),
            sitk.CenteredTransformInitializerFilter.GEOMETRY,
        )
        reg = sitk.ImageRegistrationMethod()
        reg.SetMetricAsMattesMutualInformation(numberOfHistogramBins=32)
        reg.SetMetricSamplingStrategy(reg.RANDOM)
        reg.SetMetricSamplingPercentage(0.1)
        reg.SetInterpolator(sitk.sitkLinear)
        reg.SetOptimizerAsRegularStepGradientDescent(
            learningRate=1.0, minStep=1e-3, numberOfIterations=30
        )
        reg.SetInitialTransform(initial_tx, inPlace=False)
        final_tx = reg.Execute(fixed, moving)
        metric_val = float(reg.GetMetricValue())

        return {
            "status": "registered_3d_rigid",
            "spatial_correspondence_established": True,
            "quality": "converged",
            "metric_value": round(metric_val, 4),
            "transform_parameters": [round(float(p), 4) for p in final_tx.GetParameters()],
            "reason": "SimpleITK 3D rigid mutual-information registration completed.",
        }
    except Exception as exc:
        return {
            "status": "registration_failed",
            "spatial_correspondence_established": False,
            "quality": "failed",
            "metric_value": None,
            "reason": f"SimpleITK registration failed: {exc}",
        }


def assess_mri_us_spatial_correspondence(
    has_3d_mri: bool,
    has_3d_tracked_us: bool,
    mri_path: Path | None = None,
    us_3d_path: Path | None = None,
) -> Dict[str, Any]:
    """Evaluate whether valid MRI-ultrasound spatial correspondence is supported."""
    if not has_3d_mri:
        return {
            "status": "unavailable_missing_mri",
            "spatial_correspondence_established": False,
            "quality": "unavailable",
            "reason": "No 3D preoperative MRI volume available for this case.",
        }
    if not has_3d_tracked_us or us_3d_path is None:
        return {
            "status": "unavailable_no_3d_ultrasound_pose",
            "spatial_correspondence_established": False,
            "quality": "unavailable",
            "reason": (
                "Ultrasound data consists of 2D frames without 3D spatial tracking/pose. "
                "Alignment with 3D MRI is unavailable; displaying separate views."
            ),
        }
    assert mri_path is not None
    return register_3d_volumes_sitk(mri_path, us_3d_path)
