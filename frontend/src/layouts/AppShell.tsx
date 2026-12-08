import React, { useState } from "react";
import {
  ChevronRight,
  Cpu,
  Eye,
  FileText,
  Layers,
  LayoutDashboard,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  PlayCircle,
  Settings,
  Sun,
  X,
} from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import type { HealthResponse, InspectionSummary } from "../types/api";

export type PageId =
  | "overview"
  | "new-inspection"
  | "visual-inspection"
  | "component-explorer"
  | "reports"
  | "settings";

export const NAV_ITEMS: {
  id: PageId;
  label: string;
  subtitle: string;
  icon: React.ReactNode;
}[] = [
  {
    id: "overview",
    label: "Overview",
    subtitle: "Component distribution, inspection telemetry & dataset health",
    icon: <LayoutDashboard size={17} />,
  },
  {
    id: "new-inspection",
    label: "New Inspection",
    subtitle: "Run CAD-to-Real inspection on existing or uploaded assembly images",
    icon: <PlayCircle size={17} />,
  },
  {
    id: "visual-inspection",
    label: "Visual Inspection",
    subtitle: "Multi-layer comparison, CAD edge overlay & alignment diagnostics",
    icon: <Eye size={17} />,
  },
  {
    id: "component-explorer",
    label: "Component Explorer",
    subtitle: "Searchable stencil table, physical cues & ROI visual evidence",
    icon: <Layers size={17} />,
  },
  {
    id: "reports",
    label: "Reports",
    subtitle: "Separated defect findings, Markdown audit & CSV / PNG / PDF exports",
    icon: <FileText size={17} />,
  },
  {
    id: "settings",
    label: "Settings",
    subtitle: "Theme preferences, backend connectivity & dataset constraints",
    icon: <Settings size={17} />,
  },
];

interface AppShellProps {
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  inspections: InspectionSummary[];
  selectedInspectionId: string | null;
  onSelectInspection: (id: string) => void;
  health: HealthResponse | null;
  children: React.ReactNode;
}

export const AppShell: React.FC<AppShellProps> = ({
  activePage,
  onNavigate,
  inspections,
  selectedInspectionId,
  onSelectInspection,
  health,
  children,
}) => {
  const { theme, toggleTheme } = useTheme();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const currentNav = NAV_ITEMS.find((n) => n.id === activePage) ?? NAV_ITEMS[0];
  const isOnline = health?.status === "ok";

  const handleNavClick = (id: PageId) => {
    onNavigate(id);
    setMobileOpen(false);
  };

  return (
    <div className="app-shell">
      <div
        className={`mobile-backdrop ${mobileOpen ? "open" : ""}`}
        onClick={() => setMobileOpen(false)}
      />

      <aside
        className={`sidebar ${collapsed ? "collapsed" : ""} ${mobileOpen ? "mobile-open" : ""}`}
        aria-label="Primary Navigation"
      >
        <div>
          <div className="brand-block">
            <div className="brand-mark">
              <Cpu size={19} />
            </div>
            {!collapsed && (
              <div className="brand-text">
                <div className="brand-title">CADVISION AI</div>
                <div className="brand-subtitle">Industrial Inspection Platform</div>
              </div>
            )}
          </div>

          {!collapsed && <div className="nav-section-label">Workspace</div>}

          <nav className="nav-list">
            {NAV_ITEMS.map((item) => (
              <button
                key={item.id}
                type="button"
                className={`nav-item ${activePage === item.id ? "active" : ""}`}
                onClick={() => handleNavClick(item.id)}
                title={item.label}
                aria-current={activePage === item.id ? "page" : undefined}
              >
                {item.icon}
                {!collapsed && <span>{item.label}</span>}
              </button>
            ))}
          </nav>
        </div>

        <div className="sidebar-footer">
          {!collapsed ? (
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontWeight: 600, color: "var(--text-primary)", marginBottom: "0.3rem" }}>
                <span className={`status-dot ${isOnline ? "online" : "offline"}`} />
                <span>Backend {isOnline ? "Connected" : "Checking"}</span>
              </div>
              <div className="mono" style={{ fontSize: "0.71rem", color: "var(--text-muted)" }}>
                Groups: {health?.sample_group_count ?? 0} · Runs: {inspections.length}
              </div>
            </div>
          ) : (
            <div style={{ display: "flex", justifyContent: "center" }} title={isOnline ? "Backend Connected" : "Checking"}>
              <span className={`status-dot ${isOnline ? "online" : "offline"}`} />
            </div>
          )}
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="btn icon-btn mobile-menu-btn"
              onClick={() => setMobileOpen((v) => !v)}
              aria-label="Toggle mobile menu"
            >
              {mobileOpen ? <X size={16} /> : <Menu size={16} />}
            </button>
            <button
              type="button"
              className="btn icon-btn desktop-collapse-btn"
              onClick={() => setCollapsed((v) => !v)}
              aria-label="Collapse sidebar"
              title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            >
              {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
            </button>
            <div style={{ minWidth: 0 }}>
              <div className="breadcrumb">
                <span>CADVISION AI</span>
                <ChevronRight size={12} />
                <span className="breadcrumb-current">{currentNav.label}</span>
              </div>
              <h1 className="page-title">{currentNav.label}</h1>
              <p className="page-subtitle">{currentNav.subtitle}</p>
            </div>
          </div>

          <div className="topbar-right">
            {inspections.length > 0 && (
              <select
                aria-label="Active inspection record"
                className="select topbar-select"
                value={selectedInspectionId ?? ""}
                onChange={(e) => onSelectInspection(e.target.value)}
                style={{ minWidth: "240px", maxWidth: "360px" }}
              >
                {inspections.map((ins) => (
                  <option key={ins.inspection_id} value={ins.inspection_id}>
                    {ins.group_name} / {ins.image_name} ({ins.evaluation_category})
                  </option>
                ))}
              </select>
            )}

            <button
              type="button"
              className="btn"
              onClick={toggleTheme}
              aria-label="Toggle light or dark theme"
              title={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
            >
              {theme === "dark" ? <Sun size={15} /> : <Moon size={15} />}
              <span>{theme === "dark" ? "Light" : "Dark"}</span>
            </button>
          </div>
        </header>

        <main className="page-content">{children}</main>
      </div>
    </div>
  );
};
