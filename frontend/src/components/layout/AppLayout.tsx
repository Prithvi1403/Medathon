import React, { useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { api } from "../../services/api";
import type { HealthStatus } from "../../types/api";
import { TopBar } from "./TopBar";

const routeTitles: Record<string, string> = {
  "/": "Overview — TumorTwin 4D",
  "/cases": "Patient Cases — TumorTwin 4D",
  "/mri": "MRI Workspace — TumorTwin 4D",
  "/brain-twin": "3D Brain Twin — TumorTwin 4D",
  "/intraoperative": "Intraoperative iUS — TumorTwin 4D",
  "/fluorescence": "Fluorescence Imaging — TumorTwin 4D",
  "/assessment": "AI Assessment — TumorTwin 4D",
  "/comparison": "MRI–iUS Comparison — TumorTwin 4D",
  "/review": "Clinician Review — TumorTwin 4D",
  "/timeline": "Surgical Timeline — TumorTwin 4D",
  "/settings": "Settings & Models — TumorTwin 4D",
};

export const AppLayout: React.FC = () => {
  const location = useLocation();
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthError, setHealthError] = useState(false);

  useEffect(() => {
    document.title = routeTitles[location.pathname] ?? "TumorTwin 4D";
  }, [location.pathname]);

  useEffect(() => {
    let mounted = true;
    api
      .getHealth()
      .then((data) => {
        if (mounted) {
          setHealth(data);
          setHealthError(false);
        }
      })
      .catch(() => {
        if (mounted) setHealthError(true);
      });
    return () => {
      mounted = false;
    };
  }, [location.pathname]);

  return (
    <div className="flex min-h-screen flex-col bg-clinical-bg text-clinical-text">
      <TopBar health={health} healthError={healthError} />

      <main className="mx-auto w-full max-w-[1720px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
        <Outlet />
      </main>

      <footer className="border-t border-clinical-border/60 bg-clinical-panel px-4 py-6 text-xs text-clinical-muted sm:px-6 lg:px-8">
        <div className="mx-auto w-full max-w-[1720px] space-y-2">
          <p className="leading-relaxed">
            TumorTwin 4D is a software-only research and demonstration prototype. It is not a
            validated medical device and must not be used for diagnosis, treatment planning, or
            clinical decision-making.
          </p>
          <div className="flex flex-wrap gap-x-6 gap-y-1 font-mono text-[11px]">
            <span>TumorTwin 4D · Research Workstation</span>
            <span>Environment: {health?.environment ?? "workstation"}</span>
            <span>iUS Input: Simulated (No Hardware)</span>
            <span>Dataset: BraTioUS subset · CC BY 4.0</span>
          </div>
        </div>
      </footer>
    </div>
  );
};
