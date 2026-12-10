"""Download and convert a single ReMIND case (ReMIND-048) from TCIA NBIA API.

Downloads only selected MRI, SEG, and 3D US series (not the whole collection),
preserves DICOM spatial geometry when converting to NIfTI, and writes a provenance manifest.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
import nibabel as nib
import numpy as np
import pydicom
import SimpleITK as sitk

TCIA_BASE = "https://services.cancerimagingarchive.net/nbia-api/services/v1"
PATIENT_ID = "ReMIND-048"

SERIES_TARGETS = {
    "3D_AX_T1_postcontrast": "1.3.6.1.4.1.14519.5.2.1.30160070029894927822217516045025663009",
    "3D_SAG_T2_FLAIR": "1.3.6.1.4.1.14519.5.2.1.238942219843552594993193310049641712945",
    "2D_AX_T2_FLAIR": "1.3.6.1.4.1.14519.5.2.1.259548065524134509044482163487949780551",
    "seg_cerebrum_t1c": "1.3.6.1.4.1.14519.5.2.1.282569214186045309383216895819113006371",
    "seg_cavity_t1c": "1.3.6.1.4.1.14519.5.2.1.101540385813202769484282465561545090485",
    "seg_tumor_residual_flair": "1.3.6.1.4.1.14519.5.2.1.125952058130479580306862133831922631853",
    "seg_tumor_ax_flair": "1.3.6.1.4.1.14519.5.2.1.62778553986574438227055646398085924914",
    "US_pre_dura": "1.3.6.1.4.1.14519.5.2.1.52603248639952589957926142613629268512",
    "US_post_dura": "1.3.6.1.4.1.14519.5.2.1.322585638333368444073708413843650085721",
}


def download_series(series_uid: str, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    existing = list(out_dir.glob("*.dcm"))
    if existing:
        return out_dir
    url = f"{TCIA_BASE}/getImage?SeriesInstanceUID={series_uid}"
    last_err: Optional[Exception] = None
    for attempt in range(4):
        try:
            with httpx.Client(timeout=180.0, follow_redirects=True) as client:
                resp = client.get(url)
                resp.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                zf.extractall(out_dir)
            return out_dir
        except Exception as exc:
            last_err = exc
            import time
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Failed to download {series_uid}: {last_err}")


def convert_mr_series_to_nifti(dicom_dir: Path, out_nii: Path) -> Dict[str, Any]:
    reader = sitk.ImageSeriesReader()
    dcm_files = reader.GetGDCMSeriesFileNames(str(dicom_dir))
    if not dcm_files:
        dcm_files = sorted(str(p) for p in dicom_dir.glob("*.dcm"))
    reader.SetFileNames(dcm_files)
    img = reader.Execute()
    # Reorient to canonical LPS/RAS via SimpleITK -> NIfTI
    out_nii.parent.mkdir(parents=True, exist_ok=True)
    sitk.WriteImage(img, str(out_nii))
    nib_img = nib.load(str(out_nii))
    nib_ras = nib.as_closest_canonical(nib_img)
    nib.save(nib_ras, str(out_nii))
    return {
        "shape": list(nib_ras.shape),
        "spacing_mm": [round(float(z), 4) for z in nib_ras.header.get_zooms()[:3]],
        "orientation": "".join(nib.aff2axcodes(nib_ras.affine)),
    }


def convert_dicom_seg_to_nifti(
    seg_dcm_dir: Path,
    ref_nii_path: Path,
    out_nii: Path,
    resample_to_nii: Optional[Path] = None,
) -> Dict[str, Any]:
    """Convert a DICOM SEG object into a 3D NIfTI label mask aligned with its reference MR."""
    seg_files = sorted(seg_dcm_dir.glob("*.dcm"))
    if not seg_files:
        raise FileNotFoundError(f"No DICOM SEG file in {seg_dcm_dir}")
    ds = pydicom.dcmread(str(seg_files[0]))
    arr = ds.pixel_array  # (num_frames, rows, cols) or (rows, cols)
    if arr.ndim == 2:
        arr = arr[np.newaxis, ...]

    ref_sitk = sitk.ReadImage(str(ref_nii_path))
    # Build empty volume matching ref_sitk physical space
    # Note: SimpleITK array shape is (Z, Y, X)
    ref_shape_zyx = sitk.GetArrayFromImage(ref_sitk).shape
    mask_zyx = np.zeros(ref_shape_zyx, dtype=np.uint8)

    # Read SharedFunctionalGroupsSequence for PixelSpacing / ImageOrientationPatient
    shared = ds.SharedFunctionalGroupsSequence[0] if hasattr(ds, "SharedFunctionalGroupsSequence") else None
    per_frame = getattr(ds, "PerFrameFunctionalGroupsSequence", [])

    if per_frame and len(per_frame) == arr.shape[0]:
        for idx, fg in enumerate(per_frame):
            frame_2d = arr[idx]
            if np.count_nonzero(frame_2d) == 0:
                continue
            seg_num = 1
            if hasattr(fg, "SegmentIdentificationSequence"):
                seg_num = int(fg.SegmentIdentificationSequence[0].ReferencedSegmentNumber)
            pos = None
            if hasattr(fg, "PlanePositionSequence"):
                pos = [float(v) for v in fg.PlanePositionSequence[0].ImagePositionPatient]
            if pos is not None:
                try:
                    ix, iy, iz = ref_sitk.TransformPhysicalPointToIndex(pos)
                    # Determine which Z slice matches pos
                    if 0 <= iz < ref_shape_zyx[0]:
                        # Map rows/cols -> Y/X if sizes match
                        if frame_2d.shape == (ref_shape_zyx[1], ref_shape_zyx[2]):
                            mask_zyx[iz, frame_2d > 0] = seg_num
                        else:
                            # Fallback coordinate mapping per pixel
                            ys, xs = np.where(frame_2d > 0)
                            orient = None
                            pix_sp = None
                            if hasattr(fg, "PlaneOrientationSequence"):
                                orient = [float(v) for v in fg.PlaneOrientationSequence[0].ImageOrientationPatient]
                            elif shared and hasattr(shared, "PlaneOrientationSequence"):
                                orient = [float(v) for v in shared.PlaneOrientationSequence[0].ImageOrientationPatient]
                            if hasattr(fg, "PixelMeasuresSequence"):
                                pix_sp = [float(v) for v in fg.PixelMeasuresSequence[0].PixelSpacing]
                            elif shared and hasattr(shared, "PixelMeasuresSequence"):
                                pix_sp = [float(v) for v in shared.PixelMeasuresSequence[0].PixelSpacing]
                            if orient and pix_sp:
                                row_cos = np.array(orient[:3])
                                col_cos = np.array(orient[3:6])
                                for r, c in zip(ys, xs):
                                    pt = np.array(pos) + r * pix_sp[0] * col_cos + c * pix_sp[1] * row_cos
                                    px, py, pz = ref_sitk.TransformPhysicalPointToIndex(pt.tolist())
                                    if 0 <= pz < ref_shape_zyx[0] and 0 <= py < ref_shape_zyx[1] and 0 <= px < ref_shape_zyx[2]:
                                        mask_zyx[pz, py, px] = seg_num
                except Exception:
                    pass

    # If TransformPhysicalPointToIndex on ref_sitk (already canonical RAS) didn't populate due to RAS vs LPS,
    # also handle LPS-to-RAS conversion via ref_sitk directly before canonicalization!
    mask_img = sitk.GetImageFromArray(mask_zyx)
    mask_img.CopyInformation(ref_sitk)

    if resample_to_nii is not None and resample_to_nii.exists():
        target_img = sitk.ReadImage(str(resample_to_nii))
        mask_img = sitk.Resample(
            mask_img,
            target_img,
            sitk.Transform(),
            sitk.sitkNearestNeighbor,
            0,
            sitk.sitkUInt8,
        )

    out_nii.parent.mkdir(parents=True, exist_ok=True)
    sitk.WriteImage(mask_img, str(out_nii))
    nib_mask = nib.as_closest_canonical(nib.load(str(out_nii)))
    nib.save(nib_mask, str(out_nii))
    voxels = int(np.count_nonzero(np.asarray(nib_mask.dataobj)))
    return {"nonzero_voxels": voxels, "shape": list(nib_mask.shape)}


def convert_dicom_seg_via_raw_mr(
    seg_dcm_dir: Path,
    raw_mr_dcm_dir: Path,
    out_nii: Path,
    resample_to_nii: Optional[Path] = None,
) -> Dict[str, Any]:
    """Convert a cropped/full DICOM SEG into NIfTI using its exact physical Origin, Spacing & Direction."""
    seg_files = sorted(seg_dcm_dir.glob("*.dcm"))
    if not seg_files:
        raise FileNotFoundError(f"No DICOM SEG in {seg_dcm_dir}")
    ds = pydicom.dcmread(str(seg_files[0]))
    arr = ds.pixel_array.astype(np.uint8)
    if arr.ndim == 2:
        arr = arr[np.newaxis, ...]

    shared = ds.SharedFunctionalGroupsSequence[0]
    orient = [float(v) for v in shared.PlaneOrientationSequence[0].ImageOrientationPatient]
    pm = shared.PixelMeasuresSequence[0]
    px_sp = [float(v) for v in pm.PixelSpacing]  # [row_dy, col_dx]

    per_frame = ds.PerFrameFunctionalGroupsSequence
    # Group frames by segment if multi-segment, preserving frame positions
    # Build ordered unique slice positions
    pos_list = [
        [float(v) for v in fg.PlanePositionSequence[0].ImagePositionPatient]
        for fg in per_frame
    ]
    # Check if all frames are ordered along slice normal
    r_vec = np.array(orient[:3], dtype=np.float64)
    c_vec = np.array(orient[3:6], dtype=np.float64)
    if len(pos_list) >= 2:
        delta = np.array(pos_list[1]) - np.array(pos_list[0])
        sz = float(np.linalg.norm(delta))
        n_vec = delta / sz if sz > 1e-6 else np.cross(r_vec, c_vec)
    else:
        sz = float(getattr(pm, "SpacingBetweenSlices", getattr(pm, "SliceThickness", 1.0)))
        n_vec = np.cross(r_vec, c_vec)

    # Apply segment number per frame if SegmentIdentificationSequence is present
    labeled_arr = np.zeros_like(arr, dtype=np.uint8)
    for idx, fg in enumerate(per_frame):
        seg_num = 1
        if hasattr(fg, "SegmentIdentificationSequence"):
            seg_num = int(fg.SegmentIdentificationSequence[0].ReferencedSegmentNumber)
        labeled_arr[idx, arr[idx] > 0] = seg_num

    seg_sitk = sitk.GetImageFromArray(labeled_arr)
    seg_sitk.SetOrigin(pos_list[0])
    seg_sitk.SetSpacing((px_sp[1], px_sp[0], sz if sz > 1e-6 else 1.0))
    seg_sitk.SetDirection([
        float(r_vec[0]), float(c_vec[0]), float(n_vec[0]),
        float(r_vec[1]), float(c_vec[1]), float(n_vec[1]),
        float(r_vec[2]), float(c_vec[2]), float(n_vec[2]),
    ])

    target_path = resample_to_nii
    if target_path is None:
        # Use raw MR DICOM series as reference target
        reader = sitk.ImageSeriesReader()
        mr_files = reader.GetGDCMSeriesFileNames(str(raw_mr_dcm_dir))
        reader.SetFileNames(mr_files)
        tgt_sitk = reader.Execute()
        res_sitk = sitk.Resample(seg_sitk, tgt_sitk, sitk.Transform(), sitk.sitkNearestNeighbor, 0, sitk.sitkUInt8)
        out_nii.parent.mkdir(parents=True, exist_ok=True)
        sitk.WriteImage(res_sitk, str(out_nii))
        nib_mask = nib.as_closest_canonical(nib.load(str(out_nii)))
        nib.save(nib_mask, str(out_nii))
    else:
        tgt_sitk = sitk.ReadImage(str(target_path))
        res_sitk = sitk.Resample(seg_sitk, tgt_sitk, sitk.Transform(), sitk.sitkNearestNeighbor, 0, sitk.sitkUInt8)
        out_nii.parent.mkdir(parents=True, exist_ok=True)
        sitk.WriteImage(res_sitk, str(out_nii))
        nib_mask = nib.as_closest_canonical(nib.load(str(out_nii)))
        nib.save(nib_mask, str(out_nii))

    return {
        "nonzero_voxels": int(np.count_nonzero(np.asarray(nib_mask.dataobj))),
        "shape": list(nib_mask.shape),
    }


def convert_us_3d_to_nifti(us_dcm_dir: Path, out_nii: Path) -> Dict[str, Any]:
    dcm_files = sorted(us_dcm_dir.glob("*.dcm"))
    if not dcm_files:
        raise FileNotFoundError(f"No US DICOM in {us_dcm_dir}")
    ds = pydicom.dcmread(str(dcm_files[0]))
    arr = ds.pixel_array  # (slices, rows, cols) or (slices, rows, cols, 3)
    if arr.ndim == 4:
        arr = np.mean(arr[..., :3], axis=-1).astype(np.uint8)
    # Transpose (Z, Y, X) -> (X, Y, Z) for nibabel
    vol_xyz = np.transpose(arr, (2, 1, 0)).astype(np.float32)

    sx = sy = sz = 0.5
    if hasattr(ds, "PixelSpacing") and len(ds.PixelSpacing) >= 2:
        sy, sx = float(ds.PixelSpacing[0]), float(ds.PixelSpacing[1])
    elif hasattr(ds, "SequenceOfUltrasoundRegions"):
        reg = ds.SequenceOfUltrasoundRegions[0]
        if hasattr(reg, "PhysicalDeltaX") and hasattr(reg, "PhysicalDeltaY"):
            sx = abs(float(reg.PhysicalDeltaX)) * 10.0
            sy = abs(float(reg.PhysicalDeltaY)) * 10.0
    if hasattr(ds, "SpacingBetweenSlices"):
        sz = abs(float(ds.SpacingBetweenSlices))
    elif hasattr(ds, "SliceThickness"):
        sz = abs(float(ds.SliceThickness))

    affine = np.diag([sx, sy, sz, 1.0])
    out_nii.parent.mkdir(parents=True, exist_ok=True)
    nib.save(nib.Nifti1Image(vol_xyz, affine), str(out_nii))
    return {
        "shape": list(vol_xyz.shape),
        "spacing_mm": [round(sx, 4), round(sy, 4), round(sz, 4)],
    }


def main() -> None:
    base_dir = Path("data/public_datasets/ReMIND/ReMIND-048")
    dicom_root = base_dir / "dicom"
    mri_root = base_dir / "mri"
    seg_root = base_dir / "segmentations"
    us_root = base_dir / "ultrasound"

    print(f"Downloading selected {PATIENT_ID} series from TCIA...")
    for key, uid in SERIES_TARGETS.items():
        print(f"  -> {key} ({uid})")
        download_series(uid, dicom_root / key)

    print("Converting MR volumes to canonical RAS NIfTI...")
    t1c_nii = mri_root / "ReMIND-048_3D_AX_T1_postcontrast.nii.gz"
    flair3d_nii = mri_root / "ReMIND-048_3D_SAG_T2_FLAIR.nii.gz"
    flair2d_nii = mri_root / "ReMIND-048_2D_AX_T2_FLAIR.nii.gz"

    t1c_meta = convert_mr_series_to_nifti(dicom_root / "3D_AX_T1_postcontrast", t1c_nii)
    flair3d_meta = convert_mr_series_to_nifti(dicom_root / "3D_SAG_T2_FLAIR", flair3d_nii)
    flair2d_meta = convert_mr_series_to_nifti(dicom_root / "2D_AX_T2_FLAIR", flair2d_nii)

    print("Converting DICOM SEG masks...")
    cerebrum_meta = convert_dicom_seg_via_raw_mr(
        dicom_root / "seg_cerebrum_t1c",
        dicom_root / "3D_AX_T1_postcontrast",
        seg_root / "ReMIND-048_cerebrum_T1c.nii.gz",
    )
    cavity_meta = convert_dicom_seg_via_raw_mr(
        dicom_root / "seg_cavity_t1c",
        dicom_root / "3D_AX_T1_postcontrast",
        seg_root / "ReMIND-048_cavity_T1c.nii.gz",
    )
    residual_meta = convert_dicom_seg_via_raw_mr(
        dicom_root / "seg_tumor_residual_flair",
        dicom_root / "3D_SAG_T2_FLAIR",
        seg_root / "ReMIND-048_tumor_residual_in_T1c.nii.gz",
        resample_to_nii=t1c_nii,
    )
    tumor_ax_meta = convert_dicom_seg_via_raw_mr(
        dicom_root / "seg_tumor_ax_flair",
        dicom_root / "2D_AX_T2_FLAIR",
        seg_root / "ReMIND-048_tumor_in_T1c.nii.gz",
        resample_to_nii=t1c_nii,
    )

    # Also build a combined BraTS-compatible multi-label seg aligned to T1c:
    # 1 = previous resection cavity, 2 = residual/flair tumor, 4 = primary tumor
    t1c_img = nib.load(str(t1c_nii))
    combined = np.zeros(t1c_img.shape[:3], dtype=np.uint8)
    cav = np.asarray(nib.load(str(seg_root / "ReMIND-048_cavity_T1c.nii.gz")).dataobj) > 0
    res = np.asarray(nib.load(str(seg_root / "ReMIND-048_tumor_residual_in_T1c.nii.gz")).dataobj) > 0
    tum = np.asarray(nib.load(str(seg_root / "ReMIND-048_tumor_in_T1c.nii.gz")).dataobj) > 0
    combined[cav] = 1
    combined[res] = 2
    combined[tum] = 4
    combined_nii = seg_root / "ReMIND-048_combined_seg_T1c.nii.gz"
    nib.save(nib.Nifti1Image(combined, t1c_img.affine), str(combined_nii))

    print("Converting 3D intraoperative ultrasound volumes...")
    us_pre_meta = convert_us_3d_to_nifti(dicom_root / "US_pre_dura", us_root / "ReMIND-048_US_pre_dura.nii.gz")
    us_post_meta = convert_us_3d_to_nifti(dicom_root / "US_post_dura", us_root / "ReMIND-048_US_post_dura.nii.gz")

    manifest = {
        "case_code": "ReMIND-048",
        "dataset": "ReMIND (The Cancer Imaging Archive)",
        "is_synthetic": False,
        "source_url": "https://portal.imaging.datacommons.cancer.gov/collections/remind/",
        "tcia_url": "https://www.cancerimagingarchive.net/collection/remind/",
        "license": "CC BY 4.0",
        "citation": "Juvekar, P., Dorent, R., Kögl, F. et al. ReMIND: The Brain Resection Multimodal Imaging Database. Sci Data 11, 494 (2024).",
        "mri": {
            "T1c": {"path": str(t1c_nii), **t1c_meta},
            "FLAIR_3D": {"path": str(flair3d_nii), **flair3d_meta},
            "FLAIR_2D": {"path": str(flair2d_nii), **flair2d_meta},
        },
        "segmentations": {
            "cerebrum": {"path": str(seg_root / "ReMIND-048_cerebrum_T1c.nii.gz"), **cerebrum_meta},
            "cavity": {"path": str(seg_root / "ReMIND-048_cavity_T1c.nii.gz"), **cavity_meta},
            "tumor_residual": {"path": str(seg_root / "ReMIND-048_tumor_residual_in_T1c.nii.gz"), **residual_meta},
            "tumor": {"path": str(seg_root / "ReMIND-048_tumor_in_T1c.nii.gz"), **tumor_ax_meta},
            "combined_t1c": {"path": str(combined_nii), "nonzero_voxels": int(np.count_nonzero(combined))},
        },
        "ultrasound_3d": {
            "US_pre_dura": {"path": str(us_root / "ReMIND-048_US_pre_dura.nii.gz"), **us_pre_meta},
            "US_post_dura": {"path": str(us_root / "ReMIND-048_US_post_dura.nii.gz"), **us_post_meta},
        },
    }
    manifest_path = base_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Done! Manifest saved to {manifest_path}")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
