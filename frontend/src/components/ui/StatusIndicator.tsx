import React from "react";

type StatusState = "online" | "warning" | "offline" | "idle";

interface StatusIndicatorProps {
  state: StatusState;
  label: string;
}

const dotClasses: Record<StatusState, string> = {
  online: "bg-clinical-success",
  warning: "bg-clinical-warning",
  offline: "bg-clinical-danger",
  idle: "bg-clinical-subtle",
};

export const StatusIndicator: React.FC<StatusIndicatorProps> = ({ state, label }) => {
  return (
    <div className="inline-flex items-center gap-2 text-xs text-clinical-muted">
      <span className={`h-2 w-2 rounded-full ${dotClasses[state]}`} />
      <span>{label}</span>
    </div>
  );
};
