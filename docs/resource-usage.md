# TumorTwin 4D — Resource Usage & Performance Benchmark (Phase H)

## 1. Storage & Dataset Footprint
- **Total `data/` Directory Size:** `7.36 MB` (12 BraTioUS `.nii.gz` frames + 12 expert masks + `TT-001` synthetic phantom + `tumortwin.db`).
- **LRU Frame Cache Limit:** `MAX_CACHED_FRAMES = 16` (configurable via `TUMORTWIN_FRAME_CACHE_SIZE`).

## 2. Measured Frame Processing Latency (`benchmark_lightweight.py`, `BRATIOUS-001`, 6 frames, ~2015 × 1398 px)
| Metric | Isolated Run (`task-879`) | Under Concurrent Load (`task-889`) |
|---|---|---|
| **Cold Load + Decode + Resize + Contour (mean)** | `364.68 ms` | `574.85 ms` |
| **Warm LRU Cache Hit (mean)** | `121.56 ms` | `301.34 ms` |
| **Effective Throughput (Warm)** | ~`8.2 FPS` (not 15–30 FPS) | ~`3.3 FPS` |

## 3. Resource Budget Compliance
- **No Training Executed:** Zero nnU-Net, MONAI, or PyTorch training jobs started.
- **No Full Dataset Downloads:** Only 12 BraTioUS frames fetched via HTTP Range (`remotezip`).
- **CPU-Only Execution:** Runs on CPU (`torch 2.15.0+cpu`) with single-volume/single-frame processing, remaining well under the 10–12 GB RAM budget on the 16 GB Windows laptop.
