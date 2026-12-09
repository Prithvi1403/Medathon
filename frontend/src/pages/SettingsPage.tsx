import React, { useEffect, useState } from "react";
import { api, getApiErrorMessage } from "../services/api";
import type { AIModelInfo, HealthStatus } from "../types/api";
import { Badge, Card, ErrorState, LoadingState, Table, type Column } from "../components/ui";

export const SettingsPage: React.FC = () => {
  const [models, setModels] = useState<AIModelInfo[]>([]);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [m, h] = await Promise.all([api.getAiModels(), api.getHealth()]);
      setModels(m);
      setHealth(h);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) return <LoadingState message="Loading model registry and system settings..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  const columns: Column<AIModelInfo>[] = [
    { key: "model_name", header: "Model", render: (r) => <span className="font-mono text-clinical-cyan">{r.model_name}</span> },
    { key: "model_version", header: "Version", render: (r) => r.model_version },
    { key: "input_modality", header: "Modality", render: (r) => <Badge tone="blue">{r.input_modality}</Badge> },
    { key: "status", header: "Status", render: (r) => <Badge tone="neutral">{r.status}</Badge> },
    { key: "training_status", header: "Training", render: (r) => r.training_status },
    { key: "inference_mode", header: "Mode", render: (r) => <Badge tone="warning">{r.inference_mode}</Badge> },
  ];

  return (
    <div className="space-y-4">
      <Card
        title="AI Model Registry"
        subtitle="MRI and Ultrasound models are strictly separated pipelines. MRI weights are never reused for ultrasound."
      >
        <Table columns={columns} data={models} rowKey={(r) => r.id} />
      </Card>

      <Card title="Workstation Environment" subtitle="Runtime configuration & safety notice">
        <div className="space-y-2 text-xs text-clinical-muted">
          <div>
            Service: <span className="font-mono text-clinical-text">{health?.service} v{health?.version}</span>
          </div>
          <div>
            Database: <span className="font-mono text-clinical-text">{health?.database}</span>
          </div>
          <div className="rounded border border-clinical-warning/30 bg-clinical-warning/10 p-3 text-clinical-warning">
            {health?.prototype_notice}
          </div>
        </div>
      </Card>
    </div>
  );
};
