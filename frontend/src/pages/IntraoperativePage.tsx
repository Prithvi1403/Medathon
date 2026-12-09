import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Box,
  Download,
  Eraser,
  GitCompare,
  Maximize2,
  Pause,
  Pencil,
  Play,
  Redo2,
  RefreshCw,
  RotateCcw,
  SkipBack,
  SkipForward,
  Square,
  Undo2,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { api, getApiErrorMessage } from "../services/api";
import type { PatientCase, UltrasoundAdaptersResponse } from "../types/api";
import { Badge, Button, Card, StatusIndicator } from "../components/ui";

type DisplayMode = "original" | "overlay" | "blended" | "contour" | "mask_only" | "side_by_side";

interface BaselineSnapshot {
  sequence_id: string;
  frame_index: number;
  file_name: string;
  is_synthetic: boolean;
  dataset_name: string;
  dimensions_px: string;
  image_quality: string;
  original_png_base64: string;
  expert_available: boolean;
  expert_pixel_area: number | null;
  expert_mask_png_base64: string | null;
  expert_contour_png_base64: string | null;
}

interface WsFramePayload {
  type: "frame_update";
  frame_id: string;
  sequence_id: string;
  frame_index: number;
  total_frames: number;
  file_name: string;
  timestamp_iso: string;
  dataset_name: string;
  license_name: string;
  source_label: string;
  is_synthetic: boolean;
  is_simulated: boolean;
  is_ordered_demo_sequence: boolean;
  acquisition_metadata: Record<string, string | null>;
  dimensions_px: string;
  pixel_spacing_status: string;
  processing_status: string;
  processing_time_ms: number;
  quality?: {
    image_quality: string;
    quality_flags: string[];
  };
  expert_annotation?: {
    available: boolean;
    label: string;
    pixel_area: number | null;
    dimensions_px: string | null;
    mask_png_base64: string | null;
    contour_png_base64: string | null;
  };
  ai_status: string;
  ai_trained_weights_available: boolean;
  uncertainty?: {
    foreground_predictive_std: number;
    uncertain_prediction: boolean;
    uncertainty_note: string;
  } | null;
  prediction_status: string;
  original_png_base64?: string;
  mask_png_base64?: string | null;
  contour_png_base64?: string | null;
}

interface SequenceMeta {
  sequence_id: string;
  case_code: string;
  label: string;
  frame_count: number;
  is_synthetic: boolean;
  note: string;
}

export const IntraoperativePage: React.FC = () => {
  const [wsStatus, setWsStatus] = useState<"connecting" | "connected" | "disconnected">("connecting");
  const [wsError, setWsError] = useState<string | null>(null);
  const [adapters, setAdapters] = useState<UltrasoundAdaptersResponse | null>(null);
  const [preopCases, setPreopCases] = useState<PatientCase[]>([]);
  const [selectedPreopCaseId, setSelectedPreopCaseId] = useState<number | null>(null);
  const [sequences, setSequences] = useState<SequenceMeta[]>([]);
  const [selectedSeq, setSelectedSeq] = useState("BRATIOUS-001");

  const [currentFrame, setCurrentFrame] = useState<WsFramePayload | null>(null);
  const [originalCache, setOriginalCache] = useState<Record<string, string>>({});
  const [playing, setPlaying] = useState(false);
  const [paused, setPaused] = useState(false);
  const [speed, setSpeed] = useState(1.0);
  const [runAi, setRunAi] = useState(false);

  // Viewer interaction state
  const [displayMode, setDisplayMode] = useState<DisplayMode>("overlay");
  const [overlayOpacity, setOverlayOpacity] = useState(0.6);
  const [zoom, setZoom] = useState(1.0);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isPanning, setIsPanning] = useState(false);
  const panStartRef = useRef({ x: 0, y: 0 });
  const [brightness, setBrightness] = useState(100);
  const [contrast, setContrast] = useState(105);
  const viewportRef = useRef<HTMLDivElement | null>(null);

  // Clinician Annotation Canvas + Undo/Redo
  const [annotateMode, setAnnotateMode] = useState<"off" | "brush" | "eraser">("off");
  const [brushSize, setBrushSize] = useState(8);
  const drawCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const [isDrawing, setIsDrawing] = useState(false);
  const undoStackRef = useRef<ImageData[]>([]);
  const redoStackRef = useRef<ImageData[]>([]);
  const [canUndo, setCanUndo] = useState(false);
  const [canRedo, setCanRedo] = useState(false);
  const [reviewerName, setReviewerName] = useState("Dr. Demo Clinician");
  const [reviewNotes, setReviewNotes] = useState("");
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  // Phase F: Baseline vs. Cavity Comparison state
  const [baselineSnap, setBaselineSnap] = useState<BaselineSnapshot | null>(null);
  const [showBaselineCompare, setShowBaselineCompare] = useState(false);
  const [compareNotes, setCompareNotes] = useState("");
  const [compareSavedNotice, setCompareSavedNotice] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);

  const connectWs = () => {
    wsRef.current?.close();
    setWsStatus("connecting");
    setWsError(null);
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/api/ws/ultrasound`);
    wsRef.current = ws;

    ws.onopen = () => {
      setWsStatus("connected");
      setWsError(null);
    };

    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.type === "status") {
        const seqs: SequenceMeta[] = msg.sequences ?? [];
        setSequences(seqs);
        if (msg.adapter?.active_sequence_id) {
          setSelectedSeq(msg.adapter.active_sequence_id);
        }
      } else if (msg.type === "playback_state") {
        setPlaying(Boolean(msg.playing));
        setPaused(Boolean(msg.paused));
        setSpeed(Number(msg.speed ?? 1.0));
        setRunAi(Boolean(msg.run_ai));
      } else if (msg.type === "frame_update") {
        const frame = msg as WsFramePayload;
        const key = `${frame.sequence_id}:${frame.frame_index}`;
        if (frame.original_png_base64) {
          setOriginalCache((prev) => ({ ...prev, [key]: frame.original_png_base64! }));
        }
        setCurrentFrame(frame);
      } else if (msg.type === "error") {
        setWsError(msg.message ?? "Frame processing error.");
      }
    };

    ws.onerror = () => setWsError("WebSocket connection error.");
    ws.onclose = () => {
      setWsStatus("disconnected");
      setPlaying(false);
    };
  };

  useEffect(() => {
    api.getUltrasoundAdapters().then(setAdapters).catch(() => {});
    api
      .getCases()
      .then((list) => {
        setPreopCases(list);
        const tt = list.find((c) => c.case_code === "TT-001");
        setSelectedPreopCaseId(tt ? tt.id : list[0]?.id ?? null);
      })
      .catch(() => {});
    connectWs();
    return () => wsRef.current?.close();
  }, []);

  const sendAction = (payload: Record<string, unknown>) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
    }
  };

  const resetView = () => {
    setZoom(1.0);
    setPan({ x: 0, y: 0 });
    setBrightness(100);
    setContrast(105);
  };

  const toggleFullscreen = () => {
    if (!viewportRef.current) return;
    if (document.fullscreenElement) {
      void document.exitFullscreen();
    } else {
      void viewportRef.current.requestFullscreen();
    }
  };

  // Canvas Undo/Redo helpers
  const pushUndoSnapshot = () => {
    const c = drawCanvasRef.current;
    const ctx = c?.getContext("2d");
    if (!c || !ctx) return;
    undoStackRef.current.push(ctx.getImageData(0, 0, c.width, c.height));
    redoStackRef.current = [];
    setCanUndo(undoStackRef.current.length > 0);
    setCanRedo(false);
  };

  const handleUndo = () => {
    const c = drawCanvasRef.current;
    const ctx = c?.getContext("2d");
    if (!c || !ctx || undoStackRef.current.length === 0) return;
    redoStackRef.current.push(ctx.getImageData(0, 0, c.width, c.height));
    const prev = undoStackRef.current.pop()!;
    ctx.putImageData(prev, 0, 0);
    setCanUndo(undoStackRef.current.length > 0);
    setCanRedo(redoStackRef.current.length > 0);
  };

  const handleRedo = () => {
    const c = drawCanvasRef.current;
    const ctx = c?.getContext("2d");
    if (!c || !ctx || redoStackRef.current.length === 0) return;
    undoStackRef.current.push(ctx.getImageData(0, 0, c.width, c.height));
    const next = redoStackRef.current.pop()!;
    ctx.putImageData(next, 0, 0);
    setCanUndo(undoStackRef.current.length > 0);
    setCanRedo(redoStackRef.current.length > 0);
  };

  const clearAnnotationCanvas = () => {
    const c = drawCanvasRef.current;
    const ctx = c?.getContext("2d");
    if (!c || !ctx) return;
    pushUndoSnapshot();
    ctx.clearRect(0, 0, c.width, c.height);
  };

  const paintAnnotation = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (annotateMode === "off") return;
    const c = drawCanvasRef.current;
    const ctx = c?.getContext("2d");
    if (!c || !ctx) return;
    const rect = c.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * c.width;
    const y = ((e.clientY - rect.top) / rect.height) * c.height;
    ctx.beginPath();
    ctx.arc(x, y, brushSize, 0, Math.PI * 2);
    if (annotateMode === "brush") {
      ctx.globalCompositeOperation = "source-over";
      ctx.fillStyle = "rgba(245, 158, 11, 0.75)";
      ctx.fill();
    } else {
      ctx.globalCompositeOperation = "destination-out";
      ctx.fill();
    }
  };

  const submitClinicianAction = async (decision: "accept" | "edit" | "reject") => {
    if (!currentFrame) return;
    setSavedNotice(null);
    try {
      const editedB64 =
        decision === "edit" && drawCanvasRef.current
          ? drawCanvasRef.current.toDataURL("image/png")
          : undefined;
      const res = await api.saveUltrasoundAnnotation({
        sequence_id: currentFrame.sequence_id,
        frame_index: currentFrame.frame_index,
        frame_id: currentFrame.frame_id,
        decision,
        reviewer_name: reviewerName,
        notes: reviewNotes || `Clinician ${decision} on ${currentFrame.file_name}`,
        edited_mask_base64: editedB64,
      });
      setSavedNotice(
        `Saved ${decision.toUpperCase()} (${new Date(res.timestamp).toLocaleTimeString()})${
          res.clinician_adjusted_mask_path ? " — custom mask stored separately" : ""
        }`
      );
      setReviewNotes("");
    } catch (err) {
      setWsError(getApiErrorMessage(err));
    }
  };

  const handlePinBaseline = async () => {
    if (!currentFrame) return;
    try {
      const snap = await api.getUltrasoundFrameSnapshot(
        currentFrame.sequence_id,
        currentFrame.frame_index
      );
      setBaselineSnap(snap);
      setShowBaselineCompare(true);
      setCompareSavedNotice(null);
    } catch (err) {
      setWsError(getApiErrorMessage(err));
    }
  };

  const handleSaveComparison = async () => {
    if (!baselineSnap || !currentFrame) return;
    try {
      const res = await api.saveBaselineComparison({
        baseline_sequence_id: baselineSnap.sequence_id,
        baseline_frame_index: baselineSnap.frame_index,
        comparison_sequence_id: currentFrame.sequence_id,
        comparison_frame_index: currentFrame.frame_index,
        reviewer_name: reviewerName,
        notes: compareNotes,
      });
      setCompareSavedNotice(`Saved comparison to Surgical Timeline (${new Date(res.timestamp).toLocaleTimeString()}).`);
      setCompareNotes("");
    } catch (err) {
      setWsError(getApiErrorMessage(err));
    }
  };

  const origB64 = currentFrame
    ? currentFrame.original_png_base64 ??
      originalCache[`${currentFrame.sequence_id}:${currentFrame.frame_index}`]
    : undefined;

  const activeMaskB64 = runAi
    ? currentFrame?.mask_png_base64
    : currentFrame?.expert_annotation?.mask_png_base64;
  const activeContourB64 = runAi
    ? currentFrame?.contour_png_base64
    : currentFrame?.expert_annotation?.contour_png_base64;

  const maskLabel = runAi
    ? `AI (${currentFrame?.ai_status ?? "demo"})`
    : currentFrame?.expert_annotation?.label ?? "No Annotation";

  return (
    <div className="space-y-3">
      {/* Provenance & Simulated Input Banner */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-clinical-border bg-clinical-surface px-3.5 py-2 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="warning">Simulated Input</Badge>
          <Badge tone={currentFrame?.is_synthetic ? "warning" : "cyan"}>
            {currentFrame?.is_synthetic
              ? "Synthetic Test Phantom"
              : "Independent Research Image • BraTioUS (CC BY 4.0)"}
          </Badge>
          <Badge tone="neutral">Ordered Demonstration Sequence</Badge>
        </div>
        <div className="flex items-center gap-3">
          <StatusIndicator
            state={
              wsStatus === "connected"
                ? "online"
                : wsStatus === "connecting"
                  ? "warning"
                  : "offline"
            }
            label={`Stream: ${wsStatus}`}
          />
          {wsStatus !== "connected" && (
            <Button size="sm" variant="secondary" onClick={connectWs}>
              <RefreshCw className="h-3.5 w-3.5" />
              Reconnect
            </Button>
          )}
        </div>
      </div>

      {wsError && (
        <div className="rounded border border-clinical-danger/40 bg-clinical-danger/10 px-3 py-2 text-xs text-clinical-danger">
          {wsError}
        </div>
      )}

      {/* Main Workspace: Large Grayscale Viewer (left 9 cols) + Compact Metadata/Controls (right 3 cols) */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
        <div className="lg:col-span-9 space-y-2">
          <Card
            title="Intraoperative B-Mode Ultrasound Workstation"
            subtitle={
              currentFrame
                ? `${currentFrame.file_name} • Frame ${currentFrame.frame_index + 1}/${currentFrame.total_frames} • ${currentFrame.dimensions_px}`
                : "Connecting to sequence..."
            }
            actions={
              <div className="flex flex-wrap items-center gap-1.5">
                <select
                  aria-label="Select Ultrasound Sequence"
                  value={selectedSeq}
                  onChange={(e) => {
                    setSelectedSeq(e.target.value);
                    sendAction({ action: "select_sequence", sequence_id: e.target.value });
                  }}
                  className="rounded border border-clinical-borderStrong bg-clinical-bg px-2 py-1 text-xs text-clinical-text"
                >
                  {sequences.map((s) => (
                    <option key={s.sequence_id} value={s.sequence_id}>
                      {s.label}
                    </option>
                  ))}
                </select>
                {currentFrame && (
                  <>
                    <Button size="sm" variant="secondary" onClick={handlePinBaseline}>
                      Pin Baseline
                    </Button>
                    <a
                      href={`/api/ultrasound/download/${currentFrame.sequence_id}/${currentFrame.frame_index}`}
                      download
                    >
                      <Button size="sm" variant="secondary">
                        <Download className="h-3.5 w-3.5" />
                        Export PNG
                      </Button>
                    </a>
                  </>
                )}
              </div>
            }
          >
            {/* Large Grayscale Viewing Area */}
            <div
              ref={viewportRef}
              className="relative flex min-h-[470px] flex-col items-center justify-center overflow-hidden rounded border border-clinical-border bg-black p-2"
              onWheel={(e) => {
                e.preventDefault();
                setZoom((z) => Math.max(0.5, Math.min(3.5, z + (e.deltaY < 0 ? 0.1 : -0.1))));
              }}
              onMouseDown={(e) => {
                if (annotateMode !== "off") return;
                setIsPanning(true);
                panStartRef.current = { x: e.clientX - pan.x, y: e.clientY - pan.y };
              }}
              onMouseMove={(e) => {
                if (!isPanning || annotateMode !== "off") return;
                setPan({
                  x: e.clientX - panStartRef.current.x,
                  y: e.clientY - panStartRef.current.y,
                });
              }}
              onMouseUp={() => setIsPanning(false)}
              onMouseLeave={() => setIsPanning(false)}
            >
              {!origB64 ? (
                <span className="text-xs text-clinical-muted">Loading ultrasound frame...</span>
              ) : displayMode === "side_by_side" ? (
                <div className="grid w-full grid-cols-2 gap-2">
                  <div className="flex flex-col items-center">
                    <span className="mb-1 font-mono text-[10px] text-clinical-muted">
                      ORIGINAL B-MODE
                    </span>
                    <img
                      src={`data:image/png;base64,${origB64}`}
                      alt="Original ultrasound"
                      style={{ filter: `brightness(${brightness}%) contrast(${contrast}%)` }}
                      className="max-h-[420px] w-full object-contain"
                    />
                  </div>
                  <div className="relative flex flex-col items-center">
                    <span className="mb-1 font-mono text-[10px] text-emerald-400">
                      {maskLabel}
                    </span>
                    <div className="relative flex w-full justify-center">
                      <img
                        src={`data:image/png;base64,${origB64}`}
                        alt="Annotated ultrasound"
                        style={{ filter: `brightness(${brightness}%) contrast(${contrast}%)` }}
                        className="max-h-[420px] w-full object-contain"
                      />
                      {activeMaskB64 && (
                        <img
                          src={`data:image/png;base64,${activeMaskB64}`}
                          alt="Mask"
                          style={{ opacity: overlayOpacity }}
                          className="pointer-events-none absolute inset-0 max-h-[420px] w-full object-contain"
                        />
                      )}
                      {activeContourB64 && (
                        <img
                          src={`data:image/png;base64,${activeContourB64}`}
                          alt="Contour"
                          className="pointer-events-none absolute inset-0 max-h-[420px] w-full object-contain"
                        />
                      )}
                    </div>
                  </div>
                </div>
              ) : (
                <div
                  className="relative flex items-center justify-center select-none"
                  style={{
                    transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                    cursor: annotateMode !== "off" ? "crosshair" : zoom > 1 ? "grab" : "default",
                  }}
                >
                  {displayMode !== "mask_only" && (
                    <img
                      src={`data:image/png;base64,${origB64}`}
                      alt="Intraoperative ultrasound B-mode"
                      draggable={false}
                      style={{ filter: `brightness(${brightness}%) contrast(${contrast}%)` }}
                      className="max-h-[440px] w-auto object-contain"
                    />
                  )}
                  {(displayMode === "overlay" || displayMode === "blended" || displayMode === "mask_only") && activeMaskB64 && (
                    <img
                      src={`data:image/png;base64,${activeMaskB64}`}
                      alt="Segmentation mask"
                      draggable={false}
                      style={{
                        opacity: displayMode === "mask_only" ? 1 : displayMode === "blended" ? overlayOpacity * 0.55 : overlayOpacity,
                        mixBlendMode: displayMode === "blended" ? "screen" : "normal",
                      }}
                      className={`${displayMode === "mask_only" ? "max-h-[440px] w-auto" : "pointer-events-none absolute inset-0 h-full w-full"} object-contain`}
                    />
                  )}
                  {(displayMode === "overlay" || displayMode === "blended" || displayMode === "contour") && activeContourB64 && (
                    <img
                      src={`data:image/png;base64,${activeContourB64}`}
                      alt="Boundary contour"
                      draggable={false}
                      className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                    />
                  )}

                  {/* Clinician Annotation Canvas */}
                  <canvas
                    ref={drawCanvasRef}
                    width={512}
                    height={384}
                    onMouseDown={(e) => {
                      if (annotateMode === "off") return;
                      e.stopPropagation();
                      pushUndoSnapshot();
                      setIsDrawing(true);
                      paintAnnotation(e);
                    }}
                    onMouseMove={(e) => {
                      if (isDrawing) paintAnnotation(e);
                    }}
                    onMouseUp={() => setIsDrawing(false)}
                    onMouseLeave={() => setIsDrawing(false)}
                    className={`absolute inset-0 h-full w-full ${
                      annotateMode === "off" ? "pointer-events-none" : "pointer-events-auto"
                    }`}
                  />
                </div>
              )}

              {/* Top-left Annotation Provenance Badge */}
              <div className="pointer-events-none absolute left-3 top-3 flex gap-2">
                <Badge tone={runAi ? "warning" : "success"}>{maskLabel}</Badge>
                <Badge tone="neutral">Zoom {Math.round(zoom * 100)}%</Badge>
              </div>
            </div>

            {/* Timeline Scrubber & Playback Controls */}
            <div className="mt-3 space-y-2.5 text-xs">
              <div className="flex items-center gap-3">
                <span className="font-mono text-[11px] text-clinical-muted">Timeline</span>
                <input
                  type="range"
                  min={0}
                  max={Math.max(0, (currentFrame?.total_frames ?? 1) - 1)}
                  value={currentFrame?.frame_index ?? 0}
                  onChange={(e) =>
                    sendAction({ action: "seek", frame_index: Number(e.target.value) })
                  }
                  className="flex-1 accent-clinical-cyan"
                />
                <span className="font-mono text-[11px] text-clinical-text">
                  {(currentFrame?.frame_index ?? 0) + 1} / {currentFrame?.total_frames ?? 1}
                </span>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Button
                    size="sm"
                    variant="primary"
                    disabled={playing && !paused}
                    onClick={() =>
                      sendAction({ action: paused ? "resume" : "start", speed, run_ai: runAi })
                    }
                  >
                    <Play className="h-3.5 w-3.5" />
                    {paused ? "Resume" : "Play"}
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={!playing || paused}
                    onClick={() => sendAction({ action: "pause" })}
                  >
                    <Pause className="h-3.5 w-3.5" />
                    Pause
                  </Button>
                  <Button size="sm" variant="danger" onClick={() => sendAction({ action: "stop" })}>
                    <Square className="h-3.5 w-3.5" />
                    Stop
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => sendAction({ action: "step", delta: -1, run_ai: runAi })}
                  >
                    <SkipBack className="h-3.5 w-3.5" />
                    Prev
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => sendAction({ action: "step", delta: 1, run_ai: runAi })}
                  >
                    <SkipForward className="h-3.5 w-3.5" />
                    Next
                  </Button>
                  <select
                    value={speed}
                    onChange={(e) => {
                      const s = Number(e.target.value);
                      setSpeed(s);
                      sendAction({ action: "set_speed", speed: s });
                    }}
                    className="rounded border border-clinical-borderStrong bg-clinical-bg px-2 py-1 font-mono text-xs"
                  >
                    <option value={0.5}>0.5x</option>
                    <option value={1}>1.0x</option>
                    <option value={2}>2.0x</option>
                  </select>
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  <Button size="sm" variant="secondary" onClick={() => setZoom((z) => Math.min(3.5, z + 0.25))}>
                    <ZoomIn className="h-3.5 w-3.5" />
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))}>
                    <ZoomOut className="h-3.5 w-3.5" />
                  </Button>
                  <Button size="sm" variant="secondary" onClick={resetView}>
                    <RotateCcw className="h-3.5 w-3.5" />
                    Fit / Reset
                  </Button>
                  <Button size="sm" variant="secondary" onClick={toggleFullscreen}>
                    <Maximize2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>

              {/* Display Mode, Brightness, Contrast, Opacity */}
              <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-clinical-border bg-clinical-panel p-2">
                <div className="flex flex-wrap gap-1">
                  {(
                    [
                      ["original", "Original"],
                      ["overlay", "Overlay"],
                      ["blended", "Blended"],
                      ["contour", "Contour Only"],
                      ["mask_only", "Mask Only"],
                      ["side_by_side", "Side-by-Side"],
                    ] as Array<[DisplayMode, string]>
                  ).map(([m, label]) => (
                    <Button
                      key={m}
                      size="sm"
                      variant={displayMode === m ? "primary" : "ghost"}
                      onClick={() => setDisplayMode(m)}
                    >
                      {label}
                    </Button>
                  ))}
                </div>
                <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-clinical-muted">
                  <label className="flex items-center gap-1">
                    <span>Bright</span>
                    <input
                      type="range"
                      min={50}
                      max={150}
                      value={brightness}
                      onChange={(e) => setBrightness(Number(e.target.value))}
                      className="w-16 accent-clinical-cyan"
                    />
                  </label>
                  <label className="flex items-center gap-1">
                    <span>Contrast</span>
                    <input
                      type="range"
                      min={50}
                      max={180}
                      value={contrast}
                      onChange={(e) => setContrast(Number(e.target.value))}
                      className="w-16 accent-clinical-cyan"
                    />
                  </label>
                  <label className="flex items-center gap-1">
                    <span>Opacity</span>
                    <input
                      type="range"
                      min={0.1}
                      max={1}
                      step={0.05}
                      value={overlayOpacity}
                      onChange={(e) => setOverlayOpacity(Number(e.target.value))}
                      className="w-16 accent-clinical-cyan"
                    />
                  </label>
                </div>
              </div>
            </div>
          </Card>
          {/* Baseline vs. Cavity Comparison Panel (Phase F) */}
          {showBaselineCompare && baselineSnap && currentFrame && (
            <Card
              title="Baseline vs. Comparison View"
              subtitle="Side-by-side comparison of pinned baseline image and current frame"
              actions={
                <Button size="sm" variant="ghost" onClick={() => setShowBaselineCompare(false)}>
                  Close
                </Button>
              }
            >
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="rounded border border-clinical-border bg-black/80 p-2.5">
                  <div className="mb-1 flex justify-between font-mono text-[11px] text-clinical-cyan">
                    <span>BASELINE: {baselineSnap.file_name}</span>
                    <span>
                      {baselineSnap.expert_pixel_area
                        ? `${baselineSnap.expert_pixel_area.toLocaleString()} px²`
                        : "—"}
                    </span>
                  </div>
                  <div className="relative flex h-52 items-center justify-center bg-black">
                    <img
                      src={`data:image/png;base64,${baselineSnap.original_png_base64}`}
                      alt="Baseline"
                      className="max-h-52 object-contain"
                    />
                    {baselineSnap.expert_mask_png_base64 && (
                      <img
                        src={`data:image/png;base64,${baselineSnap.expert_mask_png_base64}`}
                        alt="Baseline mask"
                        style={{ opacity: 0.55 }}
                        className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                      />
                    )}
                  </div>
                </div>

                <div className="rounded border border-clinical-border bg-black/80 p-2.5">
                  <div className="mb-1 flex justify-between font-mono text-[11px] text-clinical-warning">
                    <span>COMPARISON: {currentFrame.file_name}</span>
                    <span>
                      {currentFrame.expert_annotation?.pixel_area
                        ? `${currentFrame.expert_annotation.pixel_area.toLocaleString()} px²`
                        : "—"}
                    </span>
                  </div>
                  <div className="relative flex h-52 items-center justify-center bg-black">
                    {origB64 && (
                      <img
                        src={`data:image/png;base64,${origB64}`}
                        alt="Comparison"
                        className="max-h-52 object-contain"
                      />
                    )}
                    {currentFrame.expert_annotation?.mask_png_base64 && (
                      <img
                        src={`data:image/png;base64,${currentFrame.expert_annotation.mask_png_base64}`}
                        alt="Comparison mask"
                        style={{ opacity: 0.55 }}
                        className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                      />
                    )}
                  </div>
                </div>
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
                <input
                  value={compareNotes}
                  onChange={(e) => setCompareNotes(e.target.value)}
                  placeholder="Clinician comparison notes..."
                  className="flex-1 rounded border border-clinical-borderStrong bg-clinical-bg px-2.5 py-1.5 text-clinical-text"
                />
                <Button size="sm" variant="primary" onClick={handleSaveComparison}>
                  Save Comparison to Timeline
                </Button>
              </div>
              {compareSavedNotice && (
                <div className="mt-2 text-xs text-clinical-success">{compareSavedNotice}</div>
              )}
              <div className="mt-2 rounded border border-clinical-warning/30 bg-clinical-warning/10 p-2 text-[11px] text-clinical-warning">
                Independent research frames do not necessarily belong to the same surgical operation.
                Do not infer residual cancer or successful tumour removal from image differences alone.
              </div>
            </Card>
          )}
        </div>

        {/* Right Panel: Compact Metadata, Optional AI, Clinician Annotation, 3D Link */}
        <div className="lg:col-span-3 space-y-3">
          <Card title="Acquisition & Image Analysis" subtitle={currentFrame?.dataset_name}>
            {currentFrame ? (
              <div className="space-y-1.5 text-xs">
                <div className="flex justify-between">
                  <span className="text-clinical-muted">Dimensions</span>
                  <span className="font-mono">{currentFrame.dimensions_px}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-clinical-muted">Pixel Spacing</span>
                  <span className="font-mono text-clinical-warning">
                    {currentFrame.pixel_spacing_status}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-clinical-muted">Probe / System</span>
                  <span className="font-mono text-[11px]">
                    {currentFrame.acquisition_metadata?.manufacturer ?? "—"} (
                    {currentFrame.acquisition_metadata?.probe_type ?? "—"})
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-clinical-muted">Frequency</span>
                  <span className="font-mono">
                    {currentFrame.acquisition_metadata?.frequency_range ?? "—"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-clinical-muted">Image Quality</span>
                  <Badge
                    tone={
                      currentFrame.quality?.image_quality === "acceptable" ? "success" : "warning"
                    }
                  >
                    {currentFrame.quality?.image_quality ?? "unassessed"}
                  </Badge>
                </div>
                <div className="flex justify-between">
                  <span className="text-clinical-muted">Expert Mask Area</span>
                  <span className="font-mono text-emerald-400">
                    {currentFrame.expert_annotation?.pixel_area
                      ? `${currentFrame.expert_annotation.pixel_area.toLocaleString()} px²`
                      : "Unavailable"}
                  </span>
                </div>
                <div className="rounded border border-clinical-border bg-clinical-panel p-2 text-[11px] text-clinical-muted">
                  Physical area, depth &amp; 3D volume are unavailable from uncalibrated 2D frames.
                </div>
              </div>
            ) : (
              <p className="text-xs text-clinical-muted">Awaiting frame metadata...</p>
            )}
          </Card>

          <Card title="Optional AI Status" subtitle="No pretrained BraTioUS weights bundled">
            <div className="space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-clinical-muted">AI State</span>
                <Badge tone="warning">
                  {currentFrame?.ai_trained_weights_available
                    ? "Weights Loaded"
                    : "Unavailable (No Weights)"}
                </Badge>
              </div>
              <label className="flex cursor-pointer items-center justify-between rounded border border-clinical-border bg-clinical-panel px-2.5 py-1.5">
                <span className="text-[11px]">Test Untrained 2D U-Net Demo</span>
                <input
                  type="checkbox"
                  checked={runAi}
                  onChange={(e) => {
                    setRunAi(e.target.checked);
                    sendAction({ action: "set_run_ai", run_ai: e.target.checked });
                  }}
                  className="accent-clinical-cyan"
                />
              </label>
            </div>
          </Card>

          <Card title="Clinician Annotation & Review" subtitle="Saves edits separately">
            <div className="space-y-2 text-xs">
              <div className="flex flex-wrap gap-1">
                <Button
                  size="sm"
                  variant={annotateMode === "brush" ? "primary" : "secondary"}
                  onClick={() => setAnnotateMode((m) => (m === "brush" ? "off" : "brush"))}
                >
                  <Pencil className="h-3.5 w-3.5" />
                  Brush
                </Button>
                <Button
                  size="sm"
                  variant={annotateMode === "eraser" ? "primary" : "secondary"}
                  onClick={() => setAnnotateMode((m) => (m === "eraser" ? "off" : "eraser"))}
                >
                  <Eraser className="h-3.5 w-3.5" />
                  Eraser
                </Button>
                <Button size="sm" variant="ghost" disabled={!canUndo} onClick={handleUndo}>
                  <Undo2 className="h-3.5 w-3.5" />
                </Button>
                <Button size="sm" variant="ghost" disabled={!canRedo} onClick={handleRedo}>
                  <Redo2 className="h-3.5 w-3.5" />
                </Button>
              </div>
              {annotateMode !== "off" && (
                <div className="flex items-center gap-2">
                  <span className="text-[11px] text-clinical-muted">Size {brushSize}px</span>
                  <input
                    type="range"
                    min={2}
                    max={24}
                    value={brushSize}
                    onChange={(e) => setBrushSize(Number(e.target.value))}
                    className="flex-1 accent-clinical-cyan"
                  />
                  <Button size="sm" variant="ghost" onClick={clearAnnotationCanvas}>
                    Clear
                  </Button>
                </div>
              )}
              <input
                value={reviewerName}
                onChange={(e) => setReviewerName(e.target.value)}
                placeholder="Clinician name"
                className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-2 py-1 text-xs"
              />
              <input
                value={reviewNotes}
                onChange={(e) => setReviewNotes(e.target.value)}
                placeholder="Annotation / review notes..."
                className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-2 py-1 text-xs"
              />
              <div className="flex flex-wrap gap-1.5">
                <Button size="sm" variant="primary" onClick={() => submitClinicianAction("edit")}>
                  Save Edit
                </Button>
                <Button size="sm" variant="success" onClick={() => submitClinicianAction("accept")}>
                  Accept
                </Button>
                <Button size="sm" variant="danger" onClick={() => submitClinicianAction("reject")}>
                  Reject
                </Button>
              </div>
              {savedNotice && <div className="text-[11px] text-clinical-success">{savedNotice}</div>}
            </div>
          </Card>

          <Card title="3D Brain Twin & MRI Link" subtitle={`Probe: ${adapters?.active_adapter}`}>
            <div className="space-y-2 text-xs">
              <div>
                <label className="mb-1 block text-[11px] text-clinical-muted">
                  Preoperative Case Context
                </label>
                <select
                  value={selectedPreopCaseId ?? ""}
                  onChange={(e) => setSelectedPreopCaseId(Number(e.target.value))}
                  className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-2 py-1 text-xs text-clinical-text"
                >
                  {preopCases.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.case_code} — {c.display_name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex justify-between">
                <span className="text-clinical-muted">Registration</span>
                <Badge tone="warning">Unavailable (Brain Shift / No Pose)</Badge>
              </div>
              <div className="flex flex-col gap-1.5">
                {selectedPreopCaseId && (
                  <Link to={`/cases/${selectedPreopCaseId}`}>
                    <Button size="sm" variant="secondary" className="w-full justify-start">
                      <Box className="h-3.5 w-3.5" />
                      Open Preop Case
                    </Button>
                  </Link>
                )}
                <Link to="/brain-twin">
                  <Button size="sm" variant="secondary" className="w-full justify-start">
                    <Box className="h-3.5 w-3.5" />
                    Open 3D Brain Twin
                  </Button>
                </Link>
                <Link to="/comparison">
                  <Button size="sm" variant="secondary" className="w-full justify-start">
                    <GitCompare className="h-3.5 w-3.5" />
                    MRI–iUS Comparison
                  </Button>
                </Link>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
};
