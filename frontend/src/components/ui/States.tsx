import React from "react";
import { AlertTriangle, Loader2 } from "lucide-react";
import { Button } from "./Button";

export const LoadingState: React.FC<{ message?: string }> = ({
  message = "Loading workstation data...",
}) => (
  <div className="flex items-center justify-center gap-2.5 rounded-[24px] border border-clinical-border bg-clinical-surface p-10 text-sm text-clinical-muted shadow-sm">
    <Loader2 className="h-4 w-4 animate-spin text-clinical-cyan" />
    <span>{message}</span>
  </div>
);

export const ErrorState: React.FC<{ message: string; onRetry?: () => void }> = ({
  message,
  onRetry,
}) => (
  <div className="flex flex-col items-start gap-3 rounded-[24px] border border-clinical-danger/30 bg-clinical-danger/10 p-6 text-sm text-clinical-text">
    <div className="flex items-center gap-2 font-semibold text-clinical-danger">
      <AlertTriangle className="h-4 w-4" />
      <span>Backend Communication Error</span>
    </div>
    <p className="text-clinical-muted">{message}</p>
    {onRetry && (
      <Button size="sm" variant="secondary" onClick={onRetry}>
        Retry Connection
      </Button>
    )}
  </div>
);
