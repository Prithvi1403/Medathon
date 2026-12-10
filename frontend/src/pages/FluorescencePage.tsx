import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Aperture,
  Check,
  ChevronLeft,
  ChevronRight,
  Crosshair,
  HelpCircle,
  Pause,
  Play,
  Repeat,
  RotateCcw,
  Upload,
  X,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { Badge, Button, Card } from "../components/ui";
import { api } from "../services/api";

type AgentId = "5-ALA" | "FLUORESCEIN" | "ICG";
type ViewMode = "side-by-side" | "overlay" | "white-light" | "fluorescence";
type RoiTarget = "signal" | "background";
type ReviewDecision = "accepted" | "rejected" | "uncertain";

interface AgentProfile {
  id: AgentId;
  name: string;
  shortName: string;
  purpose: string;
  mechanism: string;
  visualAppearance: string;
  badgeTone: "danger" | "warning" | "cyan";
  accentBorder: string;
  safetyCaveat: string;
}

interface NormalizedRoi {
  x: number;
  y: number;
  w: number;
  h: number;
}

interface RoiReviewEntry {
  id: string;
  agent: AgentId;
  frameIndex: number;
  decision: ReviewDecision;
  signalMean: number | null;
  sbr: number | null;
  timestampIso: string;
}

const AGENT_PROFILES: Record<AgentId, AgentProfile> = {
  "5-ALA": {
    id: "5-ALA",
    name: "5-ALA / Protoporphyrin IX (PpIX)",
    shortName: "5-ALA / PpIX",
    purpose: "Visualisation of tumour-associated fluorescence, particularly in high-grade glioma surgery.",
    mechanism:
      "5-ALA is a metabolic precursor leading to intracellular accumulation of fluorescent PpIX under blue-violet excitation illumination.",
    visualAppearance: "Pink/red fluorescence under blue-violet excitation filtering.",
    badgeTone: "danger",
    accentBorder: "border-rose-500/40",
    safetyCaveat:
      "Absence of fluorescence does NOT prove absence of tumour cells. Do not interpret non-fluorescent regions as confirmed healthy tissue.",
  },
  FLUORESCEIN: {
    id: "FLUORESCEIN",
    name: "Sodium Fluorescein (FNa)",
    shortName: "Sodium Fluorescein",
    purpose: "Visualisation of regions associated with blood-brain barrier (BBB) disruption.",
    mechanism:
      "Intravascular fluorophore accumulating in extracellular spaces where the blood-brain barrier is compromised.",
    visualAppearance: "Green/yellow fluorescence under dedicated excitation/emission filtering.",
    badgeTone: "warning",
    accentBorder: "border-amber-400/40",
    safetyCaveat:
      "Sodium fluorescein is NOT a tumour-cell-specific molecular marker; it can accumulate in non-tumour regions with BBB disruption or surgical trauma.",
  },
  ICG: {
    id: "ICG",
    name: "Indocyanine Green (ICG)",
    shortName: "ICG (NIR)",
    purpose: "Near-infrared (NIR) vascular angiography and cerebral perfusion imaging.",
    mechanism:
      "Plasma-protein-bound NIR fluorophore used to inspect arterial/venous patency and perfusion dynamics over time.",
    visualAppearance: "Near-infrared grayscale/pseudocolour vascular fluorescence channel.",
    badgeTone: "cyan",
    accentBorder: "border-clinical-cyan/40",
    safetyCaveat:
      "Standard ICG vascular fluorescence reflects blood flow/perfusion and is NOT proof of tumour-cell detection.",
  },
};

interface MediaSource {
  url: string;
  kind: "image" | "video";
  fileName: string;
}

function formatTimecode(sec: number): string {
  if (!Number.isFinite(sec) || sec < 0) return "00:00.0";
  const mins = Math.floor(sec / 60);
  const rem = sec % 60;
  return `${String(mins).padStart(2, "0")}:${rem.toFixed(1).padStart(4, "0")}`;
}

export const FluorescencePage: React.FC = () => {
  const [selectedAgent, setSelectedAgent] = useState<AgentId>("5-ALA");
  const [viewMode, setViewMode] = useState<ViewMode>("side-by-side");

  // Media sources (uploaded still image or recorded surgical video)
  const [wlMedia, setWlMedia] = useState<MediaSource | null>(null);
  const [flMedia, setFlMedia] = useState<MediaSource | null>(null);

  // Viewer adjustments
  const [zoom, setZoom] = useState(1.0);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const panningRef = useRef(false);
  const panStartRef = useRef({ x: 0, y: 0 });

  const [wlBrightness, setWlBrightness] = useState(100);
  const [wlContrast, setWlContrast] = useState(100);
  const [flContrast, setFlContrast] = useState(110);
  const [flMinRange, setFlMinRange] = useState(0);
  const [flMaxRange, setFlMaxRange] = useState(255);
  const [overlayOpacity, setOverlayOpacity] = useState(0.65);

  // ROI selection & measurement
  const [roiMode, setRoiMode] = useState<RoiTarget | null>(null);
  const [signalRoi, setSignalRoi] = useState<NormalizedRoi | null>(null);
  const [bgRoi, setBgRoi] = useState<NormalizedRoi | null>(null);
  const [drawingOrigin, setDrawingOrigin] = useState<{ x: number; y: number } | null>(null);
  const [signalStats, setSignalStats] = useState<{ mean: number; max: number; pixels: number } | null>(null);
  const [bgStats, setBgStats] = useState<{ mean: number; pixels: number } | null>(null);

  // Playback / timeline state
  const [isPlaying, setIsPlaying] = useState(false);
  const [playbackSpeed, setPlaybackSpeed] = useState(1.0);
  const [loopPlayback, setLoopPlayback] = useState(true);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [fps] = useState(30);

  // Human review log & backend analysis overlay
  const [reviews, setReviews] = useState<RoiReviewEntry[]>([]);
  const [analysisOverlayB64, setAnalysisOverlayB64] = useState<string | null>(null);
  const [analysisLatencyMs, setAnalysisLatencyMs] = useState<number | null>(null);
  const [analyzingBackend, setAnalyzingBackend] = useState(false);

  // Preloaded Synthetic Demo Case (TT-FGS-001)
  const [demoMode, setDemoMode] = useState(true);
  const [demoFrameIdx, setDemoFrameIdx] = useState(0);
  const [demoTotalFrames, setDemoTotalFrames] = useState(24);
  const [demoFps, setDemoFps] = useState(6);
  const [demoTimestamp, setDemoTimestamp] = useState(0);
  const [demoBanner, setDemoBanner] = useState("SYNTHETIC DEMONSTRATION — NOT REAL PATIENT DATA");
  const [demoHistologyWarning, setDemoHistologyWarning] = useState(
    "Fluorescence signal is not equivalent to histopathological confirmation."
  );
  const [demoWlB64, setDemoWlB64] = useState<string | null>(null);
  const [demoFlB64, setDemoFlB64] = useState<string | null>(null);
  const [demoLoading, setDemoLoading] = useState(false);

  const loadDemoCase = () => {
    setDemoMode(true);
    setWlMedia(null);
    setFlMedia(null);
    setDemoFrameIdx(0);
    setIsPlaying(false);
  };

  useEffect(() => {
    if (!demoMode) return;
    let mounted = true;
    setDemoLoading(true);
    api
      .getFluorescenceDemoFrame(demoFrameIdx, selectedAgent)
      .then((res) => {
        if (!mounted) return;
        setDemoTotalFrames(res.total_frames);
        setDemoFps(res.fps);
        setDemoTimestamp(res.timestamp_sec);
        setDemoBanner(res.banner);
        setDemoHistologyWarning(res.histology_warning);
        setDemoWlB64(res.white_light_png_base64);
        setDemoFlB64(res.fluorescence_png_base64);
        setAnalysisOverlayB64(res.overlay_png_base64);
        setAnalysisLatencyMs(res.processing_ms);
        setSignalRoi(res.signal_roi);
        setBgRoi(res.background_roi);
        setSignalStats(
          res.signal_roi_stats
            ? {
                mean: res.signal_roi_stats.mean_intensity,
                max: res.signal_roi_stats.max_intensity,
                pixels: res.signal_roi_stats.pixel_count,
              }
            : null
        );
        setBgStats(
          res.background_roi_stats
            ? {
                mean: res.background_roi_stats.mean_intensity,
                pixels: res.background_roi_stats.pixel_count,
              }
            : null
        );
      })
      .catch(() => {})
      .finally(() => {
        if (mounted) setDemoLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [demoMode, demoFrameIdx, selectedAgent]);

  // Demo sequence playback timer
  useEffect(() => {
    if (!demoMode || !isPlaying) return;
    const intervalMs = Math.max(80, Math.round(1000 / (demoFps * playbackSpeed)));
    const timer = window.setInterval(() => {
      setDemoFrameIdx((prev) => {
        if (prev + 1 >= demoTotalFrames) {
          if (!loopPlayback) {
            setIsPlaying(false);
            return prev;
          }
          return 0;
        }
        return prev + 1;
      });
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [demoMode, isPlaying, demoFps, playbackSpeed, demoTotalFrames, loopPlayback]);

  useEffect(() => {
    api
      .listFluorescenceReviews()
      .then((rows) => {
        setReviews(
          rows.map((r) => ({
            id: r.id,
            agent: (r.agent_id as AgentId) || "5-ALA",
            frameIndex: r.frame_index,
            decision: r.decision,
            signalMean: r.signal_mean,
            sbr: r.sbr,
            timestampIso: r.timestamp_iso,
          }))
        );
      })
      .catch(() => {});
  }, []);

  const wlVideoRef = useRef<HTMLVideoElement | null>(null);
  const flVideoRef = useRef<HTMLVideoElement | null>(null);
  const flCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const flImgRef = useRef<HTMLImageElement | null>(null);

  const agent = AGENT_PROFILES[selectedAgent];

  // Clean up object URLs on unmount/replace
  useEffect(() => {
    return () => {
      if (wlMedia) URL.revokeObjectURL(wlMedia.url);
    };
  }, [wlMedia]);

  useEffect(() => {
    return () => {
      if (flMedia) URL.revokeObjectURL(flMedia.url);
    };
  }, [flMedia]);

  const handleUpload = (target: "wl" | "fl", file: File | undefined) => {
    if (!file) return;
    const isVideo = file.type.startsWith("video/") || /\.(mp4|webm|mov|avi)$/i.test(file.name);
    const url = URL.createObjectURL(file);
    const source: MediaSource = {
      url,
      kind: isVideo ? "video" : "image",
      fileName: file.name,
    };
    setDemoMode(false);
    setIsPlaying(false);
    setCurrentTime(0);
    if (target === "wl") {
      setWlMedia(source);
    } else {
      setFlMedia(source);
      setSignalRoi(null);
      setBgRoi(null);
      setSignalStats(null);
      setBgStats(null);
    }
  };

  // Synchronize video playback speed & play/pause
  useEffect(() => {
    [wlVideoRef.current, flVideoRef.current].forEach((vid) => {
      if (!vid) return;
      vid.playbackRate = playbackSpeed;
      vid.loop = loopPlayback;
      if (isPlaying) {
        void vid.play().catch(() => setIsPlaying(false));
      } else {
        vid.pause();
      }
    });
  }, [isPlaying, playbackSpeed, loopPlayback, wlMedia, flMedia]);

  const seekToTime = (t: number) => {
    const clamped = Math.max(0, Math.min(t, duration || 0));
    setCurrentTime(clamped);
    [wlVideoRef.current, flVideoRef.current].forEach((vid) => {
      if (vid && Number.isFinite(vid.duration)) {
        vid.currentTime = clamped;
      }
    });
  };

  const stepFrame = (delta: number) => {
    setIsPlaying(false);
    seekToTime(currentTime + delta / fps);
  };

  // Compute real pixel intensity statistics inside drawn ROIs from the fluorescence element
  const recomputeRoiStats = () => {
    const canvas = flCanvasRef.current;
    if (!canvas || !flMedia) {
      setSignalStats(null);
      setBgStats(null);
      return;
    }
    const sourceEl: HTMLImageElement | HTMLVideoElement | null =
      flMedia.kind === "video" ? flVideoRef.current : flImgRef.current;
    if (!sourceEl) return;

    const w =
      sourceEl instanceof HTMLVideoElement ? sourceEl.videoWidth : sourceEl.naturalWidth;
    const h =
      sourceEl instanceof HTMLVideoElement ? sourceEl.videoHeight : sourceEl.naturalHeight;
    if (!w || !h) return;

    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    if (!ctx) return;
    ctx.drawImage(sourceEl, 0, 0, w, h);

    const sampleRoi = (roi: NormalizedRoi | null) => {
      if (!roi || roi.w <= 0.005 || roi.h <= 0.005) return null;
      const rx = Math.max(0, Math.floor(roi.x * w));
      const ry = Math.max(0, Math.floor(roi.y * h));
      const rw = Math.max(1, Math.min(w - rx, Math.floor(roi.w * w)));
      const rh = Math.max(1, Math.min(h - ry, Math.floor(roi.h * h)));
      const data = ctx.getImageData(rx, ry, rw, rh).data;
      let sum = 0;
      let max = 0;
      const count = rw * rh;
      for (let i = 0; i < data.length; i += 4) {
        const lum = 0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2];
        sum += lum;
        if (lum > max) max = lum;
      }
      return { mean: sum / count, max, pixels: count };
    };

    setSignalStats(sampleRoi(signalRoi));
    const bg = sampleRoi(bgRoi);
    setBgStats(bg ? { mean: bg.mean, pixels: bg.pixels } : null);
  };

  useEffect(() => {
    recomputeRoiStats();
  }, [signalRoi, bgRoi, currentTime, flMedia]);

  const sbrValue = useMemo(() => {
    if (!signalStats || !bgStats || bgStats.mean < 0.5) return null;
    return signalStats.mean / bgStats.mean;
  }, [signalStats, bgStats]);

  const currentFrameNumber = Math.max(1, Math.round(currentTime * fps) + 1);
  const totalFrames = duration > 0 ? Math.max(1, Math.round(duration * fps)) : flMedia ? 1 : 0;

  const handleRoiMouseDown = (e: React.MouseEvent<HTMLDivElement>) => {
    if (roiMode) {
      const rect = e.currentTarget.getBoundingClientRect();
      const nx = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      const ny = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
      setDrawingOrigin({ x: nx, y: ny });
      return;
    }
    panningRef.current = true;
    panStartRef.current = { x: e.clientX - pan.x, y: e.clientY - pan.y };
  };

  const handleRoiMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (drawingOrigin && roiMode) {
      const rect = e.currentTarget.getBoundingClientRect();
      const nx = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      const ny = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
      const roi: NormalizedRoi = {
        x: Math.min(drawingOrigin.x, nx),
        y: Math.min(drawingOrigin.y, ny),
        w: Math.abs(nx - drawingOrigin.x),
        h: Math.abs(ny - drawingOrigin.y),
      };
      if (roiMode === "signal") setSignalRoi(roi);
      else setBgRoi(roi);
      return;
    }
    if (panningRef.current) {
      setPan({ x: e.clientX - panStartRef.current.x, y: e.clientY - panStartRef.current.y });
    }
  };

  const handleRoiMouseUp = () => {
    if (drawingOrigin) {
      setDrawingOrigin(null);
      setRoiMode(null);
    }
    panningRef.current = false;
  };

  const handleReviewDecision = async (decision: ReviewDecision) => {
    if (!demoMode && !flMedia) return;
    const activeFrameNum = demoMode ? demoFrameIdx + 1 : currentFrameNumber;
    const sigMean = signalStats ? Number(signalStats.mean.toFixed(1)) : null;
    const sbrRounded = sbrValue !== null ? Number(sbrValue.toFixed(2)) : null;
    try {
      const saved = await api.saveFluorescenceReview({
        agent_id: selectedAgent,
        frame_index: activeFrameNum,
        decision,
        signal_mean: sigMean,
        sbr: sbrRounded,
        notes: demoMode ? "TT-FGS-001 Synthetic Demonstration Review" : "",
      });
      setReviews((prev) => [
        {
          id: saved.id,
          agent: selectedAgent,
          frameIndex: saved.frame_index,
          decision: saved.decision,
          signalMean: saved.signal_mean,
          sbr: saved.sbr,
          timestampIso: saved.timestamp_iso,
        },
        ...prev,
      ]);
    } catch {
      setReviews((prev) => [
        {
          id: `${Date.now()}`,
          agent: selectedAgent,
          frameIndex: activeFrameNum,
          decision,
          signalMean: sigMean,
          sbr: sbrRounded,
          timestampIso: new Date().toISOString(),
        },
        ...prev,
      ]);
    }
  };

  const handleAnalyzeCurrentFrame = async () => {
    const canvas = flCanvasRef.current;
    if (!canvas || !flMedia) return;
    recomputeRoiStats();
    setAnalyzingBackend(true);
    try {
      const blob = await new Promise<Blob | null>((resolve) =>
        canvas.toBlob((b) => resolve(b), "image/png")
      );
      if (!blob) return;
      const res = await api.analyzeFluorescenceFrame(
        blob,
        selectedAgent,
        currentFrameNumber,
        signalRoi,
        bgRoi
      );
      setAnalysisOverlayB64(res.overlay_png_base64);
      setAnalysisLatencyMs(res.processing_ms);
    } catch {
      // keep existing UI responsive
    } finally {
      setAnalyzingBackend(false);
    }
  };

  const flBrightnessPct = Math.max(
    40,
    Math.min(180, Math.round(100 + (127.5 - (flMinRange + flMaxRange) / 2) * 0.4))
  );
  const flRangeContrastPct = Math.max(
    50,
    Math.min(250, Math.round((flContrast * 255) / Math.max(30, flMaxRange - flMinRange)))
  );

  const renderRoiBoxes = () => (
    <>
      {signalRoi && (
        <div
          className="pointer-events-none absolute border-2 border-emerald-400 bg-emerald-400/10"
          style={{
            left: `${signalRoi.x * 100}%`,
            top: `${signalRoi.y * 100}%`,
            width: `${signalRoi.w * 100}%`,
            height: `${signalRoi.h * 100}%`,
          }}
        >
          <span className="bg-emerald-500/90 px-1 font-mono text-[9px] font-semibold text-black">
            SIGNAL ROI
          </span>
        </div>
      )}
      {bgRoi && (
        <div
          className="pointer-events-none absolute border-2 border-dashed border-sky-400 bg-sky-400/10"
          style={{
            left: `${bgRoi.x * 100}%`,
            top: `${bgRoi.y * 100}%`,
            width: `${bgRoi.w * 100}%`,
            height: `${bgRoi.h * 100}%`,
          }}
        >
          <span className="bg-sky-500/90 px-1 font-mono text-[9px] font-semibold text-black">
            BG ROI
          </span>
        </div>
      )}
    </>
  );

  return (
    <div className="space-y-3">
      {/* Header & Research Safety Banner */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-clinical-border bg-clinical-panel px-4 py-2.5">
        <div className="flex items-center gap-2.5">
          <Aperture className="h-5 w-5 text-clinical-cyan" />
          <div>
            <h1 className="text-base font-semibold tracking-tight text-clinical-text">
              Fluorescence-Guided Margin Analysis
            </h1>
            <p className="text-[11px] text-clinical-muted">
              Optical Fluorescence Research Workstation • Separate from Preoperative MRI &amp; 3D Brain Twin
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {demoMode && <Badge tone="warning">{demoBanner}</Badge>}
          <Button size="sm" variant={demoMode ? "primary" : "secondary"} onClick={loadDemoCase}>
            Load Demo Case (TT-FGS-001)
          </Button>
          <Badge tone={agent.badgeTone}>{agent.shortName}</Badge>
          <Badge tone="neutral">3D Registration: Unavailable (2D Optical Only)</Badge>
        </div>
      </div>

      {/* Main 3-Column Workstation */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
        {/* LEFT PANEL */}
        <div className="space-y-3 lg:col-span-3">
          <Card title="Fluorescence Agent Profile" subtitle="Select optical imaging agent">
            <div className="space-y-2">
              {(Object.keys(AGENT_PROFILES) as AgentId[]).map((id) => {
                const p = AGENT_PROFILES[id];
                const active = selectedAgent === id;
                return (
                  <button
                    key={id}
                    onClick={() => setSelectedAgent(id)}
                    className={`w-full rounded border p-2.5 text-left transition-colors ${
                      active
                        ? `${p.accentBorder} bg-clinical-elevated`
                        : "border-clinical-border bg-clinical-panel hover:border-clinical-borderStrong"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-clinical-text">{p.shortName}</span>
                      {id === "5-ALA" && <Badge tone="danger">Primary</Badge>}
                    </div>
                    <p className="mt-1 text-[11px] text-clinical-muted">{p.purpose}</p>
                  </button>
                );
              })}
            </div>

            <div className="mt-3 rounded border border-clinical-warning/40 bg-clinical-warning/10 p-2.5 text-[11px] text-clinical-text">
              <div className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-clinical-warning">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                Scientific &amp; Optical Caveat
              </div>
              <p className="mt-1 leading-relaxed text-clinical-muted">{agent.safetyCaveat}</p>
            </div>
          </Card>

          <Card title="Case & Media Input" subtitle="Upload genuine surgical images or video">
            <div className="space-y-2.5 text-xs">
              <div className="rounded border border-clinical-border bg-black/40 p-2 text-[11px] text-clinical-muted">
                <div className="font-mono text-[10px] uppercase text-clinical-cyan">
                  Data Integrity Notice
                </div>
                <p className="mt-0.5">
                  No synthetic pink/green fluorescence textures are generated. Upload a recorded
                  surgical image or MP4/WebM video (white-light and/or fluorescence channel).
                </p>
              </div>

              <label className="flex cursor-pointer items-center justify-between rounded border border-clinical-borderStrong bg-clinical-elevated px-3 py-2 hover:bg-clinical-border">
                <span className="flex items-center gap-1.5 font-medium text-clinical-text">
                  <Upload className="h-3.5 w-3.5 text-clinical-cyan" />
                  White-Light Image/Video
                </span>
                <span className="font-mono text-[10px] text-clinical-muted">
                  {wlMedia ? wlMedia.fileName.slice(0, 14) : "Optional"}
                </span>
                <input
                  type="file"
                  accept="image/*,video/*"
                  className="hidden"
                  onChange={(e) => handleUpload("wl", e.target.files?.[0])}
                />
              </label>

              <label className="flex cursor-pointer items-center justify-between rounded border border-clinical-borderStrong bg-clinical-elevated px-3 py-2 hover:bg-clinical-border">
                <span className="flex items-center gap-1.5 font-medium text-clinical-text">
                  <Upload className="h-3.5 w-3.5 text-rose-400" />
                  Fluorescence Image/Video
                </span>
                <span className="font-mono text-[10px] text-clinical-muted">
                  {flMedia ? flMedia.fileName.slice(0, 14) : "Required"}
                </span>
                <input
                  type="file"
                  accept="image/*,video/*"
                  className="hidden"
                  onChange={(e) => handleUpload("fl", e.target.files?.[0])}
                />
              </label>

              <div className="space-y-1 border-t border-clinical-border pt-2 text-[11px]">
                <div className="flex justify-between">
                  <span className="text-clinical-muted">Paired MRI Case</span>
                  <span className="font-mono text-clinical-text">Unpaired (2D Optical)</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-clinical-muted">Camera Adapter</span>
                  <span className="font-mono text-clinical-text">UploadedMediaAdapter</span>
                </div>
              </div>
            </div>
          </Card>
        </div>

        {/* CENTRAL IMAGING AREA */}
        <div className="space-y-3 lg:col-span-6">
          <Card
            title="Synchronized Optical Viewers"
            subtitle={`${agent.name} • ${viewMode.replace("-", " ").toUpperCase()}`}
            actions={
              <div className="flex flex-wrap items-center gap-1">
                {(
                  [
                    ["side-by-side", "Side-by-Side"],
                    ["overlay", "Overlay"],
                    ["white-light", "White-Light"],
                    ["fluorescence", "Fluorescence"],
                  ] as const
                ).map(([m, label]) => (
                  <Button
                    key={m}
                    size="sm"
                    variant={viewMode === m ? "primary" : "secondary"}
                    onClick={() => setViewMode(m)}
                  >
                    {label}
                  </Button>
                ))}
              </div>
            }
          >
            {/* Viewer Toolbar */}
            <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2 rounded border border-clinical-border bg-clinical-panel px-2.5 py-1.5 text-xs">
              <div className="flex items-center gap-1">
                <Button size="sm" variant="secondary" onClick={() => setZoom((z) => Math.min(4, z + 0.25))}>
                  <ZoomIn className="h-3.5 w-3.5" />
                </Button>
                <Button size="sm" variant="secondary" onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))}>
                  <ZoomOut className="h-3.5 w-3.5" />
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setZoom(1.0);
                    setPan({ x: 0, y: 0 });
                    setWlBrightness(100);
                    setWlContrast(100);
                    setFlContrast(110);
                    setFlMinRange(0);
                    setFlMaxRange(255);
                  }}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Reset
                </Button>
              </div>

              <div className="flex items-center gap-1">
                <Button
                  size="sm"
                  variant={roiMode === "signal" ? "primary" : "secondary"}
                  onClick={() => setRoiMode(roiMode === "signal" ? null : "signal")}
                  disabled={!flMedia}
                >
                  <Crosshair className="h-3.5 w-3.5" />
                  Draw Signal ROI
                </Button>
                <Button
                  size="sm"
                  variant={roiMode === "background" ? "primary" : "secondary"}
                  onClick={() => setRoiMode(roiMode === "background" ? null : "background")}
                  disabled={!flMedia}
                >
                  <Crosshair className="h-3.5 w-3.5" />
                  Draw BG ROI
                </Button>
              </div>
            </div>

            {/* Dual Viewports */}
            <div
              className={`grid gap-2.5 ${
                viewMode === "side-by-side" ? "grid-cols-1 md:grid-cols-2" : "grid-cols-1"
              }`}
            >
              {/* VIEWER 1 — WHITE-LIGHT */}
              {(viewMode === "side-by-side" || viewMode === "white-light" || viewMode === "overlay") && (
                <div className="flex flex-col rounded border border-clinical-border bg-black p-2">
                  <div className="mb-1 flex items-center justify-between font-mono text-[10px] text-clinical-muted">
                    <span>
                      {viewMode === "overlay"
                        ? "VIEWER 1+2 — WHITE-LIGHT + FLUORESCENCE OVERLAY"
                        : "VIEWER 1 — WHITE-LIGHT VIEW"}
                    </span>
                    <span>
                      {demoMode
                        ? `TT-FGS-001 (Synthetic Frame ${demoFrameIdx + 1}/${demoTotalFrames})`
                        : wlMedia
                        ? wlMedia.fileName
                        : "No White-Light Source"}
                    </span>
                  </div>
                  <div
                    className={`relative aspect-[4/3] w-full overflow-hidden rounded border border-clinical-border bg-black ${
                      roiMode ? "cursor-crosshair" : "cursor-grab"
                    }`}
                    onMouseDown={handleRoiMouseDown}
                    onMouseMove={handleRoiMouseMove}
                    onMouseUp={handleRoiMouseUp}
                  >
                    {demoMode && demoWlB64 ? (
                      <div
                        className="relative h-full w-full"
                        style={{
                          transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                          transformOrigin: "center center",
                        }}
                      >
                        <img
                          src={`data:image/png;base64,${demoWlB64}`}
                          alt="Synthetic White-Light Surgical Field"
                          className="h-full w-full object-contain"
                          style={{ filter: `brightness(${wlBrightness}%) contrast(${wlContrast}%)` }}
                        />
                        {viewMode === "overlay" && demoFlB64 && (
                          <img
                            src={`data:image/png;base64,${demoFlB64}`}
                            alt="Synthetic Fluorescence Overlay"
                            className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                            style={{
                              opacity: overlayOpacity,
                              mixBlendMode: "screen",
                              filter: `brightness(${flBrightnessPct}%) contrast(${flRangeContrastPct}%)`,
                            }}
                          />
                        )}
                        {analysisOverlayB64 && (
                          <img
                            src={`data:image/png;base64,${analysisOverlayB64}`}
                            alt="Experimental Signal Visualisation"
                            className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                            style={{ opacity: overlayOpacity }}
                          />
                        )}
                        {renderRoiBoxes()}
                      </div>
                    ) : !wlMedia ? (
                      <div className="flex h-full flex-col items-center justify-center p-4 text-center">
                        <span className="font-mono text-[11px] uppercase text-clinical-muted">
                          No Paired White-Light Source Loaded
                        </span>
                        <span className="mt-1 text-[11px] text-clinical-subtle">
                          White-light imagery is never fabricated when absent.
                        </span>
                      </div>
                    ) : (
                      <div
                        className="relative h-full w-full"
                        style={{
                          transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                          transformOrigin: "center center",
                        }}
                      >
                        {wlMedia.kind === "video" ? (
                          <video
                            ref={wlVideoRef}
                            src={wlMedia.url}
                            className="h-full w-full object-contain"
                            style={{ filter: `brightness(${wlBrightness}%) contrast(${wlContrast}%)` }}
                            onLoadedMetadata={(e) => {
                              const d = e.currentTarget.duration;
                              if (Number.isFinite(d) && d > 0) setDuration(d);
                            }}
                            onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
                          />
                        ) : (
                          <img
                            src={wlMedia.url}
                            alt="White-Light Operative View"
                            className="h-full w-full object-contain"
                            style={{ filter: `brightness(${wlBrightness}%) contrast(${wlContrast}%)` }}
                          />
                        )}

                        {viewMode === "overlay" && flMedia && flMedia.kind === "image" && (
                          <img
                            src={flMedia.url}
                            alt="Fluorescence Overlay"
                            className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                            style={{
                              opacity: overlayOpacity,
                              mixBlendMode: "screen",
                              filter: `brightness(${flBrightnessPct}%) contrast(${flRangeContrastPct}%)`,
                            }}
                          />
                        )}
                        {analysisOverlayB64 && (
                          <img
                            src={`data:image/png;base64,${analysisOverlayB64}`}
                            alt="Experimental Intensity Contour Overlay"
                            className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                            style={{ opacity: overlayOpacity }}
                          />
                        )}
                        {renderRoiBoxes()}
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* VIEWER 2 — FLUORESCENCE */}
              {(viewMode === "side-by-side" || viewMode === "fluorescence") && (
                <div className="flex flex-col rounded border border-clinical-border bg-black p-2">
                  <div className="mb-1 flex items-center justify-between font-mono text-[10px] text-clinical-muted">
                    <span>VIEWER 2 — FLUORESCENCE ({agent.shortName})</span>
                    <span>
                      {demoMode
                        ? `TT-FGS-001 (Synthetic ${agent.shortName})`
                        : flMedia
                        ? flMedia.fileName
                        : "No Fluorescence Source"}
                    </span>
                  </div>
                  <div
                    className={`relative aspect-[4/3] w-full overflow-hidden rounded border border-clinical-border bg-black ${
                      roiMode ? "cursor-crosshair" : "cursor-grab"
                    }`}
                    onMouseDown={handleRoiMouseDown}
                    onMouseMove={handleRoiMouseMove}
                    onMouseUp={handleRoiMouseUp}
                  >
                    {demoMode && demoFlB64 ? (
                      <div
                        className="relative h-full w-full"
                        style={{
                          transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                          transformOrigin: "center center",
                        }}
                      >
                        <img
                          src={`data:image/png;base64,${demoFlB64}`}
                          alt={`Synthetic ${agent.shortName} Channel`}
                          className="h-full w-full object-contain"
                          style={{
                            filter: `brightness(${flBrightnessPct}%) contrast(${flRangeContrastPct}%)`,
                          }}
                        />
                        {analysisOverlayB64 && (
                          <img
                            src={`data:image/png;base64,${analysisOverlayB64}`}
                            alt="Experimental Signal Visualisation"
                            className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                            style={{ opacity: overlayOpacity }}
                          />
                        )}
                        {renderRoiBoxes()}
                      </div>
                    ) : !flMedia ? (
                      <div className="flex h-full flex-col items-center justify-center p-4 text-center">
                        <span className="font-mono text-[11px] uppercase text-clinical-muted">
                          No Fluorescence Image / Video Loaded
                        </span>
                        <span className="mt-1 text-[11px] text-clinical-subtle">
                          Upload a genuine 5-ALA, Fluorescein, or ICG recording from the left panel.
                        </span>
                      </div>
                    ) : (
                      <div
                        className="relative h-full w-full"
                        style={{
                          transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                          transformOrigin: "center center",
                        }}
                      >
                        {flMedia.kind === "video" ? (
                          <video
                            ref={flVideoRef}
                            src={flMedia.url}
                            className="h-full w-full object-contain"
                            style={{
                              filter: `brightness(${flBrightnessPct}%) contrast(${flRangeContrastPct}%)`,
                            }}
                            onLoadedMetadata={(e) => {
                              const d = e.currentTarget.duration;
                              if (Number.isFinite(d) && d > 0) setDuration(d);
                            }}
                            onTimeUpdate={(e) => {
                              setCurrentTime(e.currentTarget.currentTime);
                              recomputeRoiStats();
                            }}
                          />
                        ) : (
                          <img
                            ref={flImgRef}
                            src={flMedia.url}
                            alt="Fluorescence Channel"
                            className="h-full w-full object-contain"
                            onLoad={recomputeRoiStats}
                            style={{
                              filter: `brightness(${flBrightnessPct}%) contrast(${flRangeContrastPct}%)`,
                            }}
                          />
                        )}
                        {analysisOverlayB64 && (
                          <img
                            src={`data:image/png;base64,${analysisOverlayB64}`}
                            alt="Experimental Intensity Contour Overlay"
                            className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                            style={{ opacity: overlayOpacity }}
                          />
                        )}
                        {renderRoiBoxes()}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Channel Display Range & Brightness/Contrast Controls */}
            <div className="mt-2.5 grid grid-cols-2 gap-2 rounded border border-clinical-border bg-clinical-panel p-2.5 text-[11px] sm:grid-cols-4">
              <label className="space-y-1">
                <span className="font-mono text-clinical-muted">WL Brightness ({wlBrightness}%)</span>
                <input
                  type="range"
                  min={50}
                  max={160}
                  value={wlBrightness}
                  onChange={(e) => setWlBrightness(Number(e.target.value))}
                  className="w-full accent-clinical-cyan"
                />
              </label>
              <label className="space-y-1">
                <span className="font-mono text-clinical-muted">FL Contrast ({flContrast}%)</span>
                <input
                  type="range"
                  min={60}
                  max={200}
                  value={flContrast}
                  onChange={(e) => setFlContrast(Number(e.target.value))}
                  className="w-full accent-clinical-cyan"
                />
              </label>
              <label className="space-y-1">
                <span className="font-mono text-clinical-muted">
                  Display Range ({flMinRange}–{flMaxRange})
                </span>
                <input
                  type="range"
                  min={0}
                  max={180}
                  value={flMinRange}
                  onChange={(e) => setFlMinRange(Math.min(Number(e.target.value), flMaxRange - 30))}
                  className="w-full accent-clinical-cyan"
                />
              </label>
              <label className="space-y-1">
                <span className="font-mono text-clinical-muted">
                  Overlay Opacity ({Math.round(overlayOpacity * 100)}%)
                </span>
                <input
                  type="range"
                  min={10}
                  max={100}
                  value={Math.round(overlayOpacity * 100)}
                  onChange={(e) => setOverlayOpacity(Number(e.target.value) / 100)}
                  className="w-full accent-clinical-cyan"
                />
              </label>
            </div>
          </Card>
        </div>

        {/* RIGHT PANEL — ANALYSIS & REVIEW */}
        <div className="space-y-3 lg:col-span-3">
          <Card title="Margin & Signal Analysis" subtitle="Measured only from loaded ROI pixels">
            <div className="space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-clinical-muted">Selected Agent</span>
                <span className="font-mono text-clinical-text">{agent.shortName}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-clinical-muted">Frame Index</span>
                <span className="font-mono text-clinical-text">
                  {demoMode
                    ? `${demoFrameIdx + 1} / ${demoTotalFrames}${demoLoading ? " (loading)" : ""}`
                    : totalFrames > 0
                    ? `${currentFrameNumber} / ${totalFrames}`
                    : "—"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-clinical-muted">Signal ROI Mean</span>
                <span className="font-mono text-clinical-text">
                  {signalStats ? `${signalStats.mean.toFixed(1)} / 255` : "Draw Signal ROI"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-clinical-muted">Background ROI Mean</span>
                <span className="font-mono text-clinical-text">
                  {bgStats ? `${bgStats.mean.toFixed(1)} / 255` : "Draw BG ROI"}
                </span>
              </div>
              <div className="flex justify-between border-t border-clinical-border pt-2">
                <span className="text-clinical-muted">Signal-to-Background (SBR)</span>
                <span className="font-mono font-semibold text-clinical-cyan">
                  {sbrValue !== null ? `${sbrValue.toFixed(2)}x` : "Unavailable"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-clinical-muted">AI Status</span>
                <Badge tone="neutral">Experimental / No Trained FGS Model</Badge>
              </div>
              {analysisLatencyMs !== null && (
                <div className="flex justify-between">
                  <span className="text-clinical-muted">Processing Latency</span>
                  <span className="font-mono text-clinical-text">{analysisLatencyMs} ms</span>
                </div>
              )}
              <Button
                size="sm"
                variant="secondary"
                className="w-full"
                disabled={!flMedia || analyzingBackend}
                onClick={handleAnalyzeCurrentFrame}
              >
                {analyzingBackend ? "Analyzing Frame..." : "Analyze Frame (Intensity Contour)"}
              </Button>
            </div>
          </Card>

          <Card title="Human ROI Review" subtitle="Clinician-controlled region assessment">
            <div className="space-y-2.5 text-xs">
              <div className="rounded border border-clinical-warning/40 bg-clinical-warning/10 p-2 text-[11px] text-clinical-warning">
                {demoHistologyWarning}
              </div>
              <div className="grid grid-cols-3 gap-1.5">
                <Button
                  size="sm"
                  variant="primary"
                  disabled={!demoMode && !flMedia}
                  onClick={() => handleReviewDecision("accepted")}
                >
                  <Check className="h-3.5 w-3.5" />
                  Accept
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!demoMode && !flMedia}
                  onClick={() => handleReviewDecision("uncertain")}
                >
                  <HelpCircle className="h-3.5 w-3.5" />
                  Uncertain
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  disabled={!demoMode && !flMedia}
                  onClick={() => handleReviewDecision("rejected")}
                >
                  <X className="h-3.5 w-3.5" />
                  Reject
                </Button>
              </div>

              {reviews.length > 0 && (
                <div className="max-h-36 space-y-1.5 overflow-y-auto border-t border-clinical-border pt-2">
                  {reviews.map((r) => (
                    <div
                      key={r.id}
                      className="flex items-center justify-between rounded border border-clinical-border bg-clinical-panel px-2 py-1 text-[11px]"
                    >
                      <span className="font-mono text-clinical-text">
                        F{r.frameIndex} • {r.agent}
                        {r.sbr !== null ? ` • SBR ${r.sbr}x` : ""}
                      </span>
                      <Badge
                        tone={
                          r.decision === "accepted"
                            ? "success"
                            : r.decision === "rejected"
                            ? "danger"
                            : "warning"
                        }
                      >
                        {r.decision}
                      </Badge>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </Card>
        </div>
      </div>

      {/* BOTTOM PANEL — TIMELINE & PLAYBACK */}
      <Card
        title="Recorded Surgical Sequence Timeline"
        subtitle="Recorded playback / frame inspection (never a live OR camera)"
      >
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <div className="flex items-center gap-1">
            <Button
              size="sm"
              variant="secondary"
              disabled={!demoMode && (!flMedia || duration <= 0)}
              onClick={() => {
                if (demoMode) {
                  setIsPlaying(false);
                  setDemoFrameIdx((i) => Math.max(0, i - 1));
                } else {
                  stepFrame(-1);
                }
              }}
            >
              <ChevronLeft className="h-3.5 w-3.5" />
            </Button>
            <Button
              size="sm"
              variant="primary"
              disabled={!demoMode && (!flMedia || duration <= 0)}
              onClick={() => setIsPlaying((p) => !p)}
            >
              {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              {isPlaying ? "Pause" : "Play"}
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={!demoMode && (!flMedia || duration <= 0)}
              onClick={() => {
                if (demoMode) {
                  setIsPlaying(false);
                  setDemoFrameIdx((i) => Math.min(demoTotalFrames - 1, i + 1));
                } else {
                  stepFrame(1);
                }
              }}
            >
              <ChevronRight className="h-3.5 w-3.5" />
            </Button>
            <Button
              size="sm"
              variant={loopPlayback ? "primary" : "secondary"}
              onClick={() => setLoopPlayback((l) => !l)}
            >
              <Repeat className="h-3.5 w-3.5" />
            </Button>
          </div>

          <input
            type="range"
            min={0}
            max={demoMode ? Math.max(1, demoTotalFrames - 1) : Math.max(0.1, duration)}
            step={demoMode ? 1 : 0.033}
            value={demoMode ? demoFrameIdx : currentTime}
            disabled={!demoMode && (!flMedia || duration <= 0)}
            onChange={(e) => {
              if (demoMode) {
                setIsPlaying(false);
                setDemoFrameIdx(Number(e.target.value));
              } else {
                seekToTime(Number(e.target.value));
              }
            }}
            className="min-w-[180px] flex-1 accent-clinical-cyan"
          />

          <div className="flex items-center gap-2 font-mono text-[11px] text-clinical-muted">
            <span>
              {demoMode
                ? `Frame ${demoFrameIdx + 1}/${demoTotalFrames} (${demoTimestamp.toFixed(1)}s)`
                : `${formatTimecode(currentTime)} / ${formatTimecode(duration)}`}
            </span>
            <select
              value={playbackSpeed}
              onChange={(e) => setPlaybackSpeed(Number(e.target.value))}
              className="rounded border border-clinical-border bg-clinical-panel px-1.5 py-1 text-clinical-text"
            >
              <option value={0.25}>0.25x</option>
              <option value={0.5}>0.5x</option>
              <option value={1}>1.0x</option>
              <option value={2}>2.0x</option>
            </select>
          </div>
        </div>
      </Card>

      {/* Hidden offscreen canvas for pixel-accurate ROI sampling */}
      <canvas ref={flCanvasRef} className="hidden" />
    </div>
  );
};
