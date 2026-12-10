import React from "react";

interface CardProps {
  title?: string;
  subtitle?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}

export const Card: React.FC<CardProps> = ({
  title,
  subtitle,
  actions,
  children,
  className = "",
}) => {
  return (
    <section
      className={`rounded-md border border-clinical-border bg-clinical-surface ${className}`}
    >
      {(title || actions) && (
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-clinical-border px-4 py-3">
          <div>
            {title && (
              <h2 className="text-sm font-semibold tracking-wide text-clinical-text">
                {title}
              </h2>
            )}
            {subtitle && (
              <p className="mt-0.5 text-xs text-clinical-muted">{subtitle}</p>
            )}
          </div>
          {actions && <div className="flex min-w-0 flex-wrap items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
};
