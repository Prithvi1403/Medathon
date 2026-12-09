import React, { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api, getApiErrorMessage } from "../services/api";
import type { AssessmentItem, FrameAssessmentResponse } from "../types/api";
import {
  Badge,
  Button,
  Card,
  ErrorState,
  LoadingState,
  Table,
  type Column,
} from "../components/ui";

export const AssessmentPage: React.FC = () => {
  const [items, setItems] = useState<AssessmentItem[]>([]);
  const [frameData, setFrameData] = useState<FrameAssessmentResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [caseAssessments, frames] = await Promise.all([
        api.getAssessments(),
        api.getFrameAssessments(),
      ]);
      setItems(caseAssessments);
      setFrameData(frames);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) return <LoadingState message="Loading tumour assessment engine..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  const latest = frameData?.latest;
  const temporal = frameData?.temporal_comparison;

  const caseColumns: Column<AssessmentItem>[] = [
    { key: "modality", header: "Modality", render: (r) => <Badge tone="cyan">{r.modality}</Badge> },
    {
      key: "detected",
      header: "Suspected Region",
      render: (r) =>
        r.suspected_region_detected === null
          ? "Unassessed"
          : r.suspected_region_detected
            ? "Detected"
            : "Not Detected",
    },
    {
      key: "area",
      header: "Physical Area (mm²)",
      render: (r) => (r.estimated_area_mm2 !== null ? r.estimated_area_mm2.toFixed(1) : "Uncalibrated"),
    },
    {
      key: "volume",
      header: "3D Volume (cm³)",
      render: (r) => (r.volume_cm3 !== null ? r.volume_cm3.toFixed(2) : "Unavailable (2D/Uncalibrated)"),
    },
    { key: "quality", header: "Image Quality", render: (r) => r.image_quality },
    { key: "uncertainty", header: "Uncertainty", render: (r) => r.model_uncertainty },
    {
      key: "review",
      header: "Review Status",
      render: (r) => <Badge tone="warning">{r.review_status}</Badge>,
    },
  ];

  const temporalColumns: Column<NonNullable<typeof temporal>["entries"][number]>[] = [
    { key: "seq", header: "#", render: (r) => <span className="font-mono">{r.sequence_order}</span> },
    { key: "frame", header: "Source Frame", render: (r) => <span className="font-mono text-clinical-cyan">{r.source_frame}</span> },
    { key: "px", header: "Pixel Area (px²)", render: (r) => <span className="font-mono">{r.pixel_area}</span> },
    {
      key: "delta",
      header: "Delta (px²)",
      render: (r) => (
        <span className="font-mono">
          {r.delta_pixel_area === null ? "—" : r.delta_pixel_area > 0 ? `+${r.delta_pixel_area}` : r.delta_pixel_area}
        </span>
      ),
    },
    {
      key: "pct",
      header: "Seg Change (%)",
      render: (r) => (
        <span className="font-mono">
          {r.pct_change_segmentation_area === null ? "—" : `${r.pct_change_segmentation_area}%`}
        </span>
      ),
    },
    { key: "det", header: "Detection Status", render: (r) => r.detection_label },
    { key: "qual", header: "Quality", render: (r) => <Badge tone="neutral">{r.image_quality}</Badge> },
  ];

  return (
    <div className="space-y-4">
      <Card
        title="Latest Intraoperative Frame Assessment"
        subtitle="Calibrated physical metrics are shown only when valid spatial calibration exists. Absence of detection does not prove absence of tumour."
        actions={
          <Button size="sm" variant="secondary" onClick={load}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        }
      >
        {latest ? (
          <div className="space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Badge
                  tone={
                    latest.detection_status === "suspected_tumour_region_detected"
                      ? "warning"
                      : latest.detection_status === "no_region_detected_in_frame"
                        ? "neutral"
                        : "danger"
                  }
                >
                  {latest.detection_label}
                </Badge>
                <Badge tone="warning">{latest.review_status}</Badge>
                {latest.is_synthetic && <Badge tone="warning">Synthetic Demo</Badge>}
              </div>
              <span className="font-mono text-[11px] text-clinical-muted">
                {latest.source_frame} • {new Date(latest.timestamp_iso).toLocaleString()}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <div className="rounded border border-clinical-border bg-clinical-panel p-3">
                <div className="text-[11px] text-clinical-muted">Estimated Area</div>
                <div className="mt-1 font-mono text-sm font-semibold text-clinical-text">
                  {latest.pixel_area} px²
                </div>
                <div className="mt-0.5 text-[11px] text-clinical-muted">
                  {latest.physical_area_mm2 !== null
                    ? `${latest.physical_area_mm2} mm²`
                    : "Physical: Uncalibrated"}
                </div>
              </div>

              <div className="rounded border border-clinical-border bg-clinical-panel p-3">
                <div className="text-[11px] text-clinical-muted">Region Dimensions</div>
                <div className="mt-1 font-mono text-sm font-semibold text-clinical-text">
                  {latest.pixel_dimensions}
                </div>
                <div className="mt-0.5 text-[11px] text-clinical-muted">
                  {latest.physical_dimensions_mm ?? "Physical: Uncalibrated"}
                </div>
              </div>

              <div className="rounded border border-clinical-border bg-clinical-panel p-3">
                <div className="text-[11px] text-clinical-muted">Volume Availability</div>
                <div className="mt-1 font-mono text-sm font-semibold text-clinical-warning">
                  {latest.volume_cm3 !== null ? `${latest.volume_cm3} cm³` : "Unavailable"}
                </div>
                <div className="mt-0.5 text-[11px] text-clinical-muted">
                  {latest.volume_availability}
                </div>
              </div>

              <div className="rounded border border-clinical-border bg-clinical-panel p-3">
                <div className="text-[11px] text-clinical-muted">Quality &amp; Model</div>
                <div className="mt-1 font-mono text-sm font-semibold text-clinical-cyan">
                  {latest.image_quality}
                </div>
                <div className="mt-0.5 text-[11px] text-clinical-muted">
                  {latest.uncertainty} • v{latest.model_version}
                </div>
              </div>
            </div>

            <div className="rounded border border-clinical-border bg-clinical-panel p-2.5 text-clinical-muted">
              <strong className="text-clinical-warning">Caveat: </strong>
              {latest.caveat}
            </div>
          </div>
        ) : (
          <p className="text-xs text-clinical-muted">
            No processed ultrasound frames yet. Open <strong>Intraoperative iUS</strong> to stream or
            step through frames.
          </p>
        )}
      </Card>

      <Card
        title="Temporal Frame Comparison"
        subtitle="Segmentation changes across ordered frames (spatial correspondence between frames is not assumed)"
        actions={<Badge tone="warning">Spatial Correspondence: Unknown</Badge>}
      >
        <Table
          columns={temporalColumns}
          data={temporal?.entries ?? []}
          rowKey={(r) => `${r.sequence_order}-${r.source_frame}`}
          emptyMessage="No temporal frame records yet."
        />
        {temporal?.caveat && (
          <div className="mt-3 rounded border border-clinical-warning/30 bg-clinical-warning/10 p-2.5 text-xs text-clinical-warning">
            {temporal.caveat}
          </div>
        )}
      </Card>

      <Card title="Case-Level Assessments" subtitle="Summary across MRI and Ultrasound studies">
        <Table columns={caseColumns} data={items} rowKey={(r) => r.id} />
      </Card>
    </div>
  );
};
