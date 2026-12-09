"""Secure preoperative medical image upload validation & processing (NIfTI, NRRD, DICOM, 2D preview)."""

import io
import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List
import nibabel as nib
import numpy as np
from PIL import Image
import pydicom
import SimpleITK as sitk

SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_token(value: str, fallback: str = "item") -> str:
    cleaned = SAFE_NAME_RE.sub("_", Path(value).name).strip("._")
    if not cleaned or ".." in cleaned:
        return fallback
    return cleaned


def _safe_extract_zip(zip_bytes: bytes, dest_dir: Path) -> List[Path]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    extracted: List[Path] = []
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            safe_rel = Path(member.filename)
            if safe_rel.is_absolute() or ".." in safe_rel.parts:
                raise ValueError(f"Blocked unsafe archive path: {member.filename}")
            target = (dest_dir / safe_rel.name).resolve()
            if dest_dir.resolve() not in target.parents:
                raise ValueError(f"Blocked path traversal in archive: {member.filename}")
            target.write_bytes(zf.read(member))
            extracted.append(target)
    return extracted


def process_uploaded_imaging(
    data_dir: Path,
    case_code: str,
    sequence_name: str,
    uploaded_files: List[tuple[str, bytes]],
    is_synthetic: bool = False,
) -> Dict[str, Any]:
    """Validate and process uploaded medical imaging while preserving original files untouched."""
    if not uploaded_files:
        raise ValueError("No files were provided in the upload.")

    safe_case = sanitize_token(case_code, "CASE")
    safe_seq = sanitize_token(sequence_name, "MRI")
    bucket = "synthetic_demo" if is_synthetic else "public_datasets"
    orig_dir = data_dir / bucket / safe_case / "original" / safe_seq
    proc_dir = data_dir / bucket / safe_case / "processed" / safe_seq
    orig_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)

    # Save original files untouched
    saved_originals: List[Path] = []
    for raw_name, content in uploaded_files:
        safe_fn = sanitize_token(raw_name, "upload.bin")
        out_p = orig_dir / safe_fn
        out_p.write_bytes(content)
        saved_originals.append(out_p)

    # Case 1: Single NIfTI (.nii / .nii.gz)
    if len(saved_originals) == 1 and (
        saved_originals[0].name.lower().endswith(".nii.gz")
        or saved_originals[0].suffix.lower() == ".nii"
    ):
        orig_p = saved_originals[0]
        try:
            img = nib.load(str(orig_p))
            arr = np.asarray(img.dataobj)
        except Exception as exc:
            raise ValueError(f"Invalid NIfTI file contents: {exc}") from exc
        if arr.ndim < 3 or arr.size == 0 or not np.all(np.isfinite(arr)):
            raise ValueError(f"NIfTI volume must be a valid non-empty 3D/4D array (got shape {arr.shape}).")

        proc_p = proc_dir / f"{safe_case}_{safe_seq}.nii.gz"
        nib.save(img, str(proc_p))
        zooms = [float(z) for z in img.header.get_zooms()[:3]]
        origin = [round(float(v), 2) for v in img.affine[:3, 3]]
        return {
            "file_path": str(proc_p),
            "original_file_path": str(orig_p),
            "file_format": "NIfTI",
            "dimensions": " x ".join(str(int(s)) for s in arr.shape[:3]),
            "voxel_spacing_mm": " x ".join(f"{z:.2f}" for z in zooms) + " mm",
            "orientation": "".join(nib.aff2axcodes(img.affine)),
            "origin_mm": ", ".join(str(o) for o in origin),
            "spatial_calibrated": True,
            "processing_status": "processed_3d_volume",
        }

    # Case 2: Single NRRD (.nrrd / .nhdr)
    if len(saved_originals) == 1 and saved_originals[0].suffix.lower() in {".nrrd", ".nhdr"}:
        orig_p = saved_originals[0]
        try:
            sitk_img = sitk.ReadImage(str(orig_p))
        except Exception as exc:
            raise ValueError(f"Invalid NRRD file contents: {exc}") from exc
        if sitk_img.GetDimension() != 3:
            raise ValueError(f"Expected 3D NRRD volume, got {sitk_img.GetDimension()}D.")
        proc_p = proc_dir / f"{safe_case}_{safe_seq}.nii.gz"
        sitk.WriteImage(sitk_img, str(proc_p))
        nib_img = nib.load(str(proc_p))
        size = sitk_img.GetSize()
        spacing = sitk_img.GetSpacing()
        origin = [round(float(v), 2) for v in sitk_img.GetOrigin()]
        return {
            "file_path": str(proc_p),
            "original_file_path": str(orig_p),
            "file_format": "NRRD",
            "dimensions": " x ".join(str(int(s)) for s in size),
            "voxel_spacing_mm": " x ".join(f"{float(z):.2f}" for z in spacing) + " mm",
            "orientation": "".join(nib.aff2axcodes(nib_img.affine)),
            "origin_mm": ", ".join(str(o) for o in origin),
            "spatial_calibrated": True,
            "processing_status": "processed_3d_volume",
        }

    # Case 3: DICOM ZIP archive or multiple/single .dcm files
    dicom_dir = orig_dir / "dicom_series"
    is_zip = len(saved_originals) == 1 and saved_originals[0].suffix.lower() == ".zip"
    if is_zip:
        _safe_extract_zip(saved_originals[0].read_bytes(), dicom_dir)
    elif all(p.suffix.lower() == ".dcm" for p in saved_originals):
        dicom_dir = orig_dir
    elif len(saved_originals) == 1 and saved_originals[0].suffix.lower() in {".png", ".jpg", ".jpeg"}:
        # 2D preview image only — never accepted as a 3D medical volume
        orig_p = saved_originals[0]
        try:
            with Image.open(orig_p) as im:
                im.verify()
            with Image.open(orig_p) as im2:
                w, h = im2.size
        except Exception as exc:
            raise ValueError(f"Invalid PNG/JPEG image file: {exc}") from exc
        return {
            "file_path": None,
            "original_file_path": str(orig_p),
            "file_format": orig_p.suffix.lstrip(".").upper(),
            "dimensions": f"{w} x {h} px (2D preview)",
            "voxel_spacing_mm": "Uncalibrated",
            "orientation": "N/A",
            "origin_mm": "N/A",
            "spatial_calibrated": False,
            "processing_status": "preview_only_not_3d",
        }
    else:
        raise ValueError(
            "Unsupported upload format. Accepted: .nii, .nii.gz, .nrrd, .dcm series, .zip (DICOM), or .png/.jpg preview."
        )

    dcm_files = sorted(dicom_dir.glob("*.dcm"))
    if not dcm_files:
        raise ValueError("No .dcm files found in uploaded DICOM series/archive.")

    # Validate individual DICOM headers & series consistency
    series_uids = set()
    shapes = set()
    for df in dcm_files:
        try:
            ds = pydicom.dcmread(str(df), stop_before_pixels=True)
            series_uids.add(str(getattr(ds, "SeriesInstanceUID", "unknown")))
            shapes.add((getattr(ds, "Rows", None), getattr(ds, "Columns", None)))
        except Exception as exc:
            raise ValueError(f"Corrupt or invalid DICOM file '{df.name}': {exc}") from exc

    if len(series_uids) > 1:
        raise ValueError("Inconsistent DICOM upload: files belong to multiple SeriesInstanceUIDs.")
    if len(shapes) > 1 or (None, None) in shapes:
        raise ValueError("Incomplete or inconsistent DICOM slice dimensions.")

    series_ids = sitk.ImageSeriesReader.GetGDCMSeriesIDs(str(dicom_dir))
    if not series_ids:
        raise ValueError("SimpleITK could not detect a valid DICOM series.")
    series_names = sitk.ImageSeriesReader.GetGDCMSeriesFileNames(str(dicom_dir), series_ids[0])
    if len(series_names) < 2:
        raise ValueError("Incomplete DICOM 3D series: at least 2 slices are required for a 3D volume.")

    reader = sitk.ImageSeriesReader()
    reader.SetFileNames(series_names)
    sitk_vol = reader.Execute()

    proc_p = proc_dir / f"{safe_case}_{safe_seq}.nii.gz"
    sitk.WriteImage(sitk_vol, str(proc_p))
    nib_img = nib.load(str(proc_p))

    size = sitk_vol.GetSize()
    spacing = sitk_vol.GetSpacing()
    origin = [round(float(v), 2) for v in sitk_vol.GetOrigin()]
    return {
        "file_path": str(proc_p),
        "original_file_path": str(saved_originals[0]),
        "file_format": "DICOM",
        "dimensions": " x ".join(str(int(s)) for s in size),
        "voxel_spacing_mm": " x ".join(f"{float(z):.2f}" for z in spacing) + " mm",
        "orientation": "".join(nib.aff2axcodes(nib_img.affine)),
        "origin_mm": ", ".join(str(o) for o in origin),
        "spatial_calibrated": True,
        "processing_status": f"processed_3d_dicom ({len(series_names)} slices)",
    }
