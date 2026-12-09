import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, getApiErrorMessage } from "../services/api";
import type {
  AIModelInfo,
  HealthStatus,
  PatientCase,
  TimelineEventItem,
} from "../types/api";
import {
  Badge,
  Button,
  Card,
  ErrorState,
  LoadingState,
  StatusIndicator,
} from "../components/ui";

export const DashboardPage: React.FC = () => {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [cases, setCases] = useState<PatientCase[]>([]);
  const [models, setModels] = useState<AIModelInfo[]>([]);
  const [timeline, setTimeline] = useState<TimelineEventItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, c, m, t] = await Promise.all([
        api.getHealth(),
        api.getCases(),
        api.getAiModels(),
        api.getTimeline(),
      ]);
      setHealth(h);
      setCases(c);
      setModels(m);
      setTimeline(t);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  if (loading) return <LoadingState message="Connecting to TumorTwin 4D workstation backend..." />;
  if (error) return <ErrorState message={error} onRetry={loadData} />;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Card title="System Status" subtitle="Backend & database health">
          <div className="space-y-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-clinical-muted">API Service</span>
              <StatusIndicator state="online" label={health?.status ?? "unknown"} />
            </div>
            <div className="flex items-center justify-between">
              <span className="text-clinical-muted">SQLite Store</span>
              <span className="font-mono text-clinical-text">{health?.database}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-clinical-muted">Environment</span>
              <span className="font-mono text-clinical-cyan">{health?.environment}</span>
            </div>
          </div>
        </Card>

        <Card title="Registered Cases" subtitle="Synthetic demonstration dataset">
          <div className="flex items-baseline justify-between">
            <span className="font-mono text-2xl font-semibold text-clinical-text">
              {cases.length}
            </span>
            <Badge tone="warning">Synthetic Demo Only</Badge>
          </div>
          <p className="mt-2 text-xs text-clinical-muted">
            All Phase 1 cases contain synthetic metadata for workstation verification.
          </p>
          <div className="mt-3">
            <Link to="/cases">
              <Button size="sm" variant="primary">
                Open Patient Cases
              </Button>
            </Link>
          </div>
        </Card>

        <Card title="AI Model Registry" subtitle="Separate MRI & iUS pipelines">
          <div className="space-y-2 text-xs">
            {models.map((m) => (
              <div
                key={m.id}
                className="flex items-center justify-between rounded border border-clinical-border bg-clinical-panel px-2.5 py-1.5"
              >
                <div>
                  <div className="font-mono text-clinical-text">{m.model_name}</div>
                  <div className="text-[11px] text-clinical-muted">{m.input_modality}</div>
                </div>
                <Badge tone="neutral">{m.inference_mode}</Badge>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card
          title="Workstation Modules"
          subtitle="Direct access to imaging, 3D twin, and review workspaces"
        >
          <div className="grid grid-cols-2 gap-2.5">
            <Link to="/mri">
              <Button className="w-full justify-start" variant="secondary">
                MRI Workspace
              </Button>
            </Link>
            <Link to="/brain-twin">
              <Button className="w-full justify-start" variant="secondary">
                3D Brain Twin
              </Button>
            </Link>
            <Link to="/intraoperative">
              <Button className="w-full justify-start" variant="secondary">
                Intraoperative iUS
              </Button>
            </Link>
            <Link to="/comparison">
              <Button className="w-full justify-start" variant="secondary">
                MRI–iUS Comparison
              </Button>
            </Link>
            <Link to="/assessment">
              <Button className="w-full justify-start" variant="secondary">
                Tumour Assessment
              </Button>
            </Link>
            <Link to="/review">
              <Button className="w-full justify-start" variant="secondary">
                Clinician Review
              </Button>
            </Link>
          </div>
        </Card>

        <Card
          title="Recent Surgical Timeline"
          subtitle="Latest recorded workstation events"
          actions={
            <Link to="/timeline">
              <Button size="sm" variant="ghost">
                View All
              </Button>
            </Link>
          }
        >
          <div className="space-y-2">
            {timeline.slice(0, 4).map((ev) => (
              <div
                key={ev.id}
                className="flex items-start justify-between gap-3 rounded border border-clinical-border bg-clinical-panel px-3 py-2 text-xs"
              >
                <div>
                  <div className="font-medium text-clinical-text">{ev.title}</div>
                  <div className="mt-0.5 text-clinical-muted">{ev.description}</div>
                </div>
                <Badge tone="cyan">{ev.event_type}</Badge>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
