"""SimulatedInputAdapter for ordered demonstration ultrasound sequences."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
import uuid

from app.imaging.demo_assets import ensure_tt001_demo_assets
from app.imaging.ultrasound_loader import read_dataset_manifest
from app.ultrasound_input.base import UltrasoundFrame, UltrasoundInputAdapter


class SimulatedInputAdapter(UltrasoundInputAdapter):
    """Plays recorded/indexed ultrasound frames with start/pause/resume/stop/step."""

    adapter_name = "SimulatedInputAdapter"

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self._active_sequence_id = "TT-001-DEMO-SEQ"
        self._frames_cache: List[Dict[str, Any]] = []
        self._is_synthetic = True
        self._load_manifest()

    def _load_manifest(self) -> None:
        manifest_path = self.data_dir / "manifests" / "tt001_manifest.json"
        if not manifest_path.exists():
            manifest = ensure_tt001_demo_assets(self.data_dir)
        else:
            manifest = read_dataset_manifest(manifest_path)
        self._frames_cache = manifest.get("ultrasound", {}).get("frames", [])
        self._is_synthetic = bool(manifest.get("is_synthetic", True))

    def list_sequences(self) -> List[Dict[str, Any]]:
        return [
            {
                "sequence_id": "TT-001-DEMO-SEQ",
                "case_code": "TT-001",
                "label": "TT-001 Ordered Demonstration Sequence (Independent Frames)",
                "frame_count": len(self._frames_cache),
                "is_synthetic": self._is_synthetic,
                "is_simulated": True,
                "is_ordered_demo_sequence": True,
                "note": "Ordered demonstration sequence from independent synthetic frames; not an original continuous surgical video.",
            }
        ]

    def select_sequence(self, sequence_id: str) -> Dict[str, Any]:
        seqs = {s["sequence_id"]: s for s in self.list_sequences()}
        if sequence_id not in seqs:
            raise ValueError(f"Unknown ultrasound sequence: {sequence_id}")
        self._active_sequence_id = sequence_id
        return seqs[sequence_id]

    def total_frames(self) -> int:
        return len(self._frames_cache)

    def read_frame(self, index: int) -> UltrasoundFrame:
        if not self._frames_cache:
            raise FileNotFoundError("No frames available in simulated ultrasound sequence.")
        if index < 0 or index >= len(self._frames_cache):
            raise IndexError(f"Frame index {index} out of range (0..{len(self._frames_cache) - 1}).")

        entry = self._frames_cache[index]
        img_path = Path(entry["image_path"])
        if not img_path.exists():
            raise FileNotFoundError(f"Missing ultrasound frame file: {img_path}")

        return UltrasoundFrame(
            frame_id=f"{self._active_sequence_id}-F{entry['frame_index']:03d}-{uuid.uuid4().hex[:6]}",
            sequence_id=self._active_sequence_id,
            frame_index=index,
            total_frames=len(self._frames_cache),
            timestamp_iso=datetime.now(timezone.utc).isoformat(),
            image_path=img_path,
            source_label="SYNTHETIC_DEMO",
            is_synthetic=self._is_synthetic,
            is_simulated=True,
            is_ordered_demo_sequence=True,
        )

    def get_status(self) -> Dict[str, Any]:
        return {
            "adapter": self.adapter_name,
            "hardware_connected": False,
            "is_simulated": True,
            "active_sequence_id": self._active_sequence_id,
            "total_frames": len(self._frames_cache),
        }
