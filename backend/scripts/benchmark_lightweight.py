"""Lightweight performance & RAM benchmark for TumorTwin 4D BraTioUS processing."""

import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ultrasound_input.processor import MAX_CACHED_FRAMES, process_ultrasound_frame
from app.ultrasound_input.simulated import SimulatedInputAdapter


class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def get_rss_mb() -> float:
    counters = PROCESS_MEMORY_COUNTERS()
    counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
    handle = ctypes.windll.kernel32.GetCurrentProcess()
    ctypes.windll.kernel32.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
    return round(counters.WorkingSetSize / (1024 * 1024), 2)


def main() -> None:
    data_dir = Path(__file__).resolve().parents[2] / "data"
    rss_start = get_rss_mb()

    adapter = SimulatedInputAdapter(data_dir)
    adapter.select_sequence("BRATIOUS-001")

    cold_times = []
    for i in range(adapter.total_frames()):
        t0 = time.perf_counter()
        frame = adapter.read_frame(i)
        res = process_ultrasound_frame(frame, run_ai=False, include_original=True, db=None)
        cold_times.append(round((time.perf_counter() - t0) * 1000.0, 2))
        assert res["cache_hit"] is False

    warm_times = []
    for i in range(adapter.total_frames()):
        t0 = time.perf_counter()
        frame = adapter.read_frame(i)
        res = process_ultrasound_frame(frame, run_ai=False, include_original=True, db=None)
        warm_times.append(round((time.perf_counter() - t0) * 1000.0, 2))
        assert res["cache_hit"] is True

    rss_after = get_rss_mb()
    report = {
        "max_cached_frames": MAX_CACHED_FRAMES,
        "frames_benchmarked": adapter.total_frames(),
        "cold_load_ms": cold_times,
        "cold_mean_ms": round(sum(cold_times) / len(cold_times), 2),
        "warm_cache_hit_ms": warm_times,
        "warm_mean_ms": round(sum(warm_times) / len(warm_times), 2),
        "rss_before_mb": rss_start,
        "rss_after_mb": rss_after,
        "rss_delta_mb": round(rss_after - rss_start, 2),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
