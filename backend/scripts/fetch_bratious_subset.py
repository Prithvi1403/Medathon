"""Fetch a small, permitted CC BY 4.0 subset (12 frames + masks + metadata) from BraTioUS on Zenodo."""

import io
import json
import zipfile
from pathlib import Path
import nibabel as nib
import numpy as np
import openpyxl
import requests
from remotezip import RemoteZip


def fetch_subset() -> None:
    root = Path(__file__).resolve().parents[2]
    out = root / "data" / "public_datasets" / "BraTioUS"
    (out / "images").mkdir(parents=True, exist_ok=True)
    (out / "labels").mkdir(parents=True, exist_ok=True)

    meta_url = "https://zenodo.org/api/records/16887363/files/BraTioUS%20-%20Metadata.zip/content"
    r = requests.get(meta_url, timeout=60)
    r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
        (out / "BraTioUS - Metadata.xlsx").write_bytes(zf.read("BraTioUS - Metadata.xlsx"))

    wb = openpyxl.load_workbook(out / "BraTioUS - Metadata.xlsx", read_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h) for h in rows[0]]
    patient_meta = {}
    for row in rows[1:]:
        row_dict = dict(zip(headers, row))
        pid = str(row_dict.get("Patient_ID") or row_dict.get("patient_id") or row[0])
        if pid in {"BraTioUS-001", "BraTioUS-002"}:
            patient_meta[pid] = {k: (str(v) if v is not None else None) for k, v in row_dict.items()}

    targets = [f"BraTioUS-001_{i}.nii.gz" for i in range(1, 7)] + [
        f"BraTioUS-002_{i}.nii.gz" for i in range(1, 7)
    ]

    img_url = "https://zenodo.org/api/records/16887363/files/ioUS-BraTioUS-dataset.zip/content"
    with RemoteZip(img_url) as rz:
        for t in targets:
            (out / "images" / t).write_bytes(rz.read(f"imagesBraTioUS-public-dataset/{t}"))

    seg_url = "https://zenodo.org/api/records/16887363/files/tumor-segmentation-BraTioUS-dataset.zip/content"
    with RemoteZip(seg_url) as rz:
        for t in targets:
            (out / "labels" / t).write_bytes(rz.read(f"labelsBraTioUS-public-dataset/{t}"))

    sample_img = nib.load(str(out / "images" / "BraTioUS-001_1.nii.gz"))
    sample_seg = nib.load(str(out / "labels" / "BraTioUS-001_1.nii.gz"))
    summary = {
        "headers": headers,
        "patient_meta": patient_meta,
        "sample_shape": [int(s) for s in sample_img.shape],
        "sample_zooms": [float(z) for z in sample_img.header.get_zooms()],
        "sample_seg_labels": [int(v) for v in np.unique(sample_seg.dataobj)],
    }
    (out / "subset_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Downloaded 12 BraTioUS frames + masks. Summary:", json.dumps(summary, indent=2))


if __name__ == "__main__":
    fetch_subset()
