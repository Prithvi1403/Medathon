import React from "react";

type BadgeTone = "neutral" | "cyan" | "blue" | "success" | "warning" | "danger";

interface BadgeProps {
  tone?: BadgeTone;
  children: React.ReactNode;
  className?: string;
}

const toneClasses: Record<BadgeTone, string> = {
  neutral: "bg-clinical-panel text-clinical-muted border-transparent",
  cyan: "bg-clinical-cyan/10 text-clinical-cyan border-transparent",
  blue: "bg-clinical-blue/10 text-clinical-blue border-transparent",
  success: "bg-clinical-success/10 text-clinical-success border-transparent",
  warning: "bg-clinical-warning/10 text-clinical-warning border-transparent",
  danger: "bg-clinical-danger/10 text-clinical-danger border-transparent",
};

export const Badge: React.FC<BadgeProps> = ({
  tone = "neutral",
  children,
  className = "",
}) => {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11.5px] font-semibold tracking-tight ${toneClasses[tone]} ${className}`}
    >
      {children}
    </span>
  );
};
