"""Modular FluorescenceCameraAdapter hierarchy for future OR microscope integration."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

import cv2
import numpy as np


@dataclass
class FluorescenceFrame:
    frame_index: int
    image_bgr: np.ndarray
    source_name: str
    adapter_name: str
    hardware_connected: bool
    timestamp_sec: Optional[float] = None
    metadata: Optional[Dict[str, Any]] = None


class FluorescenceCameraAdapter(ABC):
    """Replaceable acquisition interface for uploaded media, recorded video, or future OR cameras."""

    adapter_name: str = "FluorescenceCameraAdapter"
    hardware_connected: bool = False

    @abstractmethod
    def acquire_frame(self, frame_index: int = 0) -> FluorescenceFrame:
        """Acquire a single frame in internal BGR uint8 representation."""


class UploadedImageAdapter(FluorescenceCameraAdapter):
    adapter_name = "UploadedImageAdapter"
    hardware_connected = False

    def __init__(self, image_bytes: bytes, source_name: str) -> None:
        self.image_bytes = image_bytes
        self.source_name = source_name

    def acquire_frame(self, frame_index: int = 0) -> FluorescenceFrame:
        arr = np.frombuffer(self.image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError(f"Unsupported or unreadable image file: {self.source_name}")
        return FluorescenceFrame(
            frame_index=frame_index,
            image_bgr=img,
            source_name=self.source_name,
            adapter_name=self.adapter_name,
            hardware_connected=False,
            metadata={"width": int(img.shape[1]), "height": int(img.shape[0]), "channels": int(img.shape[2])},
        )


class RecordedVideoAdapter(FluorescenceCameraAdapter):
    adapter_name = "RecordedVideoAdapter"
    hardware_connected = False

    def __init__(self, video_path: Path) -> None:
        self.video_path = video_path

    def acquire_frame(self, frame_index: int = 0) -> FluorescenceFrame:
        cap = cv2.VideoCapture(str(self.video_path))
        if not cap.isOpened():
            raise ValueError(f"Unable to open recorded video: {self.video_path.name}")
        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1)
            clamped = max(0, min(frame_index, max(0, total - 1)))
            cap.set(cv2.CAP_PROP_POS_FRAMES, clamped)
            ok, frame = cap.read()
            if not ok or frame is None:
                raise ValueError(f"Failed to read frame {clamped} from {self.video_path.name}")
            return FluorescenceFrame(
                frame_index=clamped,
                image_bgr=frame,
                source_name=self.video_path.name,
                adapter_name=self.adapter_name,
                hardware_connected=False,
                timestamp_sec=round(clamped / max(fps, 1.0), 3),
                metadata={"total_frames": total, "fps": round(fps, 2)},
            )
        finally:
            cap.release()


class MicroscopeExoscopeCameraAdapter(FluorescenceCameraAdapter):
    """Future interface placeholder for Zeiss BLUE 400 / Leica FL400 / NIR exoscope cameras."""

    adapter_name = "MicroscopeExoscopeCameraAdapter"
    hardware_connected = False

    def acquire_frame(self, frame_index: int = 0) -> FluorescenceFrame:
        raise NotImplementedError(
            "No physical fluorescence surgical microscope/exoscope camera is connected to this prototype."
        )
