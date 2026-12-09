import React, { useEffect, useRef, useState } from "react";
import {
  Pause,
  Play,
  RefreshCw,
  SkipBack,
  SkipForward,
  Square,
} from "lucide-react";
import { api } from "../services/api";
import type { UltrasoundAdaptersResponse } from "../types/api";
import { Badge, Button, Card, StatusIndicator } from "../components/ui";

interface WsFramePayload {
  type: "frame_update";
  frame_id: string;
  sequence_id: string;
  frame_index: number;
  total_frames: number;
  timestamp_iso: string;
  source_label: string;
  is_synthetic: boolean;
  is_simulated: boolean;
  is_ordered_demo_sequence: boolean;
  processing_status: string;
  model_name?: string;
  model_version?: string;
  inference_type?: string;
  is_trained?: boolean;
  processing_time_ms: number;
  suspected_region_detected?: boolean;
  quality?: {
    image_quality: string;
    quality_flags: string[];
  };
  uncertainty?: {
    foreground_predictive_std: number;
    uncertain_prediction: boolean;
    uncertainty_note: string;
  };
  prediction_status: string;
  original_png_base64?: string;
  mask_png_base64?: string;
  contour_png_base64?: string;
}

interface SequenceMeta {
  sequence_id: string;
  label: string;
  frame_count: number;
  note: string;
}

export const IntraoperativePage: React.FC = () => {
  const [wsStatus, setWsStatus] = useState<"connecting" | "connected" | "disconnected">("connecting");
  const [wsError, setWsError] = useState<string | null>(null);
  const [adapters, setAdapters] = useState<UltrasoundAdaptersResponse | null>(null);
  const [sequences, setSequences] = useState<SequenceMeta[]>([]);
  const [selectedSeq, setSelectedSeq] = useState("TT-001-DEMO-SEQ");

  const [currentFrame, setCurrentFrame] = useState<WsFramePayload | null>(null);
  const [originalCache, setOriginalCache] = useState<Record<number, string>>({});
  const [playing, setPlaying] = useState(false);
  const [paused, setPaused] = useState(false);
  const [speed, setSpeed] = useState(1.0);
  const [runAi, setRunAi] = useState(true);
  const [showOverlay, setShowOverlay] = useState(true);
  const [showContour, setShowContour] = useState(true);
  const [overlayOpacity, setOverlayOpacity] = useState(0.65);

  const wsRef = useRef<WebSocket | null>(null);

  const connectWs = () => {
    if (wsRef.current) {
      wsRef.current.close();
    }
    setWsStatus("connecting");
    setWsError(null);
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${proto}//${window.location.host}/api/ws/ultrasound`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setWsStatus("connected");
      setWsError(null);
    };

    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.type === "status") {
        setSequences(msg.sequences ?? []);
      } else if (msg.type === "playback_state") {
        setPlaying(Boolean(msg.playing));
        setPaused(Boolean(msg.paused));
        setSpeed(Number(msg.speed ?? 1.0));
        setRunAi(Boolean(msg.run_ai));
      } else if (msg.type === "frame_update") {
        const frame = msg as WsFramePayload;
        if (frame.original_png_base64) {
          setOriginalCache((prev) => ({
            ...prev,
            [frame.frame_index]: frame.original_png_base64!,
          }));
        }
        setCurrentFrame(frame);
      } else if (msg.type === "error") {
        setWsError(msg.message ?? "Frame processing error.");
      }
    };

    ws.onerror = () => {
      setWsError("WebSocket connection error.");
    };

    ws.onclose = () => {
      setWsStatus("disconnected");
      setPlaying(false);
    };
  };

  useEffect(() => {
    api.getUltrasoundAdapters().then(setAdapters).catch(() => {});
    connectWs();
    return () => {
      wsRef.current?.close();
    };
  }, []);

  const sendAction = (payload: Record<string, unknown>) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
    }
  };

  const origB64 = currentFrame
    ? currentFrame.original_png_base64 ?? originalCache[currentFrame.frame_index]
    : undefined;
  const progressPct =
    currentFrame && currentFrame.total_frames > 0
      ? Math.round(((currentFrame.frame_index + 1) / currentFrame.total_frames) * 100)
      : 0;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-clinical-warning/40 bg-clinical-warning/10 px-4 py-2.5 text-xs">
        <div className="flex items-center gap-2.5">
          <Badge tone="warning">Simulated Input</Badge>
          <span className="text-clinical-text">
            Active Adapter: <strong className="font-mono">SimulatedInputAdapter</strong> — Ordered
            demonstration sequence from independent frames (no physical probe connected).
          </span>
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
            label={`WebSocket: ${wsStatus}`}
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
        <div className="rounded border border-clinical-danger/40 bg-clinical-danger/10 px-4 py-2 text-xs text-clinical-danger">
          {wsError}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-4">
          <Card
            title="Intraoperative Ultrasound Stream & AI Overlay"
            subtitle={
              currentFrame
                ? `Frame ${currentFrame.frame_index + 1} / ${currentFrame.total_frames} • ID: ${currentFrame.frame_id}`
                : "Awaiting frame stream..."
            }
            actions={
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Select Sequence"
                  value={selectedSeq}
                  onChange={(e) => {
                    setSelectedSeq(e.target.value);
                    sendAction({ action: "select_sequence", sequence_id: e.target.value });
                  }}
                  className="rounded border border-clinical-borderStrong bg-clinical-bg px-2.5 py-1 text-xs text-clinical-text"
                >
                  {sequences.map((s) => (
                    <option key={s.sequence_id} value={s.sequence_id}>
                      {s.label}
                    </option>
                  ))}
                </select>
                {currentFrame && (
                  <Badge tone="warning">Prediction: {currentFrame.prediction_status}</Badge>
                )}
              </div>
            }
          >
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="flex flex-col items-center rounded border border-clinical-border bg-black/80 p-3">
                <div className="mb-2 font-mono text-[11px] uppercase tracking-wider text-clinical-muted">
                  Original Ultrasound
                </div>
                <div className="flex h-64 w-64 items-center justify-center overflow-hidden rounded border border-clinical-border bg-black">
                  {origB64 ? (
                    <img
                      src={`data:image/png;base64,${origB64}`}
                      alt="Original ultrasound"
                      className="h-full w-full object-contain"
                    />
                  ) : (
                    <span className="text-xs text-clinical-muted">Waiting for frame...</span>
                  )}
                </div>
              </div>

              <div className="flex flex-col items-center rounded border border-clinical-border bg-black/80 p-3">
                <div className="mb-2 font-mono text-[11px] uppercase tracking-wider text-clinical-cyan">
                  AI Overlay Display
                </div>
                <div className="relative flex h-64 w-64 items-center justify-center overflow-hidden rounded border border-clinical-border bg-black">
                  {origB64 ? (
                    <>
                      <img
                        src={`data:image/png;base64,${origB64}`}
                        alt="Ultrasound base"
                        className="h-full w-full object-contain"
                      />
                      {showOverlay && currentFrame?.mask_png_base64 && (
                        <img
                          src={`data:image/png;base64,${currentFrame.mask_png_base64}`}
                          alt="AI mask"
                          style={{ opacity: overlayOpacity }}
                          className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                        />
                      )}
                      {showOverlay && showContour && currentFrame?.contour_png_base64 && (
                        <img
                          src={`data:image/png;base64,${currentFrame.contour_png_base64}`}
                          alt="AI boundary contour"
                          className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                        />
                      )}
                    </>
                  ) : (
                    <span className="text-xs text-clinical-muted">Waiting for frame...</span>
                  )}
                </div>
              </div>
            </div>

            <div className="mt-4 space-y-3">
              <div className="h-1.5 w-full overflow-hidden rounded bg-clinical-panel">
                <div
                  className="h-full bg-clinical-cyan transition-all"
                  style={{ width: `${progressPct}%` }}
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    size="sm"
                    variant="primary"
                    disabled={playing && !paused}
                    onClick={() => sendAction({ action: paused ? "resume" : "start", speed, run_ai: runAi })}
                  >
                    <Play className="h-3.5 w-3.5" />
                    {paused ? "Resume" : "Start"}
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
                  <Button
                    size="sm"
                    variant="danger"
                    onClick={() => sendAction({ action: "stop" })}
                  >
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
                </div>

                <div className="flex flex-wrap items-center gap-3 text-xs">
                  <label className="flex items-center gap-1.5 text-clinical-muted">
                    <span>Speed:</span>
                    <select
                      value={speed}
                      onChange={(e) => {
                        const s = Number(e.target.value);
                        setSpeed(s);
                        sendAction({ action: "set_speed", speed: s });
                      }}
                      className="rounded border border-clinical-borderStrong bg-clinical-bg px-2 py-1 font-mono text-clinical-text"
                    >
                      <option value={0.5}>0.5x</option>
                      <option value={1}>1.0x</option>
                      <option value={2}>2.0x</option>
                    </select>
                  </label>
                  <label className="flex items-center gap-1.5 text-clinical-muted">
                    <input
                      type="checkbox"
                      checked={runAi}
                      onChange={(e) => {
                        setRunAi(e.target.checked);
                        sendAction({ action: "set_run_ai", run_ai: e.target.checked });
                      }}
                      className="accent-clinical-cyan"
                    />
                    <span>Run 2D AI</span>
                  </label>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-clinical-border bg-clinical-panel px-3 py-2 text-xs">
                <Button
                  size="sm"
                  variant={showOverlay ? "primary" : "secondary"}
                  onClick={() => setShowOverlay((v) => !v)}
                >
                  {showOverlay ? "Overlay: ON" : "Overlay: OFF"}
                </Button>
                <label className="flex items-center gap-1.5 text-clinical-muted">
                  <input
                    type="checkbox"
                    checked={showContour}
                    onChange={(e) => setShowContour(e.target.checked)}
                    className="accent-clinical-cyan"
                  />
                  <span>Boundary Contour</span>
                </label>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[11px] text-clinical-muted">
                    Opacity {Math.round(overlayOpacity * 100)}%
                  </span>
                  <input
                    type="range"
                    min={0.1}
                    max={1}
                    step={0.05}
                    value={overlayOpacity}
                    onChange={(e) => setOverlayOpacity(Number(e.target.value))}
                    className="w-24 accent-clinical-cyan"
                  />
                </div>
              </div>
            </div>
          </Card>
        </div>

        <div className="space-y-4">
          <Card title="Frame Telemetry & AI Status" subtitle="Real-time WebSocket stream metadata">
            {currentFrame ? (
              <div className="space-y-2 text-xs">
                <div className="flex justify-between">
                  <span className="text-clinical-muted">Processing Status</span>
                  <Badge tone="cyan">{currentFrame.processing_status}</Badge>
                </div>
                <div className="flex justify-between">
                  <span className="text-clinical-muted">Inference Duration</span>
                  <span className="font-mono">{currentFrame.processing_time_ms} ms</span>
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
                  <span className="text-clinical-muted">Prediction Status</span>
                  <Badge tone="warning">{currentFrame.prediction_status}</Badge>
                </div>
                <div className="flex justify-between">
                  <span className="text-clinical-muted">Inference Mode</span>
                  <span className="font-mono text-clinical-muted">
                    {currentFrame.inference_type ?? "none"}
                  </span>
                </div>
                <div className="pt-1 font-mono text-[11px] text-clinical-subtle">
                  Timestamp: {new Date(currentFrame.timestamp_iso).toLocaleTimeString()}
                </div>
              </div>
            ) : (
              <p className="text-xs text-clinical-muted">Waiting for WebSocket telemetry...</p>
            )}
          </Card>

          <Card title="Input Adapter Registry" subtitle="Hardware-independent architecture">
            <div className="space-y-2 text-xs">
              {adapters?.adapters.map((ad) => (
                <div
                  key={ad.name}
                  className="rounded border border-clinical-border bg-clinical-panel p-2.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-clinical-text">{ad.name}</span>
                    <Badge tone="neutral">{ad.status}</Badge>
                  </div>
                  <p className="mt-1 text-[11px] text-clinical-muted">{ad.description}</p>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
};
