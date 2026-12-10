import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  Aperture,
  ArrowRight,
  Box,
  Columns2,
  Radio,
  ScanLine,
} from "lucide-react";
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

const BENTO_MODULES = [
  {
    to: "/intraoperative",
    title: "Intraoperative iUS",
    desc: "Real-time simulated B-mode ultrasound streaming, frame stepping and margin contour overlays.",
    icon: Radio,
    dark: true,
  },
  {
    to: "/fluorescence",
    title: "Fluorescence Imaging",
    desc: "5-ALA / PpIX, Sodium Fluorescein and ICG margin inspection with ROI & SBR analysis.",
    icon: Aperture,
    dark: false,
  },
  {
    to: "/comparison",
    title: "MRI–iUS Comparison",
    desc: "Compare preoperative MRI and intraoperative ultrasound side by side with spatial guards.",
    icon: Columns2,
    dark: false,
  },
  {
    to: "/assessment",
    title: "Tumour Assessment",
    desc: "Frame-by-frame margin measurements, uncalibrated 2D pixel areas and uncertainty status.",
    icon: Activity,
    dark: false,
  },
  {
    to: "/mri",
    title: "MRI Workspace",
    desc: "Supporting preoperative multi-planar MRI review with window, level and overlays.",
    icon: ScanLine,
    dark: false,
  },
  {
    to: "/brain-twin",
    title: "3D Brain Twin",
    desc: "Supporting preoperative volumetric context derived from MRI segmentations.",
    icon: Box,
    dark: false,
  },
];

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
    <div className="space-y-16 pb-10">
      {/* Hero Section */}
      <section className="pt-8 text-center sm:pt-12">
        <div className="mb-5 inline-flex items-center gap-2 rounded-full bg-clinical-warning/10 px-3.5 py-1.5 text-[13px] font-semibold text-clinical-warning">
          Research prototype · Real-time intraoperative tumour margin system
        </div>
        <h1 className="text-4xl font-bold tracking-[-0.032em] text-clinical-text sm:text-6xl lg:text-[72px] lg:leading-[1.04]">
          Identify tumour margins.
          <br />
          <span className="apple-gradient-text">In real time during surgery.</span>
        </h1>
        <p className="mx-auto mt-5 max-w-[740px] text-lg leading-relaxed text-clinical-muted sm:text-[21px]">
          Intraoperative ultrasound streaming, optical fluorescence margin analysis and preoperative
          MRI — unified in one real-time surgical imaging workstation for clinician-led review.
        </p>
        <div className="mt-7 flex flex-wrap items-center justify-center gap-5">
          <Link to="/intraoperative">
            <Button size="lg" variant="primary">
              Open Intraoperative iUS
            </Button>
          </Link>
          <Link
            to="/fluorescence"
            className="text-[16.5px] font-normal text-clinical-cyan hover:underline"
          >
            Open Fluorescence Margins &rsaquo;
          </Link>
        </div>

        {/* Live 4-Stat Strip */}
        <div className="mt-14 grid grid-cols-2 gap-6 border-t border-clinical-border/70 pt-10 text-center sm:grid-cols-4">
          <div>
            <div className="text-3xl font-bold tracking-tight text-clinical-text sm:text-5xl">
              {cases.length}
            </div>
            <div className="mt-2 text-sm text-clinical-muted">
              Registered cases
              <br />
              in workstation store
            </div>
          </div>
          <div>
            <div className="text-3xl font-bold tracking-tight text-clinical-text sm:text-5xl">
              {models.length}
            </div>
            <div className="mt-2 text-sm text-clinical-muted">
              Separate MRI &amp; iUS
              <br />
              AI pipelines
            </div>
          </div>
          <div>
            <div className="text-3xl font-bold tracking-tight text-clinical-text sm:text-5xl">
              {timeline.length}
            </div>
            <div className="mt-2 text-sm text-clinical-muted">
              Recorded timeline
              <br />
              audit events
            </div>
          </div>
          <div>
            <div className="text-3xl font-bold tracking-tight text-clinical-text sm:text-5xl">
              {health?.status === "ok" ? "Online" : "Check"}
            </div>
            <div className="mt-2 text-sm text-clinical-muted">
              FastAPI &amp; SQLite
              <br />
              runtime status
            </div>
          </div>
        </div>
      </section>

      {/* Bento Modules Section */}
      <section>
        <div className="mx-auto mb-10 max-w-[780px] text-center">
          <h2 className="text-3xl font-bold tracking-[-0.028em] text-clinical-text sm:text-5xl">
            One workstation.
            <br />
            Every modality.
          </h2>
          <p className="mt-4 text-base text-clinical-muted sm:text-[19px]">
            Move from preoperative imaging to the operating field without losing context — each
            workspace preserves provenance, calibration status and safety guards.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          {BENTO_MODULES.map(({ to, title, desc, icon: Icon, dark }) => (
            <Link
              key={to}
              to={to}
              className={`group flex min-h-[224px] flex-col items-start rounded-[28px] p-8 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-xl ${
                dark
                  ? "bg-black text-[#f5f5f7] dark:bg-[#161617]"
                  : "bg-clinical-panel text-clinical-text"
              }`}
            >
              <div
                className={`mb-5 flex h-12 w-12 items-center justify-center rounded-full ${
                  dark
                    ? "bg-[#1d1d1f] text-[#2997ff]"
                    : "bg-clinical-surface text-clinical-cyan shadow-sm"
                }`}
              >
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="text-2xl font-semibold tracking-tight">{title}</h3>
              <p
                className={`mt-2 max-w-[420px] text-[15.5px] leading-relaxed ${
                  dark ? "text-[#a1a1a6]" : "text-clinical-muted"
                }`}
              >
                {desc}
              </p>
              <ArrowRight
                className={`mt-auto pt-5 h-9 w-5 transition-transform group-hover:translate-x-1 ${
                  dark ? "text-[#2997ff]" : "text-clinical-cyan"
                }`}
              />
            </Link>
          ))}
        </div>
      </section>

      {/* Dark Contrast Statement Card */}
      <section className="rounded-[32px] bg-black px-6 py-14 text-center text-[#f5f5f7] dark:bg-[#161617] sm:px-14 sm:py-20">
        <h2 className="text-3xl font-bold tracking-[-0.026em] sm:text-5xl">
          Human in the loop.
          <br />
          Always.
        </h2>
        <p className="mx-auto mt-4 max-w-[660px] text-base leading-relaxed text-[#a1a1a6] sm:text-[18.5px]">
          All AI outputs and reference annotations remain subject to clinician inspection. Every
          acceptance, edit, rejection or flag is logged with full provenance.
        </p>
        <div className="mt-7">
          <Link to="/review" className="text-[17px] text-[#2997ff] hover:underline">
            Open Clinician Review &rsaquo;
          </Link>
        </div>
      </section>

      {/* Live Status, Timeline & AI Registry */}
      <section className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="space-y-5 lg:col-span-5">
          <Card title="Workstation Status" subtitle="Backend & runtime environment">
            <dl className="divide-y divide-clinical-border text-[14.5px]">
              <div className="flex items-center justify-between py-3">
                <dt className="text-clinical-muted">API Service</dt>
                <dd>
                  <StatusIndicator state="online" label={health?.status ?? "unknown"} />
                </dd>
              </div>
              <div className="flex items-center justify-between py-3">
                <dt className="text-clinical-muted">SQLite Store</dt>
                <dd className="font-mono text-clinical-text">{health?.database}</dd>
              </div>
              <div className="flex items-center justify-between py-3">
                <dt className="text-clinical-muted">Environment</dt>
                <dd className="font-mono text-clinical-cyan">{health?.environment}</dd>
              </div>
              <div className="flex items-center justify-between py-3">
                <dt className="text-clinical-muted">iUS Input</dt>
                <dd className="text-clinical-text">Simulated (no hardware)</dd>
              </div>
            </dl>
          </Card>

          <Card
            title="Registered Cases"
            subtitle="Patient case store"
            actions={<Badge tone="cyan">{cases.length} total</Badge>}
          >
            <p className="mb-4 text-[14.5px] leading-relaxed text-clinical-muted">
              Open Patient Cases to inspect available datasets, create a new case, or upload
              preoperative DICOM/NIfTI imaging.
            </p>
            <Link to="/cases">
              <Button size="sm" variant="secondary">
                Open Patient Cases
              </Button>
            </Link>
          </Card>
        </div>

        <div className="lg:col-span-7">
          <Card
            title="Recent Timeline"
            subtitle="Latest recorded workstation events"
            actions={
              <Link to="/timeline" className="text-sm text-clinical-cyan hover:underline">
                View all &rsaquo;
              </Link>
            }
          >
            {timeline.length === 0 ? (
              <p className="py-6 text-center text-sm text-clinical-muted">
                No timeline events recorded yet.
              </p>
            ) : (
              <div className="space-y-3">
                {timeline.slice(0, 4).map((ev) => (
                  <div
                    key={ev.id}
                    className="flex items-start justify-between gap-3 rounded-2xl bg-clinical-panel p-4"
                  >
                    <div>
                      <h4 className="text-[15px] font-semibold text-clinical-text">{ev.title}</h4>
                      <p className="mt-0.5 text-[13.5px] text-clinical-muted">{ev.description}</p>
                    </div>
                    <Badge tone="cyan">{ev.event_type}</Badge>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>

        <div className="lg:col-span-12">
          <Card
            title="AI Model Registry"
            subtitle="Separate MRI and Ultrasound pipelines — weights verified at startup"
          >
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {models.map((m) => (
                <div
                  key={m.id}
                  className="flex items-center justify-between gap-3 rounded-2xl bg-clinical-panel p-4"
                >
                  <div>
                    <div className="font-mono text-[14.5px] font-semibold text-clinical-text">
                      {m.model_name}
                    </div>
                    <div className="mt-0.5 text-[13px] text-clinical-muted">
                      {m.input_modality} · v{m.model_version}
                    </div>
                  </div>
                  <Badge tone={m.inference_mode === "trained_checkpoint" ? "success" : "neutral"}>
                    {m.inference_mode}
                  </Badge>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </section>
    </div>
  );
};
