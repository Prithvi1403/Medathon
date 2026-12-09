import React, { useEffect, useState } from "react";
import { api, getApiErrorMessage } from "../services/api";
import type { TimelineEventItem } from "../types/api";
import { Badge, Card, ErrorState, LoadingState, Table, type Column } from "../components/ui";

export const TimelinePage: React.FC = () => {
  const [events, setEvents] = useState<TimelineEventItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setEvents(await api.getTimeline());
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
      header: "Type",
      render: (r) => <Badge tone="cyan">{r.event_type}</Badge>,
    },
    { key: "title", header: "Event", render: (r) => r.title },
    { key: "description", header: "Details", render: (r) => r.description },
    { key: "actor", header: "Actor", render: (r) => r.actor },
  ];

  return (
    <Card
      title="Surgical Imaging & Audit Timeline"
      subtitle="Chronological history of case creation, imaging studies, AI runs, and clinician reviews"
    >
      <Table columns={columns} data={events} rowKey={(r) => r.id} />
    </Card>
  );
};
