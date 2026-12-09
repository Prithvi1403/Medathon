"""WebSocket router for simulated intraoperative ultrasound streaming."""

import asyncio
from pathlib import Path
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models import PatientCase, TimelineEvent
from app.ultrasound_input.processor import process_ultrasound_frame
from app.ultrasound_input.simulated import SimulatedInputAdapter

router = APIRouter(tags=["ultrasound-ws"])


@router.websocket("/ws/ultrasound")
async def ultrasound_stream_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    adapter = SimulatedInputAdapter(Path(settings.DATA_DIR))

    state = {
        "playing": False,
        "paused": False,
        "frame_index": 0,
        "speed": 1.0,
        "run_ai": False,  # Default False: no pretrained BraTioUS weights bundled
    }
    sent_originals: set[tuple[str, int]] = set()

    async def send_current_frame() -> None:
        idx = state["frame_index"]
        seq_id = adapter._active_sequence_id
        try:
            frame = adapter.read_frame(idx)
            cache_key = (seq_id, idx)
            include_orig = cache_key not in sent_originals
            db = SessionLocal()
            try:
                payload = await asyncio.to_thread(
                    process_ultrasound_frame,
                    frame,
                    bool(state["run_ai"]),
                    include_orig,
                    db,
                )
            finally:
                db.close()
            if include_orig:
                sent_originals.add(cache_key)
            await websocket.send_json(payload)
        except Exception as exc:
            await websocket.send_json(
                {
                    "type": "error",
                    "frame_index": idx,
                    "message": str(exc),
                }
            )

    async def playback_loop() -> None:
        while True:
            if state["playing"] and not state["paused"]:
                await send_current_frame()
                total = max(1, adapter.total_frames())
                state["frame_index"] = (state["frame_index"] + 1) % total
                interval = max(0.35, 1.5 / max(0.25, float(state["speed"])))
                await asyncio.sleep(interval)
            else:
                await asyncio.sleep(0.1)

    await websocket.send_json(
        {
            "type": "status",
            "adapter": adapter.get_status(),
            "sequences": adapter.list_sequences(),
        }
    )
    await send_current_frame()

    loop_task = asyncio.create_task(playback_loop())
    try:
        while True:
            msg = await websocket.receive_json()
            action = msg.get("action")
            if action == "select_sequence":
                seq_id = msg.get("sequence_id", adapter._active_sequence_id)
                adapter.select_sequence(seq_id)
                state["frame_index"] = 0
                state["playing"] = False
                state["paused"] = False
                await send_current_frame()
            elif action == "start":
                state["speed"] = float(msg.get("speed", state["speed"]))
                state["run_ai"] = bool(msg.get("run_ai", state["run_ai"]))
                state["playing"] = True
                state["paused"] = False
                db = SessionLocal()
                try:
                    tt = db.query(PatientCase).filter(PatientCase.case_code == "TT-001").first()
                    if tt:
                        db.add(
                            TimelineEvent(
                                case_id=tt.id,
                                event_type="ultrasound_input_started",
                                title="Simulated Ultrasound Input Started",
                                description=f"Sequence {adapter._active_sequence_id} started at {state['speed']}x.",
                                actor="SimulatedInputAdapter",
                            )
                        )
                        db.commit()
                finally:
                    db.close()
            elif action == "pause":
                state["paused"] = True
            elif action == "resume":
                state["paused"] = False
                state["playing"] = True
            elif action == "stop":
                state["playing"] = False
                state["paused"] = False
                state["frame_index"] = 0
                await send_current_frame()
            elif action == "step":
                delta = int(msg.get("delta", 1))
                state["run_ai"] = bool(msg.get("run_ai", state["run_ai"]))
                state["playing"] = False
                total = max(1, adapter.total_frames())
                state["frame_index"] = (state["frame_index"] + delta) % total
                await send_current_frame()
            elif action == "seek":
                target_idx = int(msg.get("frame_index", 0))
                state["playing"] = False
                total = max(1, adapter.total_frames())
                state["frame_index"] = max(0, min(target_idx, total - 1))
                await send_current_frame()
            elif action == "set_speed":
                state["speed"] = float(msg.get("speed", 1.0))
            elif action == "set_run_ai":
                state["run_ai"] = bool(msg.get("run_ai", False))
                await send_current_frame()

            await websocket.send_json(
                {
                    "type": "playback_state",
                    "playing": state["playing"],
                    "paused": state["paused"],
                    "frame_index": state["frame_index"],
                    "speed": state["speed"],
                    "run_ai": state["run_ai"],
                }
            )
    except WebSocketDisconnect:
        pass
    finally:
        loop_task.cancel()
