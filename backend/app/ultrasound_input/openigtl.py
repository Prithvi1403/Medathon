"""Future OpenIGTLinkInputAdapter interface (live video + optical/EM probe tracking)."""

from typing import Any, Dict, List
from app.ultrasound_input.base import UltrasoundFrame, UltrasoundInputAdapter


class OpenIGTLinkInputAdapter(UltrasoundInputAdapter):
    """Placeholder interface for future OpenIGTLink live ultrasound & tracking streams."""

    adapter_name = "OpenIGTLinkInputAdapter"

    def list_sequences(self) -> List[Dict[str, Any]]:
        return []

    def select_sequence(self, sequence_id: str) -> Dict[str, Any]:
        raise NotImplementedError("OpenIGTLinkInputAdapter requires an active OpenIGTLink server/probe.")

    def read_frame(self, index: int) -> UltrasoundFrame:
        raise NotImplementedError("OpenIGTLinkInputAdapter requires an active OpenIGTLink server/probe.")

    def get_status(self) -> Dict[str, Any]:
        return {
            "adapter": self.adapter_name,
            "hardware_connected": False,
            "status": "interface_only",
            "capabilities": ["live_ultrasound_video", "probe_tracking_transforms"],
        }
