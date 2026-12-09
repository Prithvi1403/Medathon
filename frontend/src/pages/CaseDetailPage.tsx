import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { api, getApiErrorMessage } from "../services/api";
import type { PatientCaseDetail, StudyMetadataResponse } from "../types/api";
import { Badge, Button, Card, ErrorState, LoadingState } from "../components/ui";

export const CaseDetailPage: React.FC = () => {
  const { caseId } = useParams<{ caseId: string }>();
  const [detail, setDetail] = useState<PatientCaseDetail | null>(null);
  const [studyMeta, setStudyMeta] = useState<Record<number, StudyMetadataResponse>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    if (!caseId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await api.getCaseDetail(caseId);
      setDetail(data);

      const metaEntries = await Promise.all(
        data.studies.map(async (s) => {
          const meta =
            s.modality === "MRI"
              ? await api.getMriMetadata(s.id)
              : await api.getUltrasoundMetadata(s.id);
          return [s.id, meta] as const;
        })
      );
      setStudyMeta(Object.fromEntries(metaEntries));
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, [caseId]);

  if (loading) return <LoadingState message="Loading case overview and imaging metadata..." />;
  if (error || !detail) return <ErrorState message={error ?? "Case not found"} onRetry={load} />;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <Link to="/cases">
          <Button size="sm" variant="ghost">
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Patient Cases
          </Button>
        </Link>
        <div className="flex items-center gap-2">
          <Badge tone={detail.is_synthetic ? "warning" : "cyan"}>{detail.data_source}</Badge>
          <Badge tone="neutral">{detail.status}</Badge>
        </div>
      </div>

      <Card
        title={`${detail.case_code} — ${detail.display_name}`}
        subtitle={`Primary Region: ${detail.primary_region}`}
      >
        <p className="text-xs leading-relaxed text-clinical-muted">{detail.clinical_summary}</p>
        {detail.is_synthetic && (
          <div className="mt-3 rounded border border-clinical-warning/30 bg-clinical-warning/10 p-2.5 text-xs text-clinical-warning">
            Synthetic Demonstration Case: Metadata and phantom imaging files are for software
            verification only and do not represent a real patient.
          </div>
        )}
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card title="Imaging Studies & Data Availability" subtitle="Verified file & metadata status">
          <div className="space-y-3 text-xs">
            {detail.studies.map((s) => {
              const meta = studyMeta[s.id];
              return (
                <div
                  key={s.id}
                  className="rounded border border-clinical-border bg-clinical-panel p-3"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-clinical-text">{s.sequence_name}</span>
                    <div className="flex gap-1.5">
                      <Badge tone="blue">{s.modality}</Badge>
                      <Badge tone={meta?.data_available ? "success" : "neutral"}>
                        {meta?.data_available ? "File Loaded" : "Metadata Only"}
                      </Badge>
                    </div>
                  </div>
                  <div className="mt-2 grid grid-cols-2 gap-1 font-mono text-[11px] text-clinical-muted">
                    <div>Format: {meta?.format ?? "—"}</div>
                    <div>Dimensions: {meta?.dimensions ?? s.dimensions ?? "—"}</div>
                    <div>Spacing: {meta?.voxel_spacing_mm ?? s.voxel_spacing_mm ?? "—"}</div>
                    <div>Source: {s.data_source}</div>
                  </div>
                </div>
              );
            })}
          </div>
        </Card>

        <Card title="Case Demonstration Timeline" subtitle="Chronological imaging & audit events">
          <div className="space-y-2 text-xs">
            {detail.timeline_events.map((ev) => (
              <div
                key={ev.id}
                className="rounded border border-clinical-border bg-clinical-panel p-2.5"
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium text-clinical-text">{ev.title}</span>
                  <Badge tone="cyan">{ev.event_type}</Badge>
                </div>
                <p className="mt-1 text-clinical-muted">{ev.description}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
