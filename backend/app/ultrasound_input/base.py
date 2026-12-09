"""Common UltrasoundFrame representation and abstract UltrasoundInputAdapter."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class UltrasoundFrame:
    """Common internal frame representation shared by all input adapters."""

    frame_id: str
    sequence_id: str
    frame_index: int
    total_frames: int
    timestamp_iso: str
    image_path: Path
    source_label: str
    is_synthetic: bool
    is_simulated: bool
    is_ordered_demo_sequence: bool
    expert_mask_path: Optional[Path] = None
    dataset_name: str = ""
    license_name: str = ""
    acquisition_metadata: Dict[str, Any] = field(default_factory=dict)


class UltrasoundInputAdapter(ABC):
    """Abstract base interface for simulated and future hardware ultrasound adapters."""

    adapter_name: str = "BaseAdapter"

    @abstractmethod
    def list_sequences(self) -> List[Dict[str, Any]]:
        """Return available sequences or streams."""

    @abstractmethod
    def select_sequence(self, sequence_id: str) -> Dict[str, Any]:
        """Select a sequence/stream for acquisition."""

    @abstractmethod
    def read_frame(self, index: int) -> UltrasoundFrame:
        """Read and return a single UltrasoundFrame."""

    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        """Return adapter connection and capability status."""
