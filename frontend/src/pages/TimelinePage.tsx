import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowUpDown } from "lucide-react";
import { api, getApiErrorMessage } from "../services/api";
import type { PatientCase, TimelineEventItem } from "../types/api";
import {
  Badge,
  Button,
  Card,
  ErrorState,
  LoadingState,
  Table,
  type Column,
} from "../components/ui";

const eventRouteMap: Record<string, { to: string; label: string }> = {
  case_created: { to: "/cases", label: "Cases" },
  mri_loaded: { to: "/mri", label: "MRI Workspace" },
  ai_run: { to: "/mri", label: "AI View" },
  "3d_model_loaded": { to: "/brain-twin", label: "3D Brain Twin" },
  ultrasound_input_started: { to: "/intraoperative", label: "Intraoperative iUS" },
  us_frame: { to: "/intraoperative", label: "Intraoperative iUS" },
  prediction_reviewed: { to: "/review", label: "Clinician Review" },
  segmentation_edited: { to: "/review", label: "Clinician Review" },
  assessment_approved: { to: "/assessment", label: "Assessment" },
  review: { to: "/review", label: "Clinician Review" },
};

export const TimelinePage: React.FC = () => {
  const [events, setEvents] = useState<TimelineEventItem[]>([]);
  const [cases, setCases] = useState<PatientCase[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string>("all");
  const [ascending, setAscending] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [evList, caseList] = await Promise.all([api.getTimeline(), api.getCases()]);
      setEvents(evList);
      setCases(caseList);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) return <LoadingState message="Loading surgical imaging timeline..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  const filtered = events.filter((e) =>
    selectedCaseId === "all" ? true : e.case_id === Number(selectedCaseId)
  );
  const ordered = ascending ? [...filtered].reverse() : filtered;

  const columns: Column<TimelineEventItem>[] = [
    {
      key: "occurred_at",
      header: "Timestamp",
      render: (r) => (
        <span className="font-mono text-[11px] text-clinical-muted">
          {new Date(r.occurred_at).toLocaleString()}
        </span>
      ),
    },
    {
      key: "event_type",
      header: "Event Type",
      render: (r) => <Badge tone="cyan">{r.event_type}</Badge>,
    },
    { key: "title", header: "Event", render: (r) => r.title },
    { key: "description", header: "Details", render: (r) => r.description },
    { key: "actor", header: "Actor", render: (r) => r.actor },
    {
      key: "nav",
      header: "Module",
      render: (r) => {
        const dest = eventRouteMap[r.event_type] ?? { to: "/", label: "Dashboard" };
        return (
          <Link to={dest.to}>
            <Button size="sm" variant="ghost">
              {dest.label}
            </Button>
          </Link>
        );
      },
    },
  ];

  return (
    <Card
      title="Surgical Imaging & Audit Timeline"
      subtitle="Chronological navigation across case setup, MRI, 3D Brain Twin, simulated iUS, AI runs, and clinician reviews"
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter Timeline by Case"
            value={selectedCaseId}
            onChange={(e) => setSelectedCaseId(e.target.value)}
            className="rounded border border-clinical-borderStrong bg-clinical-bg px-2.5 py-1 text-xs text-clinical-text"
          >
            <option value="all">All Cases</option>
            {cases.map((c) => (
              <option key={c.id} value={String(c.id)}>
                {c.case_code}
              </option>
            ))}
          </select>
          <Button size="sm" variant="secondary" onClick={() => setAscending((a) => !a)}>
            <ArrowUpDown className="h-3.5 w-3.5" />
            {ascending ? "Chronological (Oldest First)" : "Newest First"}
          </Button>
        </div>
      }
    >
      <Table columns={columns} data={ordered} rowKey={(r) => r.id} />
    </Card>
  );
};
