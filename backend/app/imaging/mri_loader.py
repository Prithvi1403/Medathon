"""MRI file discovery, NIfTI/DICOM loading, metadata extraction, and validation."""

from pathlib import Path
from typing import Any, Dict, List
import nibabel as nib
import numpy as np
import pydicom
import SimpleITK as sitk


def organize_mri_storage(data_dir: Path, case_code: str, is_synthetic: bool = True) -> Path:
    """Return standardized MRI storage directory, separating synthetic from public data."""
    bucket = "synthetic_demo" if is_synthetic else "public_datasets"
    target = data_dir / bucket / case_code / "mri"
    target.mkdir(parents=True, exist_ok=True)
    return target


def discover_mri_files(root_dir: Path) -> Dict[str, List[str]]:
    """Discover NIfTI (.nii, .nii.gz) files and DICOM (.dcm) directories under root_dir."""
    if not root_dir.exists():
        return {"nifti_files": [], "dicom_series_dirs": []}

    nifti_files = sorted(
        [
            str(p)
            for p in root_dir.rglob("*")
            if p.is_file() and (p.name.endswith(".nii.gz") or p.suffix.lower() == ".nii")
        ]
    )
    dicom_dirs = sorted(
        list({str(p.parent) for p in root_dir.rglob("*.dcm") if p.is_file()})
    )
    return {"nifti_files": nifti_files, "dicom_series_dirs": dicom_dirs}


def load_nifti_volume(file_path: Path) -> Dict[str, Any]:
    """Load and validate a NIfTI volume, returning extracted metadata without raw array bloat."""
    if not file_path.exists():
        raise FileNotFoundError(f"NIfTI file not found: {file_path}")

    img = nib.load(str(file_path))
    data = np.asarray(img.dataobj)
    if data.ndim < 3 or data.size == 0:
        raise ValueError(f"Invalid MRI NIfTI dimensions {data.shape} in {file_path.name}")

    zooms = img.header.get_zooms()[:3]
    spacing_str = " x ".join(f"{float(z):.2f}" for z in zooms) + " mm"
    dims_str = " x ".join(str(int(s)) for s in data.shape[:3])
    axcodes = "".join(nib.aff2axcodes(img.affine))

    return {
        "file_path": str(file_path),
        "file_name": file_path.name,
        "format": "NIfTI",
        "dimensions": dims_str,
        "shape": [int(s) for s in data.shape],
        "voxel_spacing_mm": spacing_str,
        "voxel_zooms": [float(z) for z in zooms],
        "orientation": axcodes,
        "dtype": str(data.dtype),
        "intensity_min": float(np.min(data)),
        "intensity_max": float(np.max(data)),
        "valid": True,
    }


def import_dicom_series(dicom_dir: Path) -> Dict[str, Any]:
    """Inspect and validate a DICOM series directory using pydicom + SimpleITK."""
    if not dicom_dir.exists() or not dicom_dir.is_dir():
        raise FileNotFoundError(f"DICOM directory not found: {dicom_dir}")

    series_ids = sitk.ImageSeriesReader.GetGDCMSeriesIDs(str(dicom_dir))
    if not series_ids:
        raise ValueError(f"No valid DICOM series found in {dicom_dir}")

    dicom_files = sitk.ImageSeriesReader.GetGDCMSeriesFileNames(str(dicom_dir), series_ids[0])
    if not dicom_files:
        raise ValueError(f"Empty DICOM series {series_ids[0]} in {dicom_dir}")

    ds = pydicom.dcmread(dicom_files[0], stop_before_pixels=True)
    reader = sitk.ImageSeriesReader()
    reader.SetFileNames(dicom_files)
    sitk_img = reader.Execute()
    size = sitk_img.GetSize()
    spacing = sitk_img.GetSpacing()

    return {
        "directory": str(dicom_dir),
        "format": "DICOM",
        "series_uid": str(series_ids[0]),
        "slice_count": len(dicom_files),
        "dimensions": " x ".join(str(s) for s in size),
        "voxel_spacing_mm": " x ".join(f"{float(sp):.2f}" for sp in spacing) + " mm",
        "modality": str(getattr(ds, "Modality", "MR")),
        "series_description": str(getattr(ds, "SeriesDescription", "Unknown")),
        "valid": True,
    }
