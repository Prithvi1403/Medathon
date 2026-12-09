import React, { useEffect, useState } from "react";
import { api, getApiErrorMessage } from "../services/api";
import type { ComparisonResponse, PatientCase } from "../types/api";
import { Badge, Button, Card, ErrorState, LoadingState } from "../components/ui";

export const ComparisonPage: React.FC = () => {
  const [cases, setCases] = useState<PatientCase[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<number | null>(null);
  const [data, setData] = useState<ComparisonResponse | null>(null);
  const [showMriOverlay, setShowMriOverlay] = useState(true);
  const [showUsOverlay, setShowUsOverlay] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getCases()
      .then((list) => {
        setCases(list);
        const tt001 = list.find((c) => c.case_code === "TT-001");
        setSelectedCaseId(tt001 ? tt001.id : list[0]?.id ?? null);
      })
      .catch((err) => {
        setError(getApiErrorMessage(err));
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    if (selectedCaseId === null) return;
    let mounted = true;
    setLoading(true);
    setError(null);
    api
      .getComparison(selectedCaseId)
      .then((res) => {
        if (mounted) {
          setData(res);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (mounted) {
          setError(getApiErrorMessage(err));
          setLoading(false);
        }
      });
    return () => {
      mounted = false;
    };
  }, [selectedCaseId]);

  if (loading) return <LoadingState message="Loading MRI-Ultrasound comparison..." />;
  if (error) return <ErrorState message={error} />;

  const aligned = Boolean(data?.registration.spatial_correspondence_established);

  return (
    <div className="space-y-4">
      <Card
        title="MRI – Ultrasound Side-by-Side Comparison"
        subtitle="Separate views are shown when spatial correspondence between 3D MRI and 2D iUS is unavailable."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {data && (
              <Badge tone={data.is_synthetic ? "warning" : "cyan"}>{data.data_source}</Badge>
            )}
            <Badge tone={aligned ? "success" : "warning"}>
              {aligned ? "Spatial Mapping Established" : "Alignment Unavailable"}
            </Badge>
            <select
              aria-label="Select Case for Comparison"
              value={selectedCaseId ?? ""}
              onChange={(e) => setSelectedCaseId(Number(e.target.value))}
              className="rounded border border-clinical-borderStrong bg-clinical-bg px-2.5 py-1 text-xs text-clinical-text"
            >
              {cases.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.case_code} — {c.display_name}
                </option>
              ))}
            </select>
          </div>
        }
      >
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="rounded border border-clinical-border bg-black/70 p-3">
            <div className="mb-2 flex items-center justify-between">
              <span className="font-mono text-xs uppercase text-clinical-cyan">
                Preoperative MRI {data?.mri ? `(${data.mri.sequence_name})` : ""}
              </span>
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
            {data?.mri ? (
              <div className="relative mx-auto flex h-64 w-64 items-center justify-center overflow-hidden rounded border border-clinical-border bg-black">
                <img
                  src={`data:image/png;base64,${data.mri.image_png_base64}`}
                  alt="Preoperative MRI"
                  className="h-full w-full object-contain"
                />
                {showMriOverlay && data.mri.overlay_png_base64 && (
                  <img
                    src={`data:image/png;base64,${data.mri.overlay_png_base64}`}
                    alt="MRI Segmentation"
                    className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                  />
                )}
              </div>
            ) : (
              <div className="flex h-64 items-center justify-center text-xs text-clinical-muted">
                No preoperative MRI volume available for {data?.case_code}.
              </div>
            )}
          </div>

          <div className="rounded border border-clinical-border bg-black/70 p-3">
            <div className="mb-2 flex items-center justify-between">
              <span className="font-mono text-xs uppercase text-clinical-blue">
                Intraoperative iUS {data?.ultrasound ? `(${data.ultrasound.sequence_name})` : ""}
              </span>
              {data?.ultrasound?.overlay_png_base64 && (
                <Button
                  size="sm"
                  variant={showUsOverlay ? "primary" : "secondary"}
                  onClick={() => setShowUsOverlay((v) => !v)}
                >
                  {showUsOverlay ? "Seg: ON" : "Seg: OFF"}
                </Button>
              )}
            </div>
            {data?.ultrasound ? (
              <div className="relative mx-auto flex h-64 w-64 items-center justify-center overflow-hidden rounded border border-clinical-border bg-black">
                <img
                  src={`data:image/png;base64,${data.ultrasound.image_png_base64}`}
                  alt="Intraoperative Ultrasound"
                  className="h-full w-full object-contain"
                />
                {showUsOverlay && data.ultrasound.overlay_png_base64 && (
                  <img
                    src={`data:image/png;base64,${data.ultrasound.overlay_png_base64}`}
                    alt="Ultrasound Segmentation"
                    className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                  />
                )}
              </div>
            ) : (
              <div className="flex h-64 items-center justify-center text-xs text-clinical-muted">
                No intraoperative ultrasound frame available for {data?.case_code}.
              </div>
            )}
          </div>
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card title="Spatial Registration & 3D Twin Guard" subtitle="SimpleITK correspondence status">
          <div className="space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-clinical-muted">Registration Status</span>
              <Badge tone={aligned ? "success" : "warning"}>{data?.registration.status}</Badge>
            </div>
            <div className="flex justify-between">
              <span className="text-clinical-muted">Registration Quality</span>
              <span className="font-mono">{data?.registration.quality}</span>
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

        <Card title="Available Measurements" subtitle="Uncalibrated 2D metrics are never projected to 3D">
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
              <span className="text-clinical-muted">Latest iUS Dimensions</span>
              <span className="font-mono">
                {data?.measurements.latest_ius_dimensions ?? "Not yet assessed"}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-clinical-muted">Latest iUS Quality</span>
              <span className="font-mono">
                {data?.measurements.latest_ius_quality ?? "Unassessed"}
              </span>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
};
