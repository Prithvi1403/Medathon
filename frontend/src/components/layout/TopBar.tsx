import React, { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";
import { Badge, Button, StatusIndicator } from "../ui";
import type { HealthStatus } from "../../types/api";

interface TopBarProps {
  title: string;
  health: HealthStatus | null;
  healthError: boolean;
}

export const TopBar: React.FC<TopBarProps> = ({ title, health, healthError }) => {
  const [theme, setTheme] = useState<"dark" | "light">(() => {
    const saved = localStorage.getItem("tumortwin_theme");
    return saved === "light" ? "light" : "dark";
  });

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "light") {
      root.classList.remove("dark");
      root.classList.add("light");
    } else {
      root.classList.remove("light");
      root.classList.add("dark");
    }
    localStorage.setItem("tumortwin_theme", theme);
  }, [theme]);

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
      </div>

      <div className="flex items-center gap-4">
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
        <Button
          size="sm"
          variant="secondary"
          aria-label="Toggle color theme"
          onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
        >
          {theme === "dark" ? (
            <>
              <Sun className="h-3.5 w-3.5" />
              <span>Light</span>
            </>
          ) : (
            <>
              <Moon className="h-3.5 w-3.5" />
              <span>Dark</span>
            </>
          )}
        </Button>
      </div>
    </header>
  );
};
