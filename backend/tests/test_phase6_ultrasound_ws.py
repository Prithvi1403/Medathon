"""Phase 6 Simulated Ultrasound Input Adapter & WebSocket streaming tests."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.ultrasound_input.device_sdk import DeviceSDKInputAdapter
from app.ultrasound_input.external_video import ExternalVideoInputAdapter
from app.ultrasound_input.simulated import SimulatedInputAdapter


def test_adapters_and_missing_frame_handling():
    sim = SimulatedInputAdapter(Path(settings.DATA_DIR))
    seqs = sim.list_sequences()
    assert len(seqs) >= 1
    assert seqs[0]["is_simulated"] is True
    assert seqs[0]["is_ordered_demo_sequence"] is True

    f0 = sim.read_frame(0)
    assert f0.frame_index == 0
    assert f0.is_simulated is True

    with pytest.raises(IndexError):
        sim.read_frame(999)

    with pytest.raises(NotImplementedError):
        ExternalVideoInputAdapter().read_frame(0)

    with pytest.raises(NotImplementedError):
        DeviceSDKInputAdapter().read_frame(0)


def test_ultrasound_websocket_stream_and_controls():
    with TestClient(app) as client:
        with client.websocket_connect("/api/ws/ultrasound") as ws:
            status_msg = ws.receive_json()
            assert status_msg["type"] == "status"
            assert status_msg["adapter"]["hardware_connected"] is False

            frame0 = ws.receive_json()
            assert frame0["type"] == "frame_update"
            assert frame0["frame_index"] == 0
            assert frame0["is_simulated"] is True
            assert len(frame0["original_png_base64"]) > 100
            assert frame0["expert_annotation"]["available"] is True
            assert len(frame0["expert_annotation"]["mask_png_base64"]) > 100

            ws.send_json({"action": "step", "delta": 1, "run_ai": True})
            frame1 = ws.receive_json()
            assert frame1["type"] == "frame_update"
            assert frame1["frame_index"] == 1
            assert len(frame1["mask_png_base64"]) > 100
            pb = ws.receive_json()
            assert pb["type"] == "playback_state"
            assert pb["frame_index"] == 1

            ws.send_json({"action": "pause"})
            pb_pause = ws.receive_json()
            assert pb_pause["paused"] is True

            ws.send_json({"action": "stop"})
            frame_reset = ws.receive_json()
            assert frame_reset["frame_index"] == 0
            # Original image should be omitted on repeat send for frame 0 to avoid duplication
            assert "original_png_base64" not in frame_reset
