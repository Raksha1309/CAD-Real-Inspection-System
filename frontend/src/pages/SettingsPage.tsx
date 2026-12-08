import React from "react";
import { Moon, Sun } from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import type { DatasetListResponse, HealthResponse } from "../types/api";

interface SettingsPageProps {
  health: HealthResponse | null;
  datasets: DatasetListResponse | null;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ health, datasets }) => {
  const { theme, setTheme, preferences, updatePreferences } = useTheme();

  return (
    <div className="grid-2">
      <section className="glass-panel">
        <div className="panel-header">
          <h2 className="panel-title">Appearance & Interface Preferences</h2>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <div>
            <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)", marginBottom: "0.45rem" }}>
              Active Theme (persisted in localStorage)
            </div>
            <div style={{ display: "flex", gap: "0.5rem" }}>
              <button
                type="button"
                className={`btn ${theme === "light" ? "btn-primary" : ""}`}
                onClick={() => setTheme("light")}
              >
                <Sun size={15} /> Light Theme
              </button>
              <button
                type="button"
                className={`btn ${theme === "dark" ? "btn-primary" : ""}`}
                onClick={() => setTheme("dark")}
              >
                <Moon size={15} /> Dark Theme
              </button>
            </div>
          </div>

          <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.85rem" }}>
            <input
              type="checkbox"
              checked={preferences.compactTables}
              onChange={(e) => updatePreferences({ compactTables: e.target.checked })}
            />
            Compact table row spacing
          </label>

          <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.85rem" }}>
            <input
              type="checkbox"
              checked={preferences.showCadEdgesByDefault}
              onChange={(e) => updatePreferences({ showCadEdgesByDefault: e.target.checked })}
            />
            Show cyan CAD edge contours by default in Visual Inspection
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.35rem", fontSize: "0.85rem" }}>
            <span>Default CAD Overlay Opacity ({preferences.defaultOverlayOpacity.toFixed(2)})</span>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={preferences.defaultOverlayOpacity}
              onChange={(e) => updatePreferences({ defaultOverlayOpacity: Number(e.target.value) })}
            />
          </label>
        </div>
      </section>

      <section className="glass-panel">
        <div className="panel-header">
          <h2 className="panel-title">Backend, Dataset & System Information</h2>
          <span className={`status-pill ${health?.status === "ok" ? "status-PRESENT" : "status-ABSENT"}`}>
            {health?.status === "ok" ? "CONNECTED" : "OFFLINE"}
          </span>
        </div>

        <div className="table-wrap" style={{ marginBottom: "0.9rem" }}>
          <table className="data-table compact">
            <tbody>
              <tr>
                <td>Backend Status</td>
                <td className="mono">{health?.status ?? "unavailable"}</td>
              </tr>
              <tr>
                <td>Python / OpenCV</td>
                <td className="mono">
                  {health ? `Python ${health.python_version} · OpenCV ${health.opencv_version}` : "N/A"}
                </td>
              </tr>
              <tr>
                <td>Dataset Resolution</td>
                <td className="mono">{datasets?.resolution_source ?? health?.resolution_source ?? "N/A"}</td>
              </tr>
              <tr>
                <td>Assembly Groups</td>
                <td className="mono">
                  {datasets?.groups.map((g) => `${g.group_name} (${g.resolution})`).join(", ") ?? "N/A"}
                </td>
              </tr>
              <tr>
                <td>Saved Inspections</td>
                <td className="mono">{health?.inspection_count ?? 0}</td>
              </tr>
            </tbody>
          </table>
        </div>

        {health && (
          <div className="banner banner-warn" style={{ marginBottom: 0 }}>
            <div>
              <strong>Scope & Accuracy Limitation:</strong> {health.limitations_notice}
            </div>
          </div>
        )}
      </section>
    </div>
  );
};
