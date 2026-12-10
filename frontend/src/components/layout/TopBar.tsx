import React, { useEffect, useState } from "react";
import { NavLink } from "react-router-dom";
import { Menu, Moon, Sun, X } from "lucide-react";
import type { HealthStatus } from "../../types/api";

interface TopBarProps {
  health: HealthStatus | null;
  healthError: boolean;
}

const navLinks = [
  { to: "/", label: "Overview" },
  { to: "/cases", label: "Cases" },
  { to: "/mri", label: "MRI" },
  { to: "/brain-twin", label: "3D Twin" },
  { to: "/intraoperative", label: "iUS" },
  { to: "/fluorescence", label: "Fluorescence" },
  { to: "/assessment", label: "AI" },
  { to: "/comparison", label: "Compare" },
  { to: "/review", label: "Review" },
  { to: "/timeline", label: "Timeline" },
  { to: "/settings", label: "Settings" },
];

export const TopBar: React.FC<TopBarProps> = ({ health, healthError }) => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    const saved = localStorage.getItem("tumortwin_theme");
    return saved === "dark" ? "dark" : "light";
  });

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") {
      root.classList.remove("light");
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
      root.classList.add("light");
    }
    localStorage.setItem("tumortwin_theme", theme);
  }, [theme]);

  const apiOnline = !healthError && health?.status === "ok";

  return (
    <header className="sticky top-0 z-50 border-b border-clinical-border/80 bg-clinical-bg/80 backdrop-blur-xl backdrop-saturate-150">
      <div className="mx-auto flex h-[52px] w-full max-w-[1720px] items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
        {/* Brand */}
        <NavLink
          to="/"
          className="flex shrink-0 items-center gap-2 text-[16px] font-semibold tracking-tight text-clinical-text"
        >
          <span
            className="h-2.5 w-2.5 rounded-full"
            style={{
              background: "linear-gradient(135deg, #0090ff, #a259ff 55%, #ff6482)",
            }}
            aria-hidden="true"
          />
          <span>TumorTwin&nbsp;4D</span>
        </NavLink>

        {/* Desktop Horizontal Navigation */}
        <nav className="hidden items-center gap-0.5 lg:flex" aria-label="Workstation">
          {navLinks.map(({ to, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `whitespace-nowrap rounded-full px-2.5 py-1 text-[12.5px] transition-all ${
                  isActive
                    ? "bg-clinical-panel font-semibold text-clinical-text shadow-sm"
                    : "font-normal text-clinical-text/75 hover:bg-clinical-panel/70 hover:text-clinical-text"
                }`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>

        {/* Right Controls */}
        <div className="flex items-center gap-2">
          <div
            className="hidden items-center gap-1.5 rounded-full bg-clinical-panel px-2.5 py-1 text-[11px] font-medium text-clinical-muted sm:inline-flex"
            title={healthError ? "Backend offline" : `Database: ${health?.database ?? "checking"}`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                healthError
                  ? "bg-clinical-danger"
                  : apiOnline
                  ? "bg-clinical-success"
                  : "bg-clinical-warning"
              }`}
            />
            <span>{healthError ? "Offline" : apiOnline ? "Connected" : "Checking"}</span>
          </div>

          <button
            type="button"
            aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
            className="flex h-8 w-8 items-center justify-center rounded-full text-clinical-text/80 transition-colors hover:bg-clinical-panel hover:text-clinical-text"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          <button
            type="button"
            aria-label={mobileOpen ? "Close navigation" : "Open navigation"}
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen((o) => !o)}
            className="flex h-8 w-8 items-center justify-center rounded-full text-clinical-text/80 transition-colors hover:bg-clinical-panel lg:hidden"
          >
            {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {/* Mobile Frosted Drawer */}
      {mobileOpen && (
        <div className="border-t border-clinical-border bg-clinical-bg/95 p-3 backdrop-blur-xl lg:hidden">
          <nav className="grid grid-cols-2 gap-1.5" aria-label="Mobile navigation">
            {navLinks.map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `rounded-2xl px-3.5 py-2.5 text-sm transition-colors ${
                    isActive
                      ? "bg-clinical-panel font-semibold text-clinical-text"
                      : "text-clinical-muted hover:bg-clinical-panel/60 hover:text-clinical-text"
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
      )}
    </header>
  );
};
