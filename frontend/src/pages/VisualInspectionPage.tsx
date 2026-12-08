import React, { useEffect, useState } from "react";
import { RotateCcw, ZoomIn, ZoomOut } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "../components/PageState";
import { StatusBadge } from "../components/StatusBadge";
import { useTheme } from "../context/ThemeContext";
import { apiClient } from "../services/api";
import type { InspectionDetailResponse } from "../types/api";

interface VisualInspectionPageProps {
  inspectionId: string | null;
}

type LayerKey = "physical" | "cad_reference" | "aligned_overlay" | "annotated" | "alignment_diagnostic";

export const VisualInspectionPage: React.FC<VisualInspectionPageProps> = ({ inspectionId }) => {
  const { preferences } = useTheme();
  const [detail, setDetail] = useState<InspectionDetailResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [viewMode, setViewMode] = useState<"side-by-side" | "four-grid" | "focused">("side-by-side");
  const [leftLayer, setLeftLayer] = useState<LayerKey>("physical");
  const [rightLayer, setRightLayer] = useState<LayerKey>("annotated");
  const [focusedLayer, setFocusedLayer] = useState<LayerKey>("annotated");

  const [opacity, setOpacity] = useState<number>(preferences.defaultOverlayOpacity);
  const [showEdges, setShowEdges] = useState<boolean>(preferences.showCadEdgesByDefault);

  const [zoom, setZoom] = useState<number>(1);
  const [pan, setPan] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const [dragOrigin, setDragOrigin] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [fitMode, setFitMode] = useState<"contain" | "cover">("contain");

  useEffect(() => {
    if (!inspectionId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    apiClient
      .getInspectionDetail(inspectionId)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed loading inspection visuals.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [inspectionId]);

  if (!inspectionId) {
    return (
      <EmptyState
        title="No Inspection Selected"
        detail="Select an inspection record from the top bar to inspect physical and CAD layers."
      />
    );
  }
  if (loading) return <LoadingState message="Loading backend inspection images and metrics..." />;
  if (error) return <ErrorState message={error} />;
  if (!detail) return null;

  const { inspection, images } = detail;

  const getLayerUrl = (key: LayerKey): string | null => {
    if (key === "physical") return images.physical_url;
    if (key === "cad_reference") return images.cad_reference_url;
    if (key === "aligned_overlay") {
      if (!images.aligned_overlay_url) return null;
      return `${images.aligned_overlay_url}?opacity=${opacity.toFixed(2)}&edges=${showEdges}`;
    }
    if (key === "annotated") return images.annotated_url;
    return images.alignment_diagnostic_url;
  };

  const layerLabels: Record<LayerKey, string> = {
    physical: "Original Physical Image",
    cad_reference: "CAD Reference (FG_00)",
    aligned_overlay: "Aligned CAD/Real Overlay",
    annotated: "Annotated Inspection Result",
    alignment_diagnostic: "Alignment Diagnostic (Before/After)",
  };

  const renderViewport = (layer: LayerKey) => {
    const url = getLayerUrl(layer);
    return (
      <div className="image-frame">
        <div
          className="image-viewport"
          onMouseDown={(e) => {
            setDragging(true);
            setDragOrigin({ x: e.clientX - pan.x, y: e.clientY - pan.y });
          }}
          onMouseMove={(e) => {
            if (!dragging) return;
            setPan({ x: e.clientX - dragOrigin.x, y: e.clientY - dragOrigin.y });
          }}
          onMouseUp={() => setDragging(false)}
          onMouseLeave={() => setDragging(false)}
        >
          {url ? (
            <img
              src={url}
              alt={layerLabels[layer]}
              draggable={false}
              style={{
                maxWidth: fitMode === "contain" ? "100%" : "none",
                maxHeight: fitMode === "contain" ? "100%" : "none",
                width: fitMode === "cover" ? "100%" : "auto",
                height: fitMode === "cover" ? "100%" : "auto",
                objectFit: fitMode,
                transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                transition: dragging ? "none" : "transform 120ms ease",
              }}
            />
          ) : (
            <span style={{ color: "var(--text-muted)", fontSize: "0.84rem" }}>
              Layer unavailable for this inspection
            </span>
          )}
        </div>
        <div className="image-caption">
          <span>{layerLabels[layer]}</span>
          <span className="mono">{zoom.toFixed(2)}x</span>
        </div>
      </div>
    );
  };

  return (
    <div>
      {/* Status Legend + Alignment Metrics */}
      <div className="glass-panel" style={{ marginBottom: "1rem" }}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "0.85rem",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", flexWrap: "wrap" }}>
            <span style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--text-muted)", marginRight: "0.25rem" }}>
              STATUS LEGEND:
            </span>
            <StatusBadge status="PRESENT" />
            <StatusBadge status="ABSENT" />
            <StatusBadge status="UNCERTAIN" />
            <StatusBadge status="UNOBSERVABLE" />
            <StatusBadge status="NOT_IN_MASK" />
          </div>

          <div className="mono" style={{ fontSize: "0.78rem", color: "var(--text-secondary)" }}>
            Method: <strong style={{ color: "var(--accent-primary)" }}>{inspection.global_alignment_method}</strong> ·
            Edge 5px: <strong>{inspection.edge_match_5px_after.toFixed(4)}</strong> ·
            Chamfer: <strong>{inspection.chamfer_dist_after_px.toFixed(2)} px</strong>
          </div>
        </div>
      </div>

      {/* Controls */}
      <div className="glass-panel" style={{ marginBottom: "1rem" }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.9rem", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
            <select
              aria-label="Workspace layout mode"
              className="select"
              value={viewMode}
              onChange={(e) => setViewMode(e.target.value as typeof viewMode)}
            >
              <option value="side-by-side">Side-by-Side Comparison</option>
              <option value="four-grid">4-Panel Inspection Grid</option>
              <option value="focused">Single Focused View</option>
            </select>

            <label style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontSize: "0.82rem", color: "var(--text-secondary)" }}>
              Overlay Opacity ({opacity.toFixed(2)})
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={opacity}
                onChange={(e) => setOpacity(Number(e.target.value))}
              />
            </label>

            <label style={{ display: "flex", alignItems: "center", gap: "0.35rem", fontSize: "0.82rem", color: "var(--text-secondary)" }}>
              <input
                type="checkbox"
                checked={showEdges}
                onChange={(e) => setShowEdges(e.target.checked)}
              />
              Cyan CAD Edges
            </label>
          </div>

          <div style={{ display: "flex", gap: "0.45rem", alignItems: "center" }}>
            <button
              type="button"
              className="btn"
              onClick={() => setFitMode((m) => (m === "contain" ? "cover" : "contain"))}
            >
              Fit: {fitMode}
            </button>
            <button
              type="button"
              className="btn icon-btn"
              aria-label="Zoom out"
              onClick={() => setZoom((z) => Math.max(1, Number((z - 0.5).toFixed(2))))}
            >
              <ZoomOut size={15} />
            </button>
            <button
              type="button"
              className="btn icon-btn"
              aria-label="Zoom in"
              onClick={() => setZoom((z) => Math.min(4, Number((z + 0.5).toFixed(2))))}
            >
              <ZoomIn size={15} />
            </button>
            <button
              type="button"
              className="btn"
              onClick={() => {
                setZoom(1);
                setPan({ x: 0, y: 0 });
              }}
            >
              <RotateCcw size={14} /> Reset
            </button>
          </div>
        </div>
      </div>

      {viewMode === "side-by-side" && (
        <div className="grid-2">
          <div>
            <div style={{ marginBottom: "0.5rem" }}>
              <select
                aria-label="Left comparison layer"
                className="select"
                style={{ width: "100%" }}
                value={leftLayer}
                onChange={(e) => setLeftLayer(e.target.value as LayerKey)}
              >
                {Object.entries(layerLabels).map(([k, lbl]) => (
                  <option key={k} value={k}>
                    {lbl}
                  </option>
                ))}
              </select>
            </div>
            {renderViewport(leftLayer)}
          </div>
          <div>
            <div style={{ marginBottom: "0.5rem" }}>
              <select
                aria-label="Right comparison layer"
                className="select"
                style={{ width: "100%" }}
                value={rightLayer}
                onChange={(e) => setRightLayer(e.target.value as LayerKey)}
              >
                {Object.entries(layerLabels).map(([k, lbl]) => (
                  <option key={k} value={k}>
                    {lbl}
                  </option>
                ))}
              </select>
            </div>
            {renderViewport(rightLayer)}
          </div>
        </div>
      )}

      {viewMode === "four-grid" && (
        <div className="grid-2">
          {renderViewport("physical")}
          {renderViewport("cad_reference")}
          {renderViewport("aligned_overlay")}
          {renderViewport("annotated")}
        </div>
      )}

      {viewMode === "focused" && (
        <div>
          <div style={{ marginBottom: "0.6rem" }}>
            <select
              aria-label="Focused inspection layer"
              className="select"
              value={focusedLayer}
              onChange={(e) => setFocusedLayer(e.target.value as LayerKey)}
            >
              {Object.entries(layerLabels).map(([k, lbl]) => (
                <option key={k} value={k}>
                  {lbl}
                </option>
              ))}
            </select>
          </div>
          {renderViewport(focusedLayer)}
        </div>
      )}
    </div>
  );
};
