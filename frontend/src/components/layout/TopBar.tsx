import React from "react";
import { Badge, StatusIndicator } from "../ui";
import type { HealthStatus } from "../../types/api";

interface TopBarProps {
  title: string;
  health: HealthStatus | null;
  healthError: boolean;
}

export const TopBar: React.FC<TopBarProps> = ({ title, health, healthError }) => {
  const apiState = healthError
    ? "offline"
    : health?.status === "ok"
      ? "online"
      : "warning";

  return (
    <header className="flex h-14 shrink-0 items-center justify-between border-b border-clinical-border bg-clinical-surface px-5">
      <div className="flex items-center gap-3">
        <h1 className="text-sm font-semibold tracking-wide text-clinical-text">
          {title}
        </h1>
        <Badge tone="warning">Research Prototype</Badge>
        <Badge tone="neutral">Phase 1 Foundation</Badge>
      </div>

      <div className="flex items-center gap-5">
        <StatusIndicator
          state={apiState}
          label={
            healthError
              ? "Backend Offline"
              : health
                ? `API Online (${health.database})`
                : "Checking API..."
          }
        />
        <div className="hidden font-mono text-[11px] text-clinical-muted md:block">
          iUS Input: <span className="text-clinical-cyan">Simulated (No Hardware)</span>
        </div>
      </div>
    </header>
  );
};
