import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Box,
  ClipboardCheck,
  Loader2,
  Pause,
  Play,
  RotateCcw,
  SkipBack,
  SkipForward,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { api, getApiErrorMessage } from "../services/api";
import type {
  ComparisonResponse,
  ComparisonUsFeedFrame,
  PatientCase,
} from "../types/api";
import { Badge, Button, Card, ErrorState, LoadingState } from "../components/ui";

export const ComparisonPage: React.FC = () => {
  const [cases, setCases] = useState<PatientCase[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<number | null>(null);
  const [data, setData] = useState<ComparisonResponse | null>(null);

  // MRI viewer controls
  const [mriPlane, setMriPlane] = useState<"axial" | "coronal" | "sagittal">("axial");
  const [mriSliceIdx, setMriSliceIdx] = useState<number | undefined>(undefined);
  const [showMriOverlay, setShowMriOverlay] = useState(true);
  const [mriOpacity, setMriOpacity] = useState(0.75);
  const [mriZoom, setMriZoom] = useState(1.0);
  const [mriPan, setMriPan] = useState({ x: 0, y: 0 });
  const mriPanning = useRef(false);
  const mriPanStart = useRef({ x: 0, y: 0 });

  // Ultrasound simulated feed & viewer controls
  const [usFeeds, setUsFeeds] = useState<
    Array<{ sequence_id: string; label: string; frame_count: number; is_synthetic: boolean }>
  >([]);
  const [selectedFeed, setSelectedFeed] = useState("");
  const [usFrameIdx, setUsFrameIdx] = useState(0);
  const [usFrameData, setUsFrameData] = useState<ComparisonUsFeedFrame | null>(null);
  const [usLoading, setUsLoading] = useState(false);
  const [usPlaying, setUsPlaying] = useState(false);
  const [usSpeed, setUsSpeed] = useState(1.0);
  const [showUsOverlay, setShowUsOverlay] = useState(true);
  const [usOpacity, setUsOpacity] = useState(0.75);
  const [usZoom, setUsZoom] = useState(1.0);
  const [usPan, setUsPan] = useState({ x: 0, y: 0 });
  const usPanning = useRef(false);
  const usPanStart = useRef({ x: 0, y: 0 });

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.getCases(), api.listComparisonUsFeeds()])
      .then(([list, feeds]) => {
        setCases(list.filter((c) => !c.is_synthetic));
        setSelectedCaseId(null);
        setUsFeeds(feeds.sequences.filter((s) => !s.is_synthetic));
        setSelectedFeed("");
        setLoading(false);
      })
      .catch((err) => {
        setError(getApiErrorMessage(err));
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    if (selectedCaseId === null) return;
    let mounted = true;
    setError(null);
    api
      .getComparison(selectedCaseId, mriPlane, mriSliceIdx)
      .then((res) => {
        if (!mounted) return;
        setData(res);
        setLoading(false);
      })
      .catch((err) => {
        if (!mounted) return;
        setError(getApiErrorMessage(err));
        setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [selectedCaseId, mriPlane, mriSliceIdx]);

  useEffect(() => {
    if (!selectedFeed) return;
    let mounted = true;
    setUsLoading(true);
    api
      .getComparisonUsFrame(selectedFeed, usFrameIdx)
      .then((res) => {
        if (!mounted) return;
        setUsFrameData(res);
        setUsLoading(false);
      })
      .catch(() => {
        if (mounted) setUsLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [selectedFeed, usFrameIdx]);

  useEffect(() => {
    if (!usPlaying || !usFrameData) return;
    const intervalMs = Math.max(400, Math.round(1400 / usSpeed));
    const timer = window.setInterval(() => {
      setUsFrameIdx((prev) => (prev + 1) % Math.max(1, usFrameData.total_frames));
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [usPlaying, usSpeed, usFrameData]);

  if (loading) return <LoadingState message="Loading MRI–Ultrasound Comparison Workstation..." />;
  if (error) return <ErrorState message={error} />;

  const aligned = Boolean(data?.registration.spatial_correspondence_established);
  const totalUsFrames = usFrameData?.total_frames ?? 1;

  return (
    <div className="space-y-4">
      {/* Top Header & Case Selector */}
      <Card
        title="MRI – Intraoperative Ultrasound Margin Comparison"
        subtitle="Preoperative MRI and simulated intraoperative ultrasound feed shown side-by-side; unrelated datasets are never misrepresented as the same patient."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {data && (
              <Badge tone={data.is_synthetic ? "warning" : "cyan"}>
                MRI: {data.data_source}
              </Badge>
            )}
            <Badge tone="warning">SIMULATED INTRAOPERATIVE FEED</Badge>
            <Badge tone={aligned ? "success" : "warning"}>
              {aligned ? "Spatial Mapping Established" : "Alignment Unavailable"}
            </Badge>
            <select
              aria-label="Select Case for Comparison"
              value={selectedCaseId ?? ""}
              onChange={(e) => {
                const v = e.target.value;
                setSelectedCaseId(v ? Number(v) : null);
                setMriSliceIdx(undefined);
                if (!v) setData(null);
              }}
              className="rounded border border-clinical-borderStrong bg-clinical-bg px-2.5 py-1 text-xs text-clinical-text"
            >
              <option value="">-- Select Case --</option>
              {cases.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.case_code} — {c.display_name}
                </option>
              ))}
            </select>
          </div>
        }
      >
        {/* Colour Legend */}
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded border border-clinical-border bg-clinical-panel px-3 py-2 text-xs">
          <div className="flex flex-wrap items-center gap-4">
            <span className="font-semibold text-clinical-muted">Margin Legend:</span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#10B981]" />
              Proposed Tumour Boundary
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#EF4444]" />
              Suspected Residual Tumour
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#F59E0B]" />
              Uncertain Boundary
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#3B82F6]" />
              Reference Anatomy
            </span>
          </div>
          <span className="font-mono text-[11px] text-clinical-muted">
            Research Demo Only (Not Clinically Validated)
          </span>
        </div>

        {/* Dual Viewports */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {/* LEFT: PREOPERATIVE MRI VIEWER */}
          <div className="flex flex-col rounded border border-clinical-border bg-clinical-panel p-3">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-mono text-xs uppercase text-clinical-cyan">
                  Preoperative MRI {data?.mri ? `(${data.mri.sequence_name})` : ""}
                </div>
                {data?.mri && (
                  <div className="font-mono text-[11px] text-clinical-muted">
                    Orient: {data.mri.orientation} • Slice {data.mri.slice_idx + 1}/
                    {data.mri.max_slices}
                  </div>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-1">
                <select
                  value={mriPlane}
                  onChange={(e) => {
                    setMriPlane(e.target.value as "axial" | "coronal" | "sagittal");
                    setMriSliceIdx(undefined);
                  }}
                  className="rounded border border-clinical-borderStrong bg-clinical-bg px-2 py-1 text-xs"
                >
                  <option value="axial">Axial</option>
                  <option value="coronal">Coronal</option>
                  <option value="sagittal">Sagittal</option>
                </select>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setMriZoom((z) => Math.min(3, z + 0.25))}
                >
                  <ZoomIn className="h-3.5 w-3.5" />
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setMriZoom((z) => Math.max(0.5, z - 0.25))}
                >
                  <ZoomOut className="h-3.5 w-3.5" />
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setMriZoom(1);
                    setMriPan({ x: 0, y: 0 });
                  }}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                </Button>
                {data?.mri?.overlay_png_base64 && (
                  <Button
                    size="sm"
                    variant={showMriOverlay ? "primary" : "secondary"}
                    onClick={() => setShowMriOverlay((v) => !v)}
                  >
                    {showMriOverlay ? "Seg: ON" : "Seg: OFF"}
                  </Button>
                )}
              </div>
            </div>

            {data?.mri ? (
              <>
                <div
                  className="relative flex h-80 items-center justify-center overflow-hidden rounded border border-clinical-border bg-black select-none"
                  onMouseDown={(e) => {
                    mriPanning.current = true;
                    mriPanStart.current = { x: e.clientX - mriPan.x, y: e.clientY - mriPan.y };
                  }}
                  onMouseMove={(e) => {
                    if (!mriPanning.current) return;
                    setMriPan({
                      x: e.clientX - mriPanStart.current.x,
                      y: e.clientY - mriPanStart.current.y,
                    });
                  }}
                  onMouseUp={() => (mriPanning.current = false)}
                  onMouseLeave={() => (mriPanning.current = false)}
                >
                  <div
                    className="relative flex h-full w-full items-center justify-center"
                    style={{
                      transform: `translate(${mriPan.x}px, ${mriPan.y}px) scale(${mriZoom})`,
                      cursor: mriZoom > 1 ? "grab" : "default",
                    }}
                  >
                    <img
                      src={`data:image/png;base64,${data.mri.image_png_base64}`}
                      alt="Preoperative MRI"
                      draggable={false}
                      className="max-h-80 w-auto object-contain"
                    />
                    {showMriOverlay && data.mri.overlay_png_base64 && (
                      <img
                        src={`data:image/png;base64,${data.mri.overlay_png_base64}`}
                        alt="MRI Segmentation"
                        draggable={false}
                        style={{ opacity: mriOpacity }}
                        className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                      />
                    )}
                  </div>
                </div>

                <div className="mt-2.5 flex flex-wrap items-center gap-3 text-xs">
                  <label className="flex flex-1 items-center gap-2 text-clinical-muted">
                    <span className="font-mono text-[11px]">Slice</span>
                    <input
                      type="range"
                      min={0}
                      max={Math.max(0, data.mri.max_slices - 1)}
                      value={data.mri.slice_idx}
                      onChange={(e) => setMriSliceIdx(Number(e.target.value))}
                      className="flex-1 accent-clinical-cyan"
                    />
                  </label>
                  <label className="flex items-center gap-1.5 text-clinical-muted">
                    <span className="font-mono text-[11px]">
                      Opacity {Math.round(mriOpacity * 100)}%
                    </span>
                    <input
                      type="range"
                      min={0.1}
                      max={1}
                      step={0.05}
                      value={mriOpacity}
                      onChange={(e) => setMriOpacity(Number(e.target.value))}
                      className="w-20 accent-clinical-cyan"
                    />
                  </label>
                </div>
              </>
            ) : (
              <div className="flex h-80 flex-col items-center justify-center rounded border border-clinical-border bg-black p-4 text-center">
                <span className="font-mono text-[11px] uppercase text-clinical-muted">
                  No imaging data loaded. Upload a case to begin.
                </span>
                <span className="mt-1 text-[11px] text-clinical-subtle">
                  Select an uploaded MRI case above or upload NIfTI / DICOM studies in Patient Cases.
                </span>
              </div>
            )}
          </div>

          {/* RIGHT: INTRAOPERATIVE ULTRASOUND VIEWER & PLAYBACK */}
          <div className="flex flex-col rounded border border-clinical-border bg-clinical-panel p-3">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="flex items-center gap-2 font-mono text-xs uppercase text-clinical-blue">
                  <span>Intraoperative Ultrasound</span>
                  {usLoading && <Loader2 className="h-3.5 w-3.5 animate-spin text-clinical-cyan" />}
                </div>
                {usFrameData && (
                  <div className="font-mono text-[11px] text-clinical-muted">
                    {usFrameData.file_name} • Frame {usFrameData.frame_index + 1}/{totalUsFrames} •{" "}
                    {usFrameData.dimensions_px}
                  </div>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-1">
                <select
                  aria-label="Select Ultrasound Feed"
                  value={selectedFeed}
                  onChange={(e) => {
                    setUsPlaying(false);
                    setSelectedFeed(e.target.value);
                    setUsFrameIdx(0);
                  }}
                  className="max-w-[180px] rounded border border-clinical-borderStrong bg-clinical-bg px-2 py-1 text-xs"
                >
                  <option value="">-- Select Ultrasound --</option>
                  {usFeeds.map((f) => (
                    <option key={f.sequence_id} value={f.sequence_id}>
                      {f.sequence_id} ({f.frame_count}f)
                    </option>
                  ))}
                </select>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setUsZoom((z) => Math.min(3, z + 0.25))}
                >
                  <ZoomIn className="h-3.5 w-3.5" />
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setUsZoom((z) => Math.max(0.5, z - 0.25))}
                >
                  <ZoomOut className="h-3.5 w-3.5" />
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setUsZoom(1);
                    setUsPan({ x: 0, y: 0 });
                  }}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                </Button>
                {usFrameData?.overlay_png_base64 && (
                  <Button
                    size="sm"
                    variant={showUsOverlay ? "primary" : "secondary"}
                    onClick={() => setShowUsOverlay((v) => !v)}
                  >
                    {showUsOverlay ? "Seg: ON" : "Seg: OFF"}
                  </Button>
                )}
              </div>
            </div>

            {usFrameData ? (
              <>
                <div
                  className="relative flex h-80 items-center justify-center overflow-hidden rounded border border-clinical-border bg-black select-none"
                  onMouseDown={(e) => {
                    usPanning.current = true;
                    usPanStart.current = { x: e.clientX - usPan.x, y: e.clientY - usPan.y };
                  }}
                  onMouseMove={(e) => {
                    if (!usPanning.current) return;
                    setUsPan({
                      x: e.clientX - usPanStart.current.x,
                      y: e.clientY - usPanStart.current.y,
                    });
                  }}
                  onMouseUp={() => (usPanning.current = false)}
                  onMouseLeave={() => (usPanning.current = false)}
                >
                  <div
                    className="relative flex h-full w-full items-center justify-center"
                    style={{
                      transform: `translate(${usPan.x}px, ${usPan.y}px) scale(${usZoom})`,
                      cursor: usZoom > 1 ? "grab" : "default",
                    }}
                  >
                    <img
                      src={`data:image/png;base64,${usFrameData.image_png_base64}`}
                      alt="Intraoperative Ultrasound"
                      draggable={false}
                      className="max-h-80 w-auto object-contain"
                    />
                    {showUsOverlay && usFrameData.overlay_png_base64 && (
                      <img
                        src={`data:image/png;base64,${usFrameData.overlay_png_base64}`}
                        alt="Ultrasound Margin Overlay"
                        draggable={false}
                        style={{ opacity: usOpacity }}
                        className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                      />
                    )}
                  </div>
                  <div className="pointer-events-none absolute left-2 top-2">
                    <Badge tone={usFrameData.is_synthetic ? "warning" : "cyan"}>
                      {usFrameData.is_synthetic ? "Synthetic iUS" : "BraTioUS (CC BY 4.0)"}
                    </Badge>
                  </div>
                </div>

                {/* Playback & Opacity Controls */}
                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex items-center gap-1">
                    <Button
                      size="sm"
                      variant="primary"
                      onClick={() => setUsPlaying((p) => !p)}
                    >
                      {usPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                      {usPlaying ? "Pause" : "Play"}
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        setUsPlaying(false);
                        setUsFrameIdx((i) => (i - 1 + totalUsFrames) % totalUsFrames);
                      }}
                    >
                      <SkipBack className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        setUsPlaying(false);
                        setUsFrameIdx((i) => (i + 1) % totalUsFrames);
                      }}
                    >
                      <SkipForward className="h-3.5 w-3.5" />
                    </Button>
                    <select
                      value={usSpeed}
                      onChange={(e) => setUsSpeed(Number(e.target.value))}
                      className="rounded border border-clinical-borderStrong bg-clinical-bg px-1.5 py-1 font-mono text-xs"
                    >
                      <option value={0.5}>0.5x</option>
                      <option value={1}>1.0x</option>
                      <option value={2}>2.0x</option>
                    </select>
                  </div>

                  <label className="flex items-center gap-1.5 text-clinical-muted">
                    <span className="font-mono text-[11px]">
                      Opacity {Math.round(usOpacity * 100)}%
                    </span>
                    <input
                      type="range"
                      min={0.1}
                      max={1}
                      step={0.05}
                      value={usOpacity}
                      onChange={(e) => setUsOpacity(Number(e.target.value))}
                      className="w-20 accent-clinical-cyan"
                    />
                  </label>
                </div>

                <div className="mt-2 rounded border border-clinical-border bg-clinical-bg px-2.5 py-1.5 text-[11px] text-clinical-muted">
                  <strong className="text-clinical-text">Margin Info: </strong>
                  {usFrameData.confidence_info}
                </div>
              </>
            ) : (
              <div className="flex h-80 flex-col items-center justify-center rounded border border-clinical-border bg-black p-4 text-center">
                <span className="font-mono text-[11px] uppercase text-clinical-muted">
                  No imaging data loaded. Upload a case to begin.
                </span>
                <span className="mt-1 text-[11px] text-clinical-subtle">
                  Select an uploaded intraoperative ultrasound sequence above to compare.
                </span>
              </div>
            )}
          </div>
        </div>
      </Card>

      {/* Bottom Cards: Registration Guard & Review/3D Actions */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card title="Spatial Registration & 3D Twin Guard" subtitle="SimpleITK correspondence status">
          <div className="space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-clinical-muted">Registration Status</span>
              <Badge tone={aligned ? "success" : "warning"}>{data?.registration.status}</Badge>
            </div>
            <div className="flex justify-between">
              <span className="text-clinical-muted">3D Brain Twin Update</span>
              <Badge tone={data?.twin_3d_update_permitted ? "success" : "danger"}>
                {data?.twin_3d_update_permitted ? "Permitted" : "Blocked (No 3D Mapping)"}
              </Badge>
            </div>
            <p className="rounded border border-clinical-border bg-clinical-panel p-2.5 text-clinical-muted">
              {data?.registration.reason}
            </p>
          </div>
        </Card>

        <Card title="Margin Assessment & 3D Integration" subtitle="Clinician-controlled workflow">
          <div className="space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-clinical-muted">Latest iUS Pixel Area</span>
              <span className="font-mono">
                {data?.measurements.latest_ius_pixel_area !== null &&
                  data?.measurements.latest_ius_pixel_area !== undefined
                  ? `${data.measurements.latest_ius_pixel_area} px²`
                  : "Not yet assessed"}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-clinical-muted">Latest iUS Quality</span>
              <span className="font-mono">
                {data?.measurements.latest_ius_quality ?? "Unassessed"}
              </span>
            </div>
            <div className="flex flex-wrap gap-2 pt-2">
              <Link to="/review">
                <Button size="sm" variant="primary">
                  <ClipboardCheck className="h-3.5 w-3.5" />
                  Open Clinician Review
                </Button>
              </Link>
              <Link to="/brain-twin">
                <Button size="sm" variant="secondary">
                  <Box className="h-3.5 w-3.5" />
                  Open 3D Brain Twin
                </Button>
              </Link>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
};
