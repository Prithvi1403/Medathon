import React from "react";

type BadgeTone = "neutral" | "cyan" | "blue" | "success" | "warning" | "danger";

interface BadgeProps {
  tone?: BadgeTone;
  children: React.ReactNode;
  className?: string;
}

const toneClasses: Record<BadgeTone, string> = {
  neutral: "bg-clinical-elevated text-clinical-muted border-clinical-borderStrong",
  cyan: "bg-clinical-cyan/10 text-clinical-cyan border-clinical-cyan/30",
  blue: "bg-clinical-blue/10 text-clinical-blue border-clinical-blue/30",
  success: "bg-clinical-success/10 text-clinical-success border-clinical-success/30",
  warning: "bg-clinical-warning/10 text-clinical-warning border-clinical-warning/30",
  danger: "bg-clinical-danger/10 text-clinical-danger border-clinical-danger/30",
};

export const Badge: React.FC<BadgeProps> = ({
  tone = "neutral",
  children,
  className = "",
}) => {
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 font-mono text-[11px] font-medium uppercase tracking-wider ${toneClasses[tone]} ${className}`}
    >
      {children}
    </span>
  );
};
