import React, { useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { api } from "../../services/api";
import type { HealthStatus } from "../../types/api";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";

const routeTitles: Record<string, string> = {
  "/": "Workstation Dashboard",
  "/cases": "Patient Cases & Provenance",
  "/mri": "Preoperative MRI Workspace",
  "/brain-twin": "3D Brain Twin Visualization",
  "/intraoperative": "Intraoperative Ultrasound Workspace",
  "/assessment": "Tumour Assessment Panel",
  "/comparison": "MRI–Ultrasound Comparison",
  "/review": "Clinician Review & Audit",
  "/timeline": "Surgical Imaging Timeline",
  "/settings": "Settings & Model Registry",
};

export const AppLayout: React.FC = () => {
  const location = useLocation();
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthError, setHealthError] = useState(false);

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

  const title = routeTitles[location.pathname] ?? "TumorTwin 4D";

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-clinical-bg text-clinical-text">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar title={title} health={health} healthError={healthError} />
        <main className="flex-1 overflow-y-auto p-5">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
