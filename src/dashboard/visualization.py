"""Interactive Plotly charts and OpenCV/PIL image comparison helpers for CADVISION AI."""

from __future__ import annotations

import cv2
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.dashboard.data_service import InspectionEntry
from src.dashboard.styles import STATUS_COLORS

STATUS_ORDER = ["PRESENT", "ABSENT", "UNCERTAIN", "UNOBSERVABLE", "NOT_IN_MASK"]


def _apply_dark_plotly_layout(fig: go.Figure, title: str = "") -> go.Figure:
    """Apply consistent dark industrial styling to Plotly figures."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color="#E2E8F0"), x=0.01),
        paper_bgcolor="rgba(19, 26, 38, 0.0)",
        plot_bgcolor="rgba(19, 26, 38, 0.72)",
        font=dict(family="Inter, sans-serif", color="#CBD5E1", size=12),
        margin=dict(l=16, r=16, t=42, b=16),
        legend=dict(
            bgcolor="rgba(11, 15, 23, 0.65)",
            bordercolor="#243044",
            borderwidth=1,
        ),
    )
    fig.update_xaxes(gridcolor="#1E293B", zerolinecolor="#334155")
    fig.update_yaxes(gridcolor="#1E293B", zerolinecolor="#334155")
    return fig


def build_status_distribution_donut(counts: dict[str, int], title: str) -> go.Figure:
    """Create a dark donut chart of component classification distribution."""
    labels = [s for s in STATUS_ORDER if counts.get(s, 0) > 0]
    values = [counts[s] for s in labels]
    colors = [STATUS_COLORS[s] for s in labels]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.58,
                marker=dict(colors=colors, line=dict(color="#0B0F17", width=2)),
                textinfo="label+value",
                textfont=dict(color="#F8FAFC", size=11),
                hovertemplate="<b>%{label}</b><br>Count: %{value}<br>Share: %{percent}<extra></extra>",
            )
        ]
    )
    return _apply_dark_plotly_layout(fig, title=title)


def build_inspection_history_bar(entries: list[InspectionEntry]) -> go.Figure:
    """Create a stacked horizontal bar chart comparing all available inspections."""
    rows = []
    for e in entries:
        label = f"{e.group_name} / {e.image_name}"
        if e.source == "dashboard_run":
            label = f"[Run] {label}"
        for st in STATUS_ORDER:
            rows.append(
                {
                    "Inspection": label,
                    "Status": st,
                    "Count": e.counts.get(st, 0),
                    "Category": e.evaluation_category,
                }
            )
    df = pd.DataFrame(rows)
    fig = px.bar(
        df,
        y="Inspection",
        x="Count",
        color="Status",
        orientation="h",
        color_discrete_map=STATUS_COLORS,
        category_orders={"Status": STATUS_ORDER},
        hover_data=["Category"],
    )
    fig.update_layout(barmode="stack", yaxis=dict(autorange="reversed"))
    return _apply_dark_plotly_layout(fig, title="Component Status Distribution Across Inspections")


def build_component_evidence_scatter(df: pd.DataFrame) -> go.Figure:
    """Plot inspectable components by ROI intensity std vs boundary edge recall."""
    sub = df[df["status"].isin(["PRESENT", "ABSENT", "UNCERTAIN"])].copy()
    if sub.empty:
        return _apply_dark_plotly_layout(go.Figure(), title="No inspectable components available")

    fig = px.scatter(
        sub,
        x="roi_intensity_std",
        y="boundary_edge_recall",
        color="status",
        size="confidence",
        hover_name="component_name",
        hover_data=["stencil_value", "roi_edge_density", "empty_hole_score"],
        color_discrete_map=STATUS_COLORS,
        labels={
            "roi_intensity_std": "ROI Intensity Std",
            "boundary_edge_recall": "Boundary Edge Recall (5 px)",
        },
    )
    return _apply_dark_plotly_layout(fig, title="Inspectable Component Cue Space")


def build_cad_real_overlay(
    physical_rgb: np.ndarray,
    cad_rgb: np.ndarray,
    alpha_cad: float = 0.40,
    show_cad_edges: bool = True,
) -> np.ndarray:
    """Blend physical assembly image with CAD reference render and optional cyan CAD contours."""
    ph, pw = physical_rgb.shape[:2]
    cad_resized = (
        cv2.resize(cad_rgb[:, :, :3], (pw, ph), interpolation=cv2.INTER_LINEAR)
        if cad_rgb.shape[:2] != (ph, pw)
        else cad_rgb[:, :, :3]
    )
    phys = physical_rgb[:, :, :3]
    blended = cv2.addWeighted(phys, 1.0 - alpha_cad, cad_resized, alpha_cad, 0.0)

    if show_cad_edges:
        fg_gray = cv2.cvtColor(cad_resized, cv2.COLOR_RGB2GRAY)
        edges = cv2.Canny(cv2.GaussianBlur(fg_gray, (5, 5), 0), 30, 100)
        edges_dil = cv2.dilate(edges, np.ones((3, 3), dtype=np.uint8)) > 0
        blended[edges_dil] = [6, 214, 242]

    return blended


def crop_zoom_region(
    img_rgb: np.ndarray,
    preset: str,
    zoom_factor: float = 1.0,
    center_x_pct: float = 50.0,
    center_y_pct: float = 50.0,
) -> np.ndarray:
    """Apply preset quadrant or custom pan/zoom crop to an RGB image."""
    h, w = img_rgb.shape[:2]
    preset_boxes = {
        "Full Frame": (0.0, 0.0, 1.0, 1.0),
        "Assembly Center": (0.20, 0.12, 0.82, 0.85),
        "Top-Left Quadrant": (0.12, 0.08, 0.58, 0.56),
        "Top-Right Quadrant": (0.42, 0.08, 0.88, 0.56),
        "Bottom-Left Quadrant": (0.12, 0.44, 0.58, 0.90),
        "Bottom-Right Quadrant": (0.42, 0.44, 0.88, 0.90),
    }

    if preset in preset_boxes and zoom_factor <= 1.01:
        rx1, ry1, rx2, ry2 = preset_boxes[preset]
        x1, y1 = int(rx1 * w), int(ry1 * h)
        x2, y2 = int(rx2 * w), int(ry2 * h)
        return img_rgb[y1:y2, x1:x2]

    zf = max(1.0, min(5.0, float(zoom_factor)))
    crop_w = max(64, int(w / zf))
    crop_h = max(64, int(h / zf))
    cx = int((center_x_pct / 100.0) * w)
    cy = int((center_y_pct / 100.0) * h)
    x1 = max(0, min(w - crop_w, cx - crop_w // 2))
    y1 = max(0, min(h - crop_h, cy - crop_h // 2))
    return img_rgb[y1 : y1 + crop_h, x1 : x1 + crop_w]
