"""Idempotent procedural generator for TT-FGS-001 synthetic fluorescence demonstration data.

All assets generated here are clearly labelled SYNTHETIC DEMONSTRATION — NOT REAL PATIENT DATA.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np


def _draw_coherent_scene(
    frame_idx: int,
    total_frames: int,
    width: int = 384,
    height: int = 288,
) -> Dict[str, Any]:
    """Render matching white-light, 5-ALA, Fluorescein, ICG, and ROI mask for one frame."""
    t = frame_idx / max(1, total_frames - 1)
    # Subtle simulated camera drift (+-6 px) so sequence playback shows realistic motion
    dx = int(round(5.0 * np.sin(t * 2.0 * np.pi)))
    dy = int(round(3.0 * np.cos(t * 2.0 * np.pi)))

    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    cx, cy = width * 0.52 + dx, height * 0.48 + dy

    # 1. Surgical field vignette & cortical parenchyma base
    dist_center = np.sqrt(((xx - cx) / (width * 0.44)) ** 2 + ((yy - cy) / (height * 0.44)) ** 2)
    field_mask = np.clip(1.0 - np.clip((dist_center - 0.72) / 0.28, 0.0, 1.0), 0.0, 1.0)

    # Subtle deterministic cortical sulcal undulations
    sulci = 0.5 + 0.5 * np.sin((xx - dx) * 0.055 + np.cos((yy - dy) * 0.04) * 1.4)
    cortex_r = (195 - 32 * sulci) * field_mask
    cortex_g = (145 - 35 * sulci) * field_mask
    cortex_b = (135 - 32 * sulci) * field_mask

    # Simulated tumour focus (irregular multi-lobed region)
    tx = (xx - (cx + 12)) / 36.0
    ty = (yy - (cy - 6)) / 28.0
    angle = np.arctan2(ty, tx)
    lobe = 1.0 + 0.22 * np.sin(3.0 * angle + 0.6) + 0.12 * np.cos(5.0 * angle)
    tumour_rad = np.sqrt(tx ** 2 + ty ** 2) / lobe
    # Simulated progressive debulking factor across frames (subtle intensity modulation)
    debulk_factor = 1.0 - 0.18 * t
    tumour_core = np.clip(1.0 - tumour_rad, 0.0, 1.0) * debulk_factor
    edema_rim = np.clip(1.0 - np.abs(tumour_rad - 1.08) / 0.35, 0.0, 1.0)

    # White-light RGB -> BGR
    wl_r = np.clip(cortex_r + 22 * tumour_core - 12 * edema_rim, 0, 255)
    wl_g = np.clip(cortex_g - 18 * tumour_core + 8 * edema_rim, 0, 255)
    wl_b = np.clip(cortex_b - 15 * tumour_core + 5 * edema_rim, 0, 255)
    wl_bgr = np.stack([wl_b, wl_g, wl_r], axis=-1).astype(np.uint8)

    # Shared cortical vessel polylines (drawn identically on WL and ICG!)
    vessel_pts_1 = np.array(
        [[60 + dx, 70 + dy], [125 + dx, 105 + dy], [185 + dx, 128 + dy], [255 + dx, 165 + dy], [320 + dx, 205 + dy]],
        dtype=np.int32,
    )
    vessel_pts_2 = np.array(
        [[85 + dx, 220 + dy], [145 + dx, 185 + dy], [195 + dx, 145 + dy], [260 + dx, 95 + dy], [315 + dx, 65 + dy]],
        dtype=np.int32,
    )
    cv2.polylines(wl_bgr, [vessel_pts_1], False, (35, 38, 155), 3, cv2.LINE_AA)
    cv2.polylines(wl_bgr, [vessel_pts_2], False, (38, 42, 145), 2, cv2.LINE_AA)

    # 2. 5-ALA / PpIX: Blue-violet excitation + pink/red PpIX fluorescence in tumour focus
    ala_b = np.clip(78 * field_mask + 35 * tumour_core, 0, 255)
    ala_g = np.clip(22 * field_mask + 28 * tumour_core, 0, 255)
    ala_r = np.clip(28 * field_mask + 215 * np.power(tumour_core, 0.75) + 45 * edema_rim, 0, 255)
    ala_bgr = np.stack([ala_b, ala_g, ala_r], axis=-1).astype(np.uint8)

    # 3. Sodium Fluorescein: Green/yellow BBB disruption (tumour core + perilesional rim)
    fna_field = np.clip(tumour_core * 0.85 + edema_rim * 0.95, 0.0, 1.0)
    fna_b = np.clip(18 * field_mask + 15 * fna_field, 0, 255)
    fna_g = np.clip(38 * field_mask + 210 * fna_field, 0, 255)
    fna_r = np.clip(24 * field_mask + 145 * fna_field, 0, 255)
    fna_bgr = np.stack([fna_b, fna_g, fna_r], axis=-1).astype(np.uint8)

    # 4. ICG Near-Infrared Vascular Perfusion (time-dependent arterial/venous transit)
    bolus = float(np.exp(-((t - 0.45) ** 2) / 0.09))
    icg_bg = (18 * field_mask + 18 * bolus * field_mask).astype(np.uint8)
    icg_bgr = np.stack([icg_bg, icg_bg, icg_bg], axis=-1)
    v_val = int(round(80 + 170 * bolus))
    cv2.polylines(icg_bgr, [vessel_pts_1], False, (v_val, v_val, v_val), 4, cv2.LINE_AA)
    cv2.polylines(icg_bgr, [vessel_pts_2], False, (int(v_val * 0.85), int(v_val * 0.85), int(v_val * 0.85)), 3, cv2.LINE_AA)

    # Normalized Signal ROI & Background ROI bounding boxes
    sig_roi = {
        "x": round(float((cx + 12 - 34) / width), 4),
        "y": round(float((cy - 6 - 26) / height), 4),
        "w": round(float(68 / width), 4),
        "h": round(float(52 / height), 4),
    }
    bg_roi = {
        "x": round(float((cx - 115) / width), 4),
        "y": round(float((cy + 40) / height), 4),
        "w": round(float(54 / width), 4),
        "h": round(float(44 / height), 4),
    }

    return {
        "white_light_bgr": wl_bgr,
        "ala_bgr": ala_bgr,
        "fluorescein_bgr": fna_bgr,
        "icg_bgr": icg_bgr,
        "signal_roi": sig_roi,
        "background_roi": bg_roi,
    }


def ensure_tt_fgs_001_demo_assets(data_dir: Path, total_frames: int = 24) -> Dict[str, Any]:
    """Idempotently generate TT-FGS-001 synthetic fluorescence demo sequence & metadata."""
    demo_dir = data_dir / "synthetic_demo" / "fluorescence" / "TT-FGS-001"
    meta_path = demo_dir / "metadata.json"
    wl_dir = demo_dir / "white_light"
    ala_dir = demo_dir / "ala_ppix"
    fna_dir = demo_dir / "fluorescein"
    icg_dir = demo_dir / "icg"
    ann_dir = demo_dir / "annotations"

    if meta_path.exists() and len(list(wl_dir.glob("*.png"))) >= total_frames:
        return json.loads(meta_path.read_text(encoding="utf-8"))

    for d in (wl_dir, ala_dir, fna_dir, icg_dir, ann_dir):
        d.mkdir(parents=True, exist_ok=True)

    frames_meta: List[Dict[str, Any]] = []
    fps = 6.0
    for idx in range(total_frames):
        scene = _draw_coherent_scene(idx, total_frames)
        fname = f"frame_{idx:03d}.png"
        cv2.imwrite(str(wl_dir / fname), scene["white_light_bgr"])
        cv2.imwrite(str(ala_dir / fname), scene["ala_bgr"])
        cv2.imwrite(str(fna_dir / fname), scene["fluorescein_bgr"])
        cv2.imwrite(str(icg_dir / fname), scene["icg_bgr"])

        ann = {
            "frame_index": idx,
            "timestamp_sec": round(idx / fps, 2),
            "signal_roi": scene["signal_roi"],
            "background_roi": scene["background_roi"],
            "note": "Synthetic demonstration ROI; not histopathologically confirmed.",
        }
        (ann_dir / f"frame_{idx:03d}.json").write_text(json.dumps(ann, indent=2), encoding="utf-8")
        frames_meta.append(ann)

    meta = {
        "case_id": "TT-FGS-001",
        "title": "TT-FGS-001 — Synthetic Fluorescence-Guided Glioma Demonstration",
        "banner": "SYNTHETIC DEMONSTRATION — NOT REAL PATIENT DATA",
        "is_synthetic": True,
        "total_frames": total_frames,
        "fps": fps,
        "dimensions": [384, 288],
        "agents": ["5-ALA", "FLUORESCEIN", "ICG"],
        "disclaimer": (
            "Procedurally generated synthetic surgical demonstration sequence. "
            "Not real patient footage, not live camera input, and not diagnostic evidence."
        ),
        "frames": frames_meta,
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta
