import React, { useEffect, useState } from "react";
import { Play } from "lucide-react";
import { api, getApiErrorMessage } from "../services/api";
import type {
  ImagingStudy,
  MriSegmentationResult,
  MriSliceResponse,
} from "../types/api";
import { Badge, Button, Card, ErrorState, LoadingState } from "../components/ui";

export const MriWorkspacePage: React.FC = () => {
  const [studies, setStudies] = useState<ImagingStudy[]>([]);
  const [selectedStudyId, setSelectedStudyId] = useState<number | null>(null);
  const [sliceIndex, setSliceIndex] = useState(24);
  const [sliceData, setSliceData] = useState<MriSliceResponse | null>(null);
  const [showOverlay, setShowOverlay] = useState(true);
  const [segResult, setSegResult] = useState<MriSegmentationResult | null>(null);
  const [runningAi, setRunningAi] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStudies = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.getMriStudies();
      setStudies(list);
      const withFile = list.find((s) => s.file_path);
      setSelectedStudyId(withFile ? withFile.id : list[0]?.id ?? null);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadStudies();
  }, []);

  useEffect(() => {
    if (selectedStudyId === null) return;
    const study = studies.find((s) => s.id === selectedStudyId);
    if (!study?.file_path) {
      setSliceData(null);
      return;
    }
    let mounted = true;
    api
      .getMriSlice(selectedStudyId, sliceIndex)
      .then((res) => {
        if (mounted) setSliceData(res);
      })
      .catch(() => {
        if (mounted) setSliceData(null);
      });
    return () => {
      mounted = false;
    };
  }, [selectedStudyId, sliceIndex, studies, segResult]);

  const handleRunSegmentation = async () => {
    if (selectedStudyId === null) return;
    setRunningAi(true);
    setError(null);
    try {
      const res = await api.runMriSegmentation(selectedStudyId);
      setSegResult(res);
      setShowOverlay(true);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setRunningAi(false);
    }
  };

  if (loading) return <LoadingState message="Loading MRI workspace..." />;
  if (error) return <ErrorState message={error} onRetry={loadStudies} />;

  const selectedStudy = studies.find((s) => s.id === selectedStudyId);

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
      <div className="lg:col-span-3">
        <Card
          title="Preoperative MRI & AI Segmentation Viewport"
          subtitle={
            selectedStudy
              ? `${selectedStudy.sequence_name} • ${selectedStudy.dimensions ?? "No volume"}`
              : "Select an MRI study"
          }
          actions={
            <div className="flex flex-wrap items-center gap-2">
              {sliceData?.overlay_png_base64 && (
                <Button
                  size="sm"
                  variant={showOverlay ? "primary" : "secondary"}
                  onClick={() => setShowOverlay((v) => !v)}
                >
                  {showOverlay ? "Showing: Segmented Overlay" : "Showing: Original MRI"}
                </Button>
              )}
              <Button
                size="sm"
                variant="primary"
                disabled={runningAi || !selectedStudy?.file_path}
                onClick={handleRunSegmentation}
              >
                <Play className="h-3.5 w-3.5" />
                {runningAi ? "Running MONAI 3D U-Net..." : "Run MRI AI Segmentation"}
              </Button>
            </div>
          }
        >
          {!sliceData ? (
            <div className="flex h-96 flex-col items-center justify-center rounded border border-clinical-border bg-black/60 p-6 text-center">
              <div className="font-mono text-xs uppercase tracking-widest text-clinical-muted">
                No NIfTI Volume Attached
              </div>
              <p className="mt-2 max-w-md text-xs text-clinical-muted">
                Select an MRI study with an attached NIfTI volume (such as TT-001) to inspect axial
                slices and run MONAI 3D U-Net segmentation.
              </p>
            </div>
          ) : (
            <div className="flex flex-col items-center rounded border border-clinical-border bg-black/80 p-4">
              <div className="relative flex h-80 w-80 items-center justify-center overflow-hidden rounded border border-clinical-border bg-black">
                <img
                  src={`data:image/png;base64,${sliceData.mri_png_base64}`}
                  alt={`MRI axial slice ${sliceData.slice_idx}`}
                  className="h-full w-full object-contain"
                />
                {showOverlay && sliceData.overlay_png_base64 && (
                  <img
                    src={`data:image/png;base64,${sliceData.overlay_png_base64}`}
                    alt="AI segmentation overlay"
                    className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                  />
                )}
              </div>

              <div className="mt-4 w-full max-w-md">
                <div className="mb-1 flex justify-between font-mono text-[11px] text-clinical-muted">
                  <span>Axial Slice</span>
                  <span>
                    {sliceData.slice_idx + 1} / {sliceData.max_slices}
                  </span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={Math.max(0, sliceData.max_slices - 1)}
                  value={sliceData.slice_idx}
                  onChange={(e) => setSliceIndex(Number(e.target.value))}
                  className="w-full accent-clinical-cyan"
                />
              </div>
            </div>
          )}
        </Card>
      </div>

      <div className="space-y-4">
        <Card title="MRI Studies" subtitle="Select study to inspect">
          <div className="space-y-2 text-xs">
            {studies.map((s) => (
              <button
                key={s.id}
                onClick={() => setSelectedStudyId(s.id)}
                className={`w-full rounded border p-2.5 text-left transition-colors ${
                  s.id === selectedStudyId
                    ? "border-clinical-cyan bg-clinical-cyan/10"
                    : "border-clinical-border bg-clinical-panel hover:border-clinical-borderStrong"
                }`}
              >
                <div className="font-medium text-clinical-text">{s.sequence_name}</div>
                <div className="mt-1 flex items-center justify-between text-[11px] text-clinical-muted">
                  <span>{s.file_path ? "Volume Ready" : "No File"}</span>
                  <Badge tone={s.is_synthetic ? "warning" : "cyan"}>{s.data_source}</Badge>
                </div>
              </button>
            ))}
          </div>
        </Card>

        <Card title="MRI AI Status" subtitle="MONAI 3D U-Net Pipeline">
          {segResult ? (
            <div className="space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-clinical-muted">Model</span>
                <span className="font-mono text-clinical-cyan">{segResult.model_name}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-clinical-muted">Version</span>
                <span className="font-mono">{segResult.model_version}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-clinical-muted">Device / Time</span>
                <span className="font-mono">
                  {segResult.device} • {segResult.processing_time_ms} ms
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-clinical-muted">Status</span>
                <Badge tone={segResult.is_trained ? "success" : "warning"}>
                  {segResult.inference_type}
                </Badge>
              </div>
              <div className="pt-1">
                <div className="mb-1 text-clinical-muted">Detected Subregions:</div>
                {segResult.available_tumour_labels.length === 0 ? (
                  <span className="text-clinical-muted">None</span>
                ) : (
                  <div className="flex flex-wrap gap-1">
                    {segResult.available_tumour_labels.map((l) => (
                      <Badge key={l.label_id} tone="danger">
                        {l.label_id}: {l.name.split(" ")[0]}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ) : (
            <p className="text-xs text-clinical-muted">
              Click <strong>Run MRI AI Segmentation</strong> to execute MONAI 3D U-Net inference.
              Note: Without a trained BraTS checkpoint, inference runs in clearly labelled
              untrained-architecture demo mode.
            </p>
          )}
        </Card>
      </div>
    </div>
  );
};
