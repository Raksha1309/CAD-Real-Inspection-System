import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { ArrowUpDown, Search } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "../components/PageState";
import { StatusBadge } from "../components/StatusBadge";
import { useTheme } from "../context/ThemeContext";
import { apiClient } from "../services/api";
import type { ComponentRecord, PresenceStatus } from "../types/api";

interface ComponentExplorerPageProps {
  inspectionId: string | null;
}

const ALL_STATUSES: PresenceStatus[] = [
  "PRESENT",
  "ABSENT",
  "UNCERTAIN",
  "UNOBSERVABLE",
  "NOT_IN_MASK",
];

export const ComponentExplorerPage: React.FC<ComponentExplorerPageProps> = ({ inspectionId }) => {
  const { preferences } = useTheme();
  const [items, setItems] = useState<ComponentRecord[]>([]);
  const [totalComponents, setTotalComponents] = useState(0);
  const [filteredCount, setFilteredCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selectedStatuses, setSelectedStatuses] = useState<PresenceStatus[]>(ALL_STATUSES);
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("stencil_value");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [page, setPage] = useState(1);
  const pageSize = 12;
  const [selectedComp, setSelectedComp] = useState<ComponentRecord | null>(null);

  useEffect(() => {
    setPage(1);
  }, [inspectionId, selectedStatuses, search]);

  useEffect(() => {
    if (!inspectionId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    apiClient
      .getComponents(inspectionId, {
        statuses: selectedStatuses,
        search,
        sortBy,
        sortDir,
        page,
        pageSize,
      })
      .then((res) => {
        if (cancelled) return;
        setItems(res.items);
        setTotalComponents(res.total_components);
        setFilteredCount(res.filtered_count);
        setSelectedComp((prev) => {
          if (prev && res.items.some((r) => r.stencil_value === prev.stencil_value)) {
            return res.items.find((r) => r.stencil_value === prev.stencil_value) ?? res.items[0];
          }
          return res.items[0] ?? null;
        });
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed loading components.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [inspectionId, selectedStatuses, search, sortBy, sortDir, page]);

  if (!inspectionId) {
    return (
      <EmptyState
        title="No Inspection Selected"
        detail="Select an inspection record from the top bar to browse its mapped CAD components."
      />
    );
  }

  const toggleStatus = (st: PresenceStatus) => {
    setSelectedStatuses((prev) =>
      prev.includes(st) ? prev.filter((x) => x !== st) : [...prev, st],
    );
  };

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortBy(col);
      setSortDir("asc");
    }
  };

  const totalPages = Math.max(1, Math.ceil(filteredCount / pageSize));

  return (
    <div>
      {/* Filter & Search Toolbar */}
      <div className="glass-panel" style={{ marginBottom: "1rem" }}>
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: "0.75rem",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <div style={{ display: "flex", flexWrap: "wrap", gap: "0.45rem", alignItems: "center" }}>
            {ALL_STATUSES.map((st) => {
              const active = selectedStatuses.includes(st);
              return (
                <button
                  key={st}
                  type="button"
                  className="btn"
                  onClick={() => toggleStatus(st)}
                  style={{
                    padding: "0.3rem 0.62rem",
                    opacity: active ? 1 : 0.45,
                    borderColor: active ? "var(--accent-border)" : "var(--border-glass)",
                  }}
                >
                  <StatusBadge status={st} />
                </button>
              );
            })}
          </div>

          <div style={{ position: "relative", minWidth: "250px" }}>
            <Search
              size={15}
              style={{
                position: "absolute",
                left: "0.65rem",
                top: "50%",
                transform: "translateY(-50%)",
                color: "var(--text-muted)",
              }}
            />
            <input
              type="search"
              aria-label="Search components"
              placeholder="Search ID, name, or explanation..."
              className="input"
              style={{ paddingLeft: "2.1rem", width: "100%" }}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
        </div>
      </div>

      {error && <ErrorState message={error} />}

      <div className="grid-sidebar-split">
        <section className="glass-panel">
          <div className="panel-header">
            <h2 className="panel-title">
              Component Table ({filteredCount} / {totalComponents})
            </h2>
            <div style={{ display: "flex", gap: "0.4rem", alignItems: "center" }}>
              <button
                type="button"
                className="btn"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Prev
              </button>
              <span className="mono" style={{ fontSize: "0.78rem", color: "var(--text-secondary)" }}>
                {page} / {totalPages}
              </span>
              <button
                type="button"
                className="btn"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next
              </button>
            </div>
          </div>

          {loading ? (
            <LoadingState message="Loading component records..." />
          ) : items.length === 0 ? (
            <EmptyState title="No Matching Components" detail="Adjust filters or search query." />
          ) : (
            <div className="table-wrap">
              <table className={`data-table ${preferences.compactTables ? "compact" : ""}`}>
                <thead>
                  <tr>
                    <th>
                      <button type="button" className="th-sort-btn" onClick={() => toggleSort("stencil_value")}>
                        ID <ArrowUpDown size={12} />
                      </button>
                    </th>
                    <th>
                      <button type="button" className="th-sort-btn" onClick={() => toggleSort("component_name")}>
                        Component <ArrowUpDown size={12} />
                      </button>
                    </th>
                    <th>
                      <button type="button" className="th-sort-btn" onClick={() => toggleSort("status")}>
                        Status <ArrowUpDown size={12} />
                      </button>
                    </th>
                    <th>Evidence Values</th>
                    <th>Mask Visibility</th>
                    <th>Explanation</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((comp) => (
                    <tr
                      key={comp.stencil_value}
                      className={
                        selectedComp?.stencil_value === comp.stencil_value ? "selected-row" : ""
                      }
                      onClick={() => setSelectedComp(comp)}
                      style={{ cursor: "pointer" }}
                    >
                      <td className="mono">#{comp.stencil_value}</td>
                      <td style={{ fontWeight: 500 }}>{comp.component_name}</td>
                      <td>
                        <StatusBadge status={comp.status} />
                      </td>
                      <td className="mono" style={{ fontSize: "0.74rem", color: "var(--text-secondary)" }}>
                        conf={comp.confidence.toFixed(2)} · std={comp.roi_intensity_std.toFixed(1)} ·
                        rec={comp.boundary_edge_recall.toFixed(2)}
                      </td>
                      <td style={{ fontSize: "0.78rem", color: "var(--text-secondary)" }}>
                        {comp.mask_category} ({comp.pixel_area} px)
                      </td>
                      <td style={{ fontSize: "0.78rem", maxWidth: "260px" }}>{comp.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* Component Detail Panel */}
        <section className="glass-panel">
          <div className="panel-header">
            <h2 className="panel-title">Component Detail & ROI Evidence</h2>
          </div>

          {!selectedComp ? (
            <EmptyState title="Select a Row" detail="Click any component row to inspect its ROI and measured values." />
          ) : (
            <motion.div
              key={selectedComp.stencil_value}
              initial={{ opacity: 0.4, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.16 }}
              style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
                <div>
                  <div className="mono" style={{ fontSize: "0.76rem", color: "var(--accent-primary)" }}>
                    StencilValue #{selectedComp.stencil_value}
                  </div>
                  <strong style={{ fontSize: "1rem" }}>{selectedComp.component_name}</strong>
                </div>
                <StatusBadge status={selectedComp.status} />
              </div>

              <div
                style={{
                  padding: "0.8rem",
                  borderRadius: "var(--radius-sm)",
                  background: "var(--bg-surface)",
                  border: "1px solid var(--border-glass)",
                  fontSize: "0.8rem",
                  lineHeight: 1.6,
                }}
              >
                <div>
                  <strong>Mask Visibility:</strong> {selectedComp.mask_category} (raw={selectedComp.pixel_area} px, interior_3x3={selectedComp.interior_pixels_3x3} px)
                </div>
                <div className="mono" style={{ fontSize: "0.75rem", color: "var(--text-secondary)", marginTop: "0.3rem" }}>
                  confidence={selectedComp.confidence.toFixed(4)} | local_shift=({selectedComp.local_dx.toFixed(1)}, {selectedComp.local_dy.toFixed(1)}) px | align_ok={String(selectedComp.local_align_accepted)}
                  <br />
                  roi_std={selectedComp.roi_intensity_std.toFixed(2)} | core_std={selectedComp.core_intensity_std.toFixed(2)} | edge_dens={selectedComp.roi_edge_density.toFixed(4)} | core_edge={selectedComp.core_edge_density.toFixed(4)}
                  <br />
                  boundary_recall={selectedComp.boundary_edge_recall.toFixed(4)} | lab_delta={selectedComp.lab_delta_vs_ring.toFixed(2)} | hole_score={selectedComp.empty_hole_score.toFixed(4)}
                </div>
                <div style={{ marginTop: "0.4rem", color: "var(--text-primary)" }}>
                  <strong>Explanation:</strong> {selectedComp.reason}
                </div>
              </div>

              {selectedComp.roi_available ? (
                <div className="grid-3">
                  {selectedComp.cad_roi_url && (
                    <div className="image-frame">
                      <img src={selectedComp.cad_roi_url} alt="CAD ROI" style={{ width: "100%", display: "block" }} />
                      <div className="image-caption"><span>CAD ROI</span></div>
                    </div>
                  )}
                  {selectedComp.mask_roi_url && (
                    <div className="image-frame">
                      <img src={selectedComp.mask_roi_url} alt="Mask ROI" style={{ width: "100%", display: "block" }} />
                      <div className="image-caption"><span>Mask ROI</span></div>
                    </div>
                  )}
                  {selectedComp.physical_roi_url && (
                    <div className="image-frame">
                      <img src={selectedComp.physical_roi_url} alt="Physical ROI" style={{ width: "100%", display: "block" }} />
                      <div className="image-caption"><span>Physical ROI</span></div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="banner banner-info" style={{ marginBottom: 0 }}>
                  This component has zero pixels in the rendered CAD stencil mask (`NOT_IN_MASK`), so no ROI crop exists.
                </div>
              )}
            </motion.div>
          )}
        </section>
      </div>
    </div>
  );
};
