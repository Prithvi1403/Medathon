import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Box, Play, RotateCcw, Upload, ZoomIn, ZoomOut } from "lucide-react";
import { api, getApiErrorMessage } from "../services/api";
import type {
  ImagingStudy,
  MriMprResponse,
  MriSegmentationResult,
} from "../types/api";
import { Badge, Button, Card, ErrorState, LoadingState } from "../components/ui";

export const MriWorkspacePage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [studies, setStudies] = useState<ImagingStudy[]>([]);
  const [selectedStudyId, setSelectedStudyId] = useState<number | null>(null);

  const [axialIdx, setAxialIdx] = useState(24);
  const [coronalIdx, setCoronalIdx] = useState(32);
  const [sagittalIdx, setSagittalIdx] = useState(32);

  const [axialData, setAxialData] = useState<MriMprResponse | null>(null);
  const [coronalData, setCoronalData] = useState<MriMprResponse | null>(null);
  const [sagittalData, setSagittalData] = useState<MriMprResponse | null>(null);

  const [showOverlay, setShowOverlay] = useState(true);
  const [zoom, setZoom] = useState(1.0);
  const [windowLevel, setWindowLevel] = useState(100);
  const [windowWidth, setWindowWidth] = useState(100);

  const [segResult, setSegResult] = useState<MriSegmentationResult | null>(null);
  const [runningAi, setRunningAi] = useState(false);
  const [importingMask, setImportingMask] = useState(false);
  const [reconstructing, setReconstructing] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStudies = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = (await api.getMriStudies()).filter((s) => !s.is_synthetic);
      setStudies(list);
      const paramId = Number(searchParams.get("studyId"));
      if (paramId && list.some((s) => s.id === paramId)) {
        setSelectedStudyId(paramId);
      } else {
        setSelectedStudyId(null);
      }
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadStudies();
  }, [searchParams]);

  useEffect(() => {
    if (selectedStudyId === null) return;
    const study = studies.find((s) => s.id === selectedStudyId);
    if (!study?.file_path) {
      setAxialData(null);
      setCoronalData(null);
      setSagittalData(null);
      return;
    }
    let mounted = true;
    Promise.all([
      api.getMriMpr(selectedStudyId, "axial", axialIdx),
      api.getMriMpr(selectedStudyId, "coronal", coronalIdx),
      api.getMriMpr(selectedStudyId, "sagittal", sagittalIdx),
    ])
      .then(([ax, cor, sag]) => {
        if (!mounted) return;
        setAxialData(ax);
        setCoronalData(cor);
        setSagittalData(sag);
      })
      .catch(() => { });
    return () => {
      mounted = false;
    };
  }, [selectedStudyId, axialIdx, coronalIdx, sagittalIdx, studies, segResult, notice]);

  const handleRunSegmentation = async () => {
    if (selectedStudyId === null) return;
    setRunningAi(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.runMriSegmentation(selectedStudyId);
      setSegResult(res);
      setShowOverlay(true);
      setNotice(`MRI AI Segmentation completed (${res.inference_type}).`);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setRunningAi(false);
    }
  };

  const handleImportMask = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || selectedStudyId === null) return;
    setImportingMask(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.importMriMask(selectedStudyId, file);
      setShowOverlay(true);
      setNotice(`Imported segmentation mask #${res.segmentation_id} (${res.shape.join("×")}).`);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setImportingMask(false);
    }
  };

  const handleReconstruct3d = async () => {
    if (selectedStudyId === null) return;
    setReconstructing(true);
    setError(null);
    try {
      const res = await api.reconstruct3dFromStudy(selectedStudyId);
      setNotice(`Reconstructed 3D Brain Twin (${res.file_name}).`);
      navigate("/brain-twin");
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setReconstructing(false);
    }
  };

  if (loading) return <LoadingState message="Loading preoperative MRI workspace..." />;
  if (error) return <ErrorState message={error} onRetry={loadStudies} />;

  const selectedStudy = studies.find((s) => s.id === selectedStudyId);
  const hasSegmentation = Boolean(axialData?.overlay_png_base64);

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
      <div className="lg:col-span-9 space-y-3">
        <Card
          title="Preoperative Multi-Planar MRI Viewer"
          subtitle={
            selectedStudy
              ? `${selectedStudy.sequence_name} • ${selectedStudy.dimensions ?? "No volume"} • Orientation: ${axialData?.orientation ?? selectedStudy.orientation ?? "—"}`
              : "Select an MRI study"
          }
          actions={
            <div className="flex flex-wrap items-center gap-1.5">
              <Button size="sm" variant="secondary" onClick={() => setZoom((z) => Math.min(2.5, z + 0.2))}>
                <ZoomIn className="h-3.5 w-3.5" />
              </Button>
              <Button size="sm" variant="secondary" onClick={() => setZoom((z) => Math.max(0.6, z - 0.2))}>
                <ZoomOut className="h-3.5 w-3.5" />
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  setZoom(1.0);
                  setWindowLevel(100);
                  setWindowWidth(100);
                }}
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset
              </Button>
              {hasSegmentation && (
                <Button
                  size="sm"
                  variant={showOverlay ? "primary" : "secondary"}
                  onClick={() => setShowOverlay((v) => !v)}
                >
                  {showOverlay ? "Overlay: ON" : "Original Only"}
                </Button>
              )}
              <Button
                size="sm"
                variant="primary"
                disabled={runningAi || !selectedStudy?.file_path}
                onClick={handleRunSegmentation}
              >
                <Play className="h-3.5 w-3.5" />
                {runningAi ? "Running 3D U-Net..." : "Run MRI AI"}
              </Button>
            </div>
          }
        >
          {notice && (
            <div className="mb-3 rounded border border-clinical-success/40 bg-clinical-success/10 p-2 text-xs text-clinical-success">
              {notice}
            </div>
          )}

          {!axialData ? (
            <div className="flex h-96 flex-col items-center justify-center rounded border border-clinical-border bg-black/60 p-6 text-center">
              <div className="font-mono text-xs uppercase tracking-widest text-clinical-muted">
                No imaging data loaded. Upload a case to begin.
              </div>
              <p className="mt-2 max-w-md text-xs text-clinical-subtle">
                Supported formats: NIfTI (.nii, .nii.gz), NRRD (.nrrd), and DICOM series (.zip).
              </p>
              <Button
                size="sm"
                variant="primary"
                className="mt-4"
                onClick={() => navigate("/cases")}
              >
                <Upload className="h-3.5 w-3.5" />
                Upload Preoperative MRI
              </Button>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                {(
                  [
                    ["Axial", axialData, axialIdx, setAxialIdx],
                    ["Coronal", coronalData, coronalIdx, setCoronalIdx],
                    ["Sagittal", sagittalData, sagittalIdx, setSagittalIdx],
                  ] as const
                ).map(([label, slice, idx, setIdx]) => (
                  <div
                    key={label}
                    className="flex flex-col items-center rounded border border-clinical-border bg-black/85 p-3"
                  >
                    <div className="mb-1.5 flex w-full items-center justify-between font-mono text-[11px] text-clinical-muted">
                      <span>{label}</span>
                      <span>
                        {idx + 1} / {slice?.max_slices ?? "—"}
                      </span>
                    </div>
                    <div className="relative flex h-56 w-56 items-center justify-center overflow-hidden rounded border border-clinical-border bg-black">
                      {slice && (
                        <div
                          className="relative flex h-full w-full items-center justify-center"
                          style={{ transform: `scale(${zoom})` }}
                        >
                          <img
                            src={`data:image/png;base64,${slice.mri_png_base64}`}
                            alt={`${label} MRI`}
                            style={{ filter: `brightness(${windowLevel}%) contrast(${windowWidth}%)` }}
                            className="h-full w-full object-contain"
                          />
                          {showOverlay && slice.overlay_png_base64 && (
                            <img
                              src={`data:image/png;base64,${slice.overlay_png_base64}`}
                              alt={`${label} segmentation`}
                              className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                            />
                          )}
                        </div>
                      )}
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={Math.max(0, (slice?.max_slices ?? 1) - 1)}
                      value={idx}
                      onChange={(e) => setIdx(Number(e.target.value))}
                      className="mt-2 w-full accent-clinical-cyan"
                    />
                  </div>
                ))}
              </div>

              {/* Window / Level Controls */}
              <div className="flex flex-wrap items-center gap-4 rounded border border-clinical-border bg-clinical-panel px-3 py-2 text-xs">
                <label className="flex items-center gap-2 text-clinical-muted">
                  <span className="font-mono">Window Level ({windowLevel}%)</span>
                  <input
                    type="range"
                    min={50}
                    max={150}
                    value={windowLevel}
                    onChange={(e) => setWindowLevel(Number(e.target.value))}
                    className="w-28 accent-clinical-cyan"
                  />
                </label>
                <label className="flex items-center gap-2 text-clinical-muted">
                  <span className="font-mono">Window Width / Contrast ({windowWidth}%)</span>
                  <input
                    type="range"
                    min={50}
                    max={180}
                    value={windowWidth}
                    onChange={(e) => setWindowWidth(Number(e.target.value))}
                    className="w-28 accent-clinical-cyan"
                  />
                </label>
              </div>
            </div>
          )}
        </Card>
      </div>

      <div className="lg:col-span-3 space-y-3">
        <Card title="MRI Sequences" subtitle="Select uploaded sequence">
          <div className="space-y-2 text-xs">
            {studies.map((s) => (
              <button
                key={s.id}
                onClick={() => setSelectedStudyId(s.id)}
                className={`w-full rounded border p-2.5 text-left transition-colors ${s.id === selectedStudyId
                  ? "border-clinical-cyan bg-clinical-cyan/10"
                  : "border-clinical-border bg-clinical-panel hover:border-clinical-borderStrong"
                  }`}
              >
                <div className="font-medium text-clinical-text">{s.sequence_name}</div>
                <div className="mt-1 flex items-center justify-between text-[11px] text-clinical-muted">
                  <span>{s.file_format ?? (s.file_path ? "NIfTI" : "No File")}</span>
                  <Badge tone={s.is_synthetic ? "warning" : "cyan"}>{s.data_source}</Badge>
                </div>
              </button>
            ))}
          </div>
        </Card>

        <Card title="Segmentation & 3D Twin" subtitle="No fake 3D model without valid mask">
          <div className="space-y-2.5 text-xs">
            <div className="flex justify-between">
              <span className="text-clinical-muted">Segmentation Status</span>
              <Badge tone={hasSegmentation ? "success" : "warning"}>
                {hasSegmentation ? "Available" : "Not Performed"}
              </Badge>
            </div>

            {selectedStudy?.file_path && (
              <label className="flex cursor-pointer items-center justify-center gap-1.5 rounded border border-clinical-borderStrong bg-clinical-elevated px-3 py-1.5 font-medium text-clinical-text hover:bg-clinical-border">
                <Upload className="h-3.5 w-3.5" />
                <span>{importingMask ? "Importing..." : "Import Mask (.nii/.nrrd)"}</span>
                <input
                  type="file"
                  accept=".nii,.nii.gz,.gz,.nrrd,.nhdr"
                  className="hidden"
                  onChange={handleImportMask}
                />
              </label>
            )}

            <Button
              size="sm"
              variant="primary"
              className="w-full"
              disabled={!hasSegmentation || reconstructing}
              onClick={handleReconstruct3d}
            >
              <Box className="h-3.5 w-3.5" />
              {reconstructing ? "Reconstructing..." : "Reconstruct 3D Brain Twin"}
            </Button>

            {!hasSegmentation && (
              <p className="text-[11px] text-clinical-muted">
                Import an existing segmentation mask or run MRI AI before generating a 3D Brain
                Twin.
              </p>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
};
