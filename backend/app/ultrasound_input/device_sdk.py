"""Future DeviceSDKInputAdapter interface (OEM ultrasound probe SDK)."""

from typing import Any, Dict, List
from app.ultrasound_input.base import UltrasoundFrame, UltrasoundInputAdapter


class DeviceSDKInputAdapter(UltrasoundInputAdapter):
    """Placeholder interface for future OEM ultrasound probe SDK integration."""

    adapter_name = "DeviceSDKInputAdapter"

    def list_sequences(self) -> List[Dict[str, Any]]:
        return []

    def select_sequence(self, sequence_id: str) -> Dict[str, Any]:
        raise NotImplementedError("DeviceSDKInputAdapter requires OEM ultrasound probe SDK.")

    def read_frame(self, index: int) -> UltrasoundFrame:
        raise NotImplementedError("DeviceSDKInputAdapter requires OEM ultrasound probe SDK.")

    def get_status(self) -> Dict[str, Any]:
        return {
            "adapter": self.adapter_name,
            "hardware_connected": False,
            "status": "interface_only",
        }
