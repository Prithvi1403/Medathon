import React, { useEffect, useState } from "react";
import { api, getApiErrorMessage } from "../services/api";
import type { AssessmentItem } from "../types/api";
import { Badge, Card, ErrorState, LoadingState, Table, type Column } from "../components/ui";

export const AssessmentPage: React.FC = () => {
  const [items, setItems] = useState<AssessmentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await api.getAssessments());
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) return <LoadingState message="Loading tumour assessments..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  const columns: Column<AssessmentItem>[] = [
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
      header: "2D Area (mm²)",
      render: (r) => (r.estimated_area_mm2 !== null ? r.estimated_area_mm2.toFixed(1) : "Uncalibrated"),
    },
    {
      key: "volume",
      header: "3D Volume (cm³)",
      render: (r) => (r.volume_cm3 !== null ? r.volume_cm3.toFixed(2) : "Requires 3D Volume"),
    },
    { key: "quality", header: "Image Quality", render: (r) => r.image_quality },
    { key: "uncertainty", header: "Uncertainty", render: (r) => r.model_uncertainty },
    {
      key: "review",
      header: "Review Status",
      render: (r) => <Badge tone="warning">{r.review_status}</Badge>,
    },
  ];

  return (
    <div className="space-y-4">
      <Card
        title="Tumour Assessment Panel"
        subtitle="Measurements are only displayed when spatially calibrated imaging and AI inference are available. Absence of detection does not prove absence of tumour."
      >
        <Table columns={columns} data={items} rowKey={(r) => r.id} />
        {items[0] && (
          <div className="mt-3 rounded border border-clinical-border bg-clinical-panel p-3 text-xs text-clinical-muted">
            <span className="font-semibold text-clinical-warning">Clinical Caveat: </span>
            {items[0].caveat_note}
          </div>
        )}
      </Card>
    </div>
  );
};
