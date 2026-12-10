"""Fluorescence-Guided Surgery (FGS) API router."""

import base64
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import PatientCase
from app.fluorescence.adapters import UploadedImageAdapter
from app.fluorescence.agents import AGENT_PROFILES
from app.fluorescence.demo_assets import ensure_tt_fgs_001_demo_assets
from app.fluorescence.service import analyze_fluorescence_frame

router = APIRouter(prefix="/fluorescence", tags=["fluorescence"])


class FgsReviewCreate(BaseModel):
    case_id: Optional[int] = None
    agent_id: str
    frame_index: int = 1
    decision: str  # accepted | rejected | uncertain
    signal_mean: Optional[float] = None
    sbr: Optional[float] = None
    notes: str = ""
    reviewer_name: str = "Clinician"


def _reviews_file() -> Path:
    p = Path(settings.DATA_DIR) / "fluorescence" / "reviews.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


@router.get("/agents")
def list_fluorescence_agents() -> Dict[str, Any]:
    """Return documented 5-ALA, Sodium Fluorescein, and ICG imaging profiles."""
    return {
        "agents": list(AGENT_PROFILES.values()),
        "hardware_connected": False,
        "prototype_notice": "Research prototype only. Never recommend clinical dye dosing.",
    }


@router.get("/cases")
def list_fluorescence_cases(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Return case associations and strict 2D-to-3D spatial registration guard status."""
    cases = db.query(PatientCase).order_by(PatientCase.id.asc()).all()
    items: List[Dict[str, Any]] = []
    for c in cases:
        items.append({
            "case_id": c.id,
            "case_code": c.case_code,
            "display_name": c.display_name,
            "is_synthetic": c.is_synthetic,
            "data_source": c.data_source,
            "matched_fluorescence_available": False,
            "registration_status": "unavailable_2d_optical_only",
            "twin_3d_update_permitted": False,
            "registration_note": (
                "No camera-to-patient spatial calibration or microscope tracking transform is available; "
                "fluorescence must be inspected independently in 2D."
            ),
        })
    return {
        "cases": items,
        "default_registration_status": "unavailable_2d_optical_only",
        "twin_3d_update_permitted": False,
    }


@router.post("/analyze-frame")
async def analyze_uploaded_fluorescence_frame(
    file: UploadFile = File(...),
    agent_id: str = Form("5-ALA"),
    frame_index: int = Form(1),
    signal_roi_json: Optional[str] = Form(None),
    background_roi_json: Optional[str] = Form(None),
) -> Dict[str, Any]:
    """Analyze an uploaded fluorescence image frame with modular FluorescenceCameraAdapter."""
    if agent_id not in AGENT_PROFILES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported fluorescence agent")
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file uploaded")

    sig_roi = json.loads(signal_roi_json) if signal_roi_json else None
    bg_roi = json.loads(background_roi_json) if background_roi_json else None

    adapter = UploadedImageAdapter(raw, file.filename or "uploaded_frame.png")
    try:
        frame = adapter.acquire_frame(frame_index=frame_index)
        return analyze_fluorescence_frame(frame, agent_id=agent_id, signal_roi=sig_roi, background_roi=bg_roi)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/reviews")
def list_fgs_reviews() -> List[Dict[str, Any]]:
    rf = _reviews_file()
    if not rf.exists():
        return []
    return json.loads(rf.read_text(encoding="utf-8"))


@router.post("/review", status_code=status.HTTP_201_CREATED)
def save_fgs_review(payload: FgsReviewCreate) -> Dict[str, Any]:
    if payload.decision not in {"accepted", "rejected", "uncertain"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid review decision")
    if payload.agent_id not in AGENT_PROFILES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported agent_id")
    rf = _reviews_file()
    existing = json.loads(rf.read_text(encoding="utf-8")) if rf.exists() else []
    entry = {
        "id": f"fgs-{len(existing) + 1}",
        **payload.model_dump(),
        "timestamp_iso": datetime.now(timezone.utc).isoformat(),
    }
    existing.insert(0, entry)
    rf.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    return entry


@router.get("/demo/tt-fgs-001")
def get_tt_fgs_001_demo_metadata() -> Dict[str, Any]:
    """Return metadata for the preloaded TT-FGS-001 synthetic fluorescence demonstration case."""
    data_dir = Path(settings.DATA_DIR)
    meta = ensure_tt_fgs_001_demo_assets(data_dir)
    return {
        **meta,
        "frames_count": len(meta.get("frames", [])),
        "registration_status": "unavailable_2d_optical_only",
        "twin_3d_update_permitted": False,
        "histology_warning": "Fluorescence signal is not equivalent to histopathological confirmation.",
    }


@router.get("/demo/tt-fgs-001/frame/{frame_idx}")
def get_tt_fgs_001_demo_frame(
    frame_idx: int,
    agent_id: str = Query(default="5-ALA"),
) -> Dict[str, Any]:
    """Return synchronized white-light, fluorescence, ROI, and experimental analysis for a demo frame."""
    if agent_id not in AGENT_PROFILES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported fluorescence agent")

    data_dir = Path(settings.DATA_DIR)
    meta = ensure_tt_fgs_001_demo_assets(data_dir)
    total = int(meta["total_frames"])
    clamped = max(0, min(frame_idx, total - 1))

    demo_dir = data_dir / "synthetic_demo" / "fluorescence" / "TT-FGS-001"
    agent_folder = {
        "5-ALA": "ala_ppix",
        "FLUORESCEIN": "fluorescein",
        "ICG": "icg",
    }[agent_id]
    fname = f"frame_{clamped:03d}.png"
    wl_bytes = (demo_dir / "white_light" / fname).read_bytes()
    fl_bytes = (demo_dir / agent_folder / fname).read_bytes()
    ann = json.loads((demo_dir / "annotations" / f"frame_{clamped:03d}.json").read_text(encoding="utf-8"))

    adapter = UploadedImageAdapter(fl_bytes, f"TT-FGS-001/{agent_folder}/{fname}")
    frame = adapter.acquire_frame(frame_index=clamped + 1)
    frame.timestamp_sec = ann["timestamp_sec"]
    analysis = analyze_fluorescence_frame(
        frame,
        agent_id=agent_id,
        signal_roi=ann["signal_roi"],
        background_roi=ann["background_roi"],
    )
    analysis["ai_status"] = "experimental_signal_visualisation"

    return {
        "case_id": "TT-FGS-001",
        "title": meta["title"],
        "banner": meta["banner"],
        "is_synthetic": True,
        "frame_index": clamped,
        "total_frames": total,
        "fps": meta["fps"],
        "timestamp_sec": ann["timestamp_sec"],
        "white_light_png_base64": base64.b64encode(wl_bytes).decode("ascii"),
        "fluorescence_png_base64": base64.b64encode(fl_bytes).decode("ascii"),
        "signal_roi": ann["signal_roi"],
        "background_roi": ann["background_roi"],
        "histology_warning": "Fluorescence signal is not equivalent to histopathological confirmation.",
        **analysis,
    }
