import React, { useEffect, useState } from "react";
import { api, getApiErrorMessage } from "../services/api";
import type { ImagingStudy } from "../types/api";
import { Badge, Card, ErrorState, LoadingState } from "../components/ui";

export const MriWorkspacePage: React.FC = () => {
  const [studies, setStudies] = useState<ImagingStudy[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sliceIndex, setSliceIndex] = useState(64);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setStudies(await api.getMriStudies());
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) return <LoadingState message="Loading MRI workspace..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
      <div className="lg:col-span-3">
        <Card
          title="Preoperative MRI Viewport"
          subtitle="Axial / Sagittal / Coronal multi-planar workspace (Phase 2 volume loader pending)"
          actions={<Badge tone="neutral">No Volume Loaded</Badge>}
        >
          <div className="flex h-96 flex-col items-center justify-center rounded border border-clinical-border bg-black/60 p-6 text-center">
            <div className="font-mono text-xs uppercase tracking-widest text-clinical-cyan">
              MRI Slice Canvas Ready
            </div>
            <p className="mt-2 max-w-md text-xs text-clinical-muted">
              NIfTI / DICOM preoperative MRI slice rendering and MRI AI segmentation overlay
              will be connected here in Phase 2 &amp; Phase 4.
            </p>
            <div className="mt-6 w-full max-w-sm">
              <div className="mb-1 flex justify-between font-mono text-[11px] text-clinical-muted">
                <span>Slice Index</span>
                <span>{sliceIndex} / 128</span>
              </div>
              <input
                type="range"
                min={1}
                max={128}
                value={sliceIndex}
                onChange={(e) => setSliceIndex(Number(e.target.value))}
                className="w-full accent-clinical-cyan"
              />
            </div>
          </div>
        </Card>
      </div>

      <div className="space-y-4">
        <Card title="MRI Studies" subtitle="Registered sequences">
          <div className="space-y-2 text-xs">
            {studies.map((s) => (
              <div
                key={s.id}
                className="rounded border border-clinical-border bg-clinical-panel p-2.5"
              >
                <div className="font-medium text-clinical-text">{s.sequence_name}</div>
                <div className="mt-1 flex items-center justify-between text-[11px] text-clinical-muted">
                  <span>Case #{s.case_id}</span>
                  <Badge tone={s.is_synthetic ? "warning" : "cyan"}>{s.data_source}</Badge>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
