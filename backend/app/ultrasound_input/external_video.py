"""Future ExternalVideoInputAdapter interface (frame-grabber / DICOM stream)."""

from typing import Any, Dict, List
from app.ultrasound_input.base import UltrasoundFrame, UltrasoundInputAdapter


class ExternalVideoInputAdapter(UltrasoundInputAdapter):
    """Placeholder interface for future external video capture hardware."""

    adapter_name = "ExternalVideoInputAdapter"

    def list_sequences(self) -> List[Dict[str, Any]]:
        return []

    def select_sequence(self, sequence_id: str) -> Dict[str, Any]:
        raise NotImplementedError("ExternalVideoInputAdapter requires hardware frame-grabber integration.")

    def read_frame(self, index: int) -> UltrasoundFrame:
        raise NotImplementedError("ExternalVideoInputAdapter requires hardware frame-grabber integration.")

    def get_status(self) -> Dict[str, Any]:
        return {
            "adapter": self.adapter_name,
            "hardware_connected": False,
            "status": "interface_only",
        }
