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
      className={`overflow-hidden rounded-[24px] border border-clinical-border bg-clinical-surface shadow-[0_6px_30px_rgba(0,0,0,0.06)] dark:shadow-[0_6px_30px_rgba(0,0,0,0.45)] ${className}`}
    >
      {(title || actions) && (
        <header className="flex flex-wrap items-start justify-between gap-3 px-6 pt-6 pb-2">
          <div>
            {title && (
              <h2 className="text-[19px] font-semibold tracking-tight text-clinical-text">
                {title}
              </h2>
            )}
            {subtitle && (
              <p className="mt-0.5 text-[13.5px] text-clinical-muted">{subtitle}</p>
            )}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className="px-6 py-5">{children}</div>
    </section>
  );
};
