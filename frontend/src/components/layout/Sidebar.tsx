import React from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  Box,
  ClipboardCheck,
  Clock,
  FolderKanban,
  GitCompare,
  LayoutDashboard,
  Radio,
  ScanLine,
  Settings,
} from "lucide-react";

const navItems = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/cases", label: "Patient Cases", icon: FolderKanban },
  { to: "/mri", label: "MRI Workspace", icon: ScanLine },
  { to: "/brain-twin", label: "3D Brain Twin", icon: Box },
  { to: "/intraoperative", label: "Intraoperative iUS", icon: Radio },
  { to: "/assessment", label: "AI Assessment", icon: Activity },
  { to: "/comparison", label: "MRI–iUS Comparison", icon: GitCompare },
  { to: "/review", label: "Clinician Review", icon: ClipboardCheck },
  { to: "/timeline", label: "Surgical Timeline", icon: Clock },
  { to: "/settings", label: "Settings & Models", icon: Settings },
];

export const Sidebar: React.FC = () => {
  return (
    <aside className="flex w-14 shrink-0 flex-col border-r border-clinical-border bg-clinical-surface md:w-60">
      <div className="flex h-14 items-center justify-center gap-2.5 border-b border-clinical-border px-2 md:justify-start md:px-4">
        <div className="flex h-7 w-7 items-center justify-center rounded border border-clinical-cyan/40 bg-clinical-cyan/10 font-mono text-xs font-bold text-clinical-cyan">
          TT
        </div>
        <div className="hidden md:block">
          <div className="text-sm font-semibold tracking-wide text-clinical-text">
            TumorTwin 4D
          </div>
          <div className="font-mono text-[10px] uppercase tracking-wider text-clinical-muted">
            Research Workstation
          </div>
        </div>
      </div>

      <nav className="flex-1 space-y-0.5 overflow-y-auto p-2.5">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            title={label}
            aria-label={label}
            end={to === "/"}
            className={({ isActive }) =>
              `flex items-center justify-center gap-2.5 rounded px-2 py-2 text-xs font-medium transition-colors md:justify-start md:px-3 ${
                isActive
                  ? "border border-clinical-cyan/30 bg-clinical-cyan/10 text-clinical-cyan"
                  : "border border-transparent text-clinical-muted hover:bg-clinical-panel hover:text-clinical-text"
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span className="hidden md:inline">{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="hidden border-t border-clinical-border p-3 text-[11px] text-clinical-subtle md:block">
        <div className="font-mono uppercase tracking-wider text-clinical-warning">
          Prototype Notice
        </div>
        <p className="mt-1 leading-relaxed">
          Software-only research &amp; demonstration prototype. Not a validated medical device.
        </p>
      </div>
    </aside>
  );
};
