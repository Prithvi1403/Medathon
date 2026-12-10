"""SimulatedInputAdapter for authentic BraTioUS and synthetic TT-001 sequences."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List
import uuid

from app.imaging.demo_assets import ensure_tt001_demo_assets
from app.imaging.ultrasound_loader import read_dataset_manifest
from app.ultrasound_input.base import UltrasoundFrame, UltrasoundInputAdapter


class SimulatedInputAdapter(UltrasoundInputAdapter):
    """Plays ordered demonstration ultrasound sequences with start/pause/resume/stop/step/seek."""

    adapter_name = "SimulatedInputAdapter"

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self._sequences: Dict[str, Dict[str, Any]] = {}
        self._active_sequence_id: str = "TT-001-DEMO-SEQ"
        self._load_all_sequences()

    def _load_all_sequences(self) -> None:
        self._sequences.clear()

        # 1. Prioritize authentic BraTioUS patient sequences if downloaded or bundled
        bratious_dir = self.data_dir / "public_datasets" / "BraTioUS"
        if not bratious_dir.exists():
            bundled_dir = Path(__file__).resolve().parents[3] / "demo_bundle" / "BraTioUS"
            if bundled_dir.exists():
                bratious_dir = bundled_dir
        summary_path = bratious_dir / "subset_summary.json"
        if bratious_dir.exists() and (bratious_dir / "images").exists():
            summary = (
                json.loads(summary_path.read_text(encoding="utf-8"))
                if summary_path.exists()
                else {}
            )
            patient_meta = summary.get("patient_meta", {})

            for pid in ("BraTioUS-001", "BraTioUS-002"):
                imgs = sorted((bratious_dir / "images").glob(f"{pid}_*.nii.gz"))
                if not imgs:
                    continue
                frames = []
                for idx, img_p in enumerate(imgs, start=1):
                    mask_p = bratious_dir / "labels" / img_p.name
                    frames.append(
                        {
                            "frame_index": idx,
                            "image_path": str(img_p),
                            "mask_path": str(mask_p) if mask_p.exists() else None,
                        }
                    )
                meta = patient_meta.get(pid, {})
                seq_id = pid.upper()
                self._sequences[seq_id] = {
                    "sequence_id": seq_id,
                    "case_code": pid,
                    "label": f"{pid} — Authentic BraTioUS iUS ({len(frames)} frames, Esaote 2D)",
                    "frame_count": len(frames),
                    "dataset_name": "BraTioUS (Zenodo 16887363)",
                    "license_name": "CC BY 4.0",
                    "source_label": "INDEPENDENT_RESEARCH_IMAGE",
                    "is_synthetic": False,
                    "is_simulated": True,
                    "is_ordered_demo_sequence": True,
                    "acquisition_metadata": {
                        "manufacturer": meta.get("Manufacturer", "Esaote"),
                        "probe_type": meta.get("Type probe", "linear"),
                        "frequency_range": meta.get("Frecuency range", "3-11Mhz"),
                        "acquisition_type": meta.get("Acquisition type", "2D"),
                        "pathology_grade": f"Grade {meta.get('GRADE')}" if meta.get("GRADE") else None,
                        "idh_status": meta.get("IDH STATUS"),
                        "mgmt_methylation": meta.get("MGMT methylation"),
                    },
                    "note": "Ordered demonstration sequence of independent authentic BraTioUS B-mode frames (CC BY 4.0); not a continuous surgical video.",
                    "frames": frames,
                }

        # 2. Keep TT-001 synthetic sequence clearly labelled as synthetic
        manifest_path = self.data_dir / "manifests" / "tt001_manifest.json"
        if not manifest_path.exists():
            manifest = ensure_tt001_demo_assets(self.data_dir)
        else:
            manifest = read_dataset_manifest(manifest_path)

        tt_frames = manifest.get("ultrasound", {}).get("frames", [])
        self._sequences["TT-001-DEMO-SEQ"] = {
            "sequence_id": "TT-001-DEMO-SEQ",
            "case_code": "TT-001",
            "label": "TT-001 — Synthetic Phantom Sequence (3 frames)",
            "frame_count": len(tt_frames),
            "dataset_name": "TumorTwin 4D Synthetic Phantom",
            "license_name": "Internal Prototype Asset",
            "source_label": "SYNTHETIC_DEMO",
            "is_synthetic": True,
            "is_simulated": True,
            "is_ordered_demo_sequence": True,
            "acquisition_metadata": {
                "manufacturer": "Synthetic Phantom",
                "probe_type": "None (Geometric Phantom)",
                "acquisition_type": "2D Synthetic",
            },
            "note": "Synthetic geometric phantom frames for software pipeline testing only.",
            "frames": tt_frames,
        }

        if "BRATIOUS-001" in self._sequences:
            self._active_sequence_id = "BRATIOUS-001"
        else:
            self._active_sequence_id = "TT-001-DEMO-SEQ"

    def list_sequences(self) -> List[Dict[str, Any]]:
        return [
            {k: v for k, v in seq.items() if k != "frames"}
            for seq in self._sequences.values()
        ]

    def select_sequence(self, sequence_id: str) -> Dict[str, Any]:
        if sequence_id not in self._sequences:
            raise ValueError(f"Unknown ultrasound sequence: {sequence_id}")
        self._active_sequence_id = sequence_id
        return {k: v for k, v in self._sequences[sequence_id].items() if k != "frames"}

    def total_frames(self) -> int:
        seq = self._sequences.get(self._active_sequence_id, {})
        return len(seq.get("frames", []))

    def read_frame(self, index: int) -> UltrasoundFrame:
        seq = self._sequences.get(self._active_sequence_id)
        if not seq:
            raise FileNotFoundError("Active ultrasound sequence not found.")
        frames = seq.get("frames", [])
        if not frames:
            raise FileNotFoundError("No frames available in simulated ultrasound sequence.")
        if index < 0 or index >= len(frames):
            raise IndexError(f"Frame index {index} out of range (0..{len(frames) - 1}).")

        entry = frames[index]
        img_path = Path(entry["image_path"])
        if not img_path.exists():
            raise FileNotFoundError(f"Missing ultrasound frame file: {img_path}")

        mask_raw = entry.get("mask_path")
        mask_path = Path(mask_raw) if mask_raw and Path(mask_raw).exists() else None

        return UltrasoundFrame(
            frame_id=f"{self._active_sequence_id}-F{entry['frame_index']:03d}-{uuid.uuid4().hex[:6]}",
            sequence_id=self._active_sequence_id,
            frame_index=index,
            total_frames=len(frames),
            timestamp_iso=datetime.now(timezone.utc).isoformat(),
            image_path=img_path,
            source_label=seq["source_label"],
            is_synthetic=seq["is_synthetic"],
            is_simulated=True,
            is_ordered_demo_sequence=True,
            expert_mask_path=mask_path,
            dataset_name=seq["dataset_name"],
            license_name=seq["license_name"],
            acquisition_metadata=seq.get("acquisition_metadata", {}),
        )

    def get_status(self) -> Dict[str, Any]:
        return {
            "adapter": self.adapter_name,
            "hardware_connected": False,
            "is_simulated": True,
            "active_sequence_id": self._active_sequence_id,
            "total_frames": self.total_frames(),
        }
