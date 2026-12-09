import React, { useEffect, useState } from "react";
import { api, getApiErrorMessage } from "../services/api";
import type { ImagingStudy, UltrasoundAdaptersResponse } from "../types/api";
import { Badge, Button, Card, ErrorState, LoadingState } from "../components/ui";

export const IntraoperativePage: React.FC = () => {
  const [adapters, setAdapters] = useState<UltrasoundAdaptersResponse | null>(null);
  const [studies, setStudies] = useState<ImagingStudy[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [a, s] = await Promise.all([
        api.getUltrasoundAdapters(),
        api.getUltrasoundStudies(),
      ]);
      setAdapters(a);
      setStudies(s);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) return <LoadingState message="Loading intraoperative ultrasound workspace..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <div className="lg:col-span-2">
        <Card
          title="Intraoperative Ultrasound (iUS) Stream"
          subtitle="Software-only simulation architecture — no physical ultrasound probe connected"
          actions={<Badge tone="warning">Hardware: Not Connected</Badge>}
        >
          <div className="flex h-80 flex-col items-center justify-center rounded border border-clinical-border bg-black/70 p-6 text-center">
            <div className="font-mono text-xs uppercase tracking-widest text-clinical-cyan">
              SimulatedInputAdapter Ready
            </div>
            <p className="mt-2 max-w-md text-xs text-clinical-muted">
              Phase 3 will connect recorded ultrasound sequences for continuous playback,
              pause/resume, frame stepping, and dedicated 2D U-Net inference.
            </p>
            <div className="mt-4 flex gap-2">
              <Button size="sm" disabled>
                Play
              </Button>
              <Button size="sm" disabled>
                Pause
              </Button>
              <Button size="sm" disabled>
                Step Frame
              </Button>
            </div>
          </div>
        </Card>
      </div>

      <div className="space-y-4">
        <Card title="Input Adapter Architecture" subtitle={`Active: ${adapters?.active_adapter}`}>
          <div className="space-y-2.5 text-xs">
            {adapters?.adapters.map((ad) => (
              <div
                key={ad.name}
                className="rounded border border-clinical-border bg-clinical-panel p-2.5"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-clinical-text">{ad.name}</span>
                  <Badge tone="neutral">{ad.status}</Badge>
                </div>
                <p className="mt-1 text-[11px] text-clinical-muted">{ad.description}</p>
              </div>
            ))}
          </div>
        </Card>

        <Card title="Registered iUS Studies" subtitle="Synthetic placeholders">
          <div className="space-y-2 text-xs">
            {studies.map((s) => (
              <div
                key={s.id}
                className="rounded border border-clinical-border bg-clinical-panel p-2.5"
              >
                <div className="font-medium text-clinical-text">{s.sequence_name}</div>
                <div className="mt-1 text-[11px] text-clinical-muted">{s.data_source}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
