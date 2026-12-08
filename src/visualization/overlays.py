"""Visualization generators for Milestones 2, 3, and 4."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import cv2
import matplotlib
import numpy as np
from PIL import Image

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.data.components import ComponentExtractionResult, MaskRegionCategory


def _deterministic_palette(max_id: int = 256) -> np.ndarray:
    """Create a deterministic vivid RGB color palette for stencil IDs (0 is black)."""
    rng = np.random.default_rng(2026)
    palette = np.zeros((max_id, 3), dtype=np.uint8)
    palette[1:] = rng.integers(55, 250, size=(max_id - 1, 3), dtype=np.uint8)
    return palette


def save_original_mask_visualization(
    extraction: ComponentExtractionResult,
    fg_rgb: np.ndarray,
    output_path: Path,
) -> Path:
    """Save side-by-side visualization of FG CAD render, original Red-channel mask, and overlay."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    palette = _deterministic_palette()
    color_mask = palette[extraction.red_mask]

    fg_base = fg_rgb[:, :, :3].copy()
    blended = fg_base.copy()
    nonzero = extraction.red_mask > 0
    blended[nonzero] = (0.5 * fg_base[nonzero] + 0.5 * color_mask[nonzero]).astype(np.uint8)

    fig, axes = plt.subplots(1, 3, figsize=(18, 5.5), dpi=150)
    axes[0].imshow(fg_base)
    axes[0].set_title(f"{extraction.group_name}: FG CAD Render")
    axes[1].imshow(color_mask)
    axes[1].set_title(f"{extraction.group_name}: Original Mask (Red Channel)")
    axes[2].imshow(blended)
    axes[2].set_title(f"{extraction.group_name}: Mask Overlay on CAD")
    for ax in axes:
        ax.axis("off")

    plt.tight_layout()
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    return output_path


def save_component_level_visualizations(
    extraction: ComponentExtractionResult,
    fg_rgb: np.ndarray,
    output_overview_path: Path,
    output_grid_path: Path,
) -> tuple[Path, Path]:
    """Generate labeled valid-component overview and per-component crop grid."""
    output_overview_path.parent.mkdir(parents=True, exist_ok=True)
    output_grid_path.parent.mkdir(parents=True, exist_ok=True)

    fg_base = fg_rgb[:, :, :3].copy()
    palette = _deterministic_palette()

    # 1. Overview with bounding boxes + labels for Valid Mask Regions & Boundary-only note
    overview = fg_base.copy()
    valid_comps = [
        c for c in extraction.components if c.category == MaskRegionCategory.VALID_MASK_REGION
    ]
    for comp in valid_comps:
        color = tuple(int(v) for v in palette[comp.stencil_value])
        mask_c = extraction.red_mask == comp.stencil_value
        contours, _ = cv2.findContours(
            mask_c.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        cv2.drawContours(overview, contours, -1, color, 4)
        if comp.largest_cc_bbox_xyxy is not None:
            x1, y1, x2, y2 = comp.largest_cc_bbox_xyxy
            cv2.rectangle(overview, (x1, y1), (x2, y2), color, 2)
            label = f"[{comp.stencil_value}] {comp.name[:24]}"
            cv2.putText(
                overview,
                label,
                (x1, max(30, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.75,
                color,
                2,
                cv2.LINE_AA,
            )

    Image.fromarray(overview).save(output_overview_path)

    # 2. Component-level crop grid (Valid + Boundary-only examples)
    show_comps = valid_comps
    if not show_comps:
        show_comps = [c for c in extraction.components if c.pixel_area > 0][:8]

    cols = 4
    rows = max(1, int(np.ceil(len(show_comps) / cols)))
    fig, axes = plt.subplots(rows, cols, figsize=(16, 4 * rows), dpi=130)
    axes_arr = np.atleast_2d(axes)

    h, w = fg_base.shape[:2]
    for idx, comp in enumerate(show_comps):
        r, c_idx = divmod(idx, cols)
        ax = axes_arr[r, c_idx]
        bbox = comp.largest_cc_bbox_xyxy or comp.bbox_xyxy
        if bbox is not None:
            x1, y1, x2, y2 = bbox
            pad = max(30, int(0.25 * max(x2 - x1 + 1, y2 - y1 + 1)))
            cx1, cy1 = max(0, x1 - pad), max(0, y1 - pad)
            cx2, cy2 = min(w - 1, x2 + pad), min(h - 1, y2 + pad)
            crop = fg_base[cy1 : cy2 + 1, cx1 : cx2 + 1].copy()
            crop_mask = (extraction.red_mask[cy1 : cy2 + 1, cx1 : cx2 + 1] == comp.stencil_value)
            crop[crop_mask] = (0.55 * crop[crop_mask] + 0.45 * palette[comp.stencil_value]).astype(
                np.uint8
            )
            ax.imshow(crop)
        ax.set_title(
            f"[{comp.stencil_value}] {comp.name[:22]}\n"
            f"area={comp.pixel_area}px | cc={comp.connected_components}",
            fontsize=9,
        )
        ax.axis("off")

    for idx in range(len(show_comps), rows * cols):
        r, c_idx = divmod(idx, cols)
        axes_arr[r, c_idx].axis("off")

    plt.suptitle(f"{extraction.group_name} — Extracted Valid Component Crops", fontsize=13)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(output_grid_path, bbox_inches="tight")
    plt.close(fig)
    return output_overview_path, output_grid_path


def save_alignment_diagnostic(
    bg_rgba: np.ndarray,
    fg_rgba: np.ndarray,
    alignment: "AlignmentResult",
    output_path: Path,
) -> Path:
    """Save visual before-and-after alignment diagnostic with zoomed ROI comparisons."""
    from src.inspection.alignment import AlignmentResult  # noqa: F401

    output_path.parent.mkdir(parents=True, exist_ok=True)
    bg_rgb = bg_rgba[:, :, :3]
    fg_rgb = fg_rgba[:, :, :3]
    if fg_rgb.shape[:2] != bg_rgb.shape[:2]:
        fg_rgb = cv2.resize(fg_rgb, (bg_rgb.shape[1], bg_rgb.shape[0]), interpolation=cv2.INTER_LINEAR)

    fg_edges_before = cv2.Canny(
        cv2.GaussianBlur(cv2.cvtColor(fg_rgb, cv2.COLOR_RGB2GRAY), (5, 5), 0), 30, 100
    )
    fg_edges_after = cv2.Canny(
        cv2.GaussianBlur(cv2.cvtColor(alignment.aligned_fg_rgb, cv2.COLOR_RGB2GRAY), (5, 5), 0),
        30,
        100,
    )

    before_vis = bg_rgb.copy()
    before_vis[cv2.dilate(fg_edges_before, np.ones((3, 3), np.uint8)) > 0] = [255, 60, 60]

    after_vis = bg_rgb.copy()
    after_vis[cv2.dilate(fg_edges_after, np.ones((3, 3), np.uint8)) > 0] = [0, 240, 255]

    # Draw accepted local ROI shift vectors in bright green
    for sv, loc in alignment.local_refinements.items():
        if not loc.accepted:
            continue
        ys, xs = np.where(alignment.aligned_red_mask == sv)
        if len(xs) == 0:
            continue
        cx, cy = int(xs.mean()), int(ys.mean())
        cv2.arrowedLine(
            after_vis,
            (cx, cy),
            (int(cx + loc.dx_local), int(cy + loc.dy_local)),
            (50, 255, 50),
            5,
            tipLength=0.35,
        )

    fig, axes = plt.subplots(1, 2, figsize=(16, 6.5), dpi=140)
    mb = alignment.metrics_before
    ma = alignment.metrics_after_global
    axes[0].imshow(before_vis)
    axes[0].set_title(
        f"Before Alignment (Identity)\n"
        f"edge_5px={mb.cad_edge_match_5px:.3f} | chamfer={mb.chamfer_mean_dist_px:.2f}px | corr={mb.grad_corr:.3f}"
    )
    axes[1].imshow(after_vis)
    local_ok = sum(1 for r in alignment.local_refinements.values() if r.accepted)
    axes[1].set_title(
        f"After Global ('{alignment.chosen_method}') + {local_ok} Local ROI Shifts\n"
        f"edge_5px={ma.cad_edge_match_5px:.3f} | chamfer={ma.chamfer_mean_dist_px:.2f}px | corr={ma.grad_corr:.3f}"
    )
    for ax in axes:
        ax.axis("off")

    plt.suptitle(
        f"{alignment.group_name} ({alignment.bg_image_name}) — CAD-to-Real Alignment Diagnostic",
        fontsize=13,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    return output_path


def save_annotated_inspection_image(
    bg_rgba: np.ndarray,
    inspection: "ImageInspectionResult",
    output_path: Path,
) -> Path:
    """Render annotated physical image: Green=PRESENT, Red=ABSENT, Amber=UNCERTAIN."""
    from src.inspection.presence import PresenceStatus

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas = bg_rgba[:, :, :3].copy()
    mask = inspection.alignment.aligned_red_mask
    ih, iw = canvas.shape[:2]

    status_colors = {
        PresenceStatus.PRESENT: (40, 210, 70),      # Green
        PresenceStatus.ABSENT: (235, 45, 45),       # Red
        PresenceStatus.UNCERTAIN: (245, 190, 25),   # Amber / Yellow
    }

    # Draw largest chassis first lightly, then fasteners prominently on top
    ordered = sorted(inspection.records, key=lambda r: -r.pixel_area)
    for rec in ordered:
        if rec.status not in status_colors:
            continue
        color = status_colors[rec.status]
        comp_m = (mask == rec.stencil_value).astype(np.uint8)
        if rec.local_align_accepted:
            warp_m = np.float32([[1.0, 0.0, rec.local_dx], [0.0, 1.0, rec.local_dy]])
            comp_m = cv2.warpAffine(comp_m, warp_m, (iw, ih), flags=cv2.INTER_NEAREST)

        nl, labs, stats, _ = cv2.connectedComponentsWithStats(comp_m, connectivity=8)
        if nl <= 1:
            continue
        bid = int(np.argmax(stats[1:, cv2.CC_STAT_AREA])) + 1
        roi = (labs == bid).astype(np.uint8)

        # Semi-transparent fill for ABSENT and UNCERTAIN to highlight defects clearly
        if rec.status in (PresenceStatus.ABSENT, PresenceStatus.UNCERTAIN):
            idx = roi > 0
            canvas[idx] = (0.60 * canvas[idx] + 0.40 * np.array(color)).astype(np.uint8)

        contours, _ = cv2.findContours(roi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        thickness = 4 if rec.pixel_area > 150000 else 6
        cv2.drawContours(canvas, contours, -1, color, thickness)

        x, y, w, h, _ = [int(v) for v in stats[bid]]
        short_name = rec.component_name.replace("hex nut style 1 gradeab_iso-7_BRep_1.", "bolt_")
        tag = f"[{rec.stencil_value}] {short_name}: {rec.status.value}"
        tx = max(10, min(iw - 450, x))
        ty = max(45, y - 10) if rec.pixel_area <= 150000 else max(45, y + 35)
        cv2.putText(canvas, tag, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (0, 0, 0), 5, cv2.LINE_AA)
        cv2.putText(canvas, tag, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.72, color, 2, cv2.LINE_AA)

    # Legend banner
    counts = inspection.status_counts()
    legend_text = (
        f"{inspection.group_name} / {inspection.image_name} | "
        f"PRESENT={counts['PRESENT']}  ABSENT={counts['ABSENT']}  "
        f"UNCERTAIN={counts['UNCERTAIN']}  UNOBSERVABLE={counts['UNOBSERVABLE']}  "
        f"NOT_IN_MASK={counts['NOT_IN_MASK']}"
    )
    cv2.rectangle(canvas, (10, 10), (min(iw - 10, 1750), 68), (20, 20, 20), -1)
    cv2.putText(
        canvas,
        legend_text,
        (24, 48),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.78,
        (245, 245, 245),
        2,
        cv2.LINE_AA,
    )

    Image.fromarray(canvas).save(output_path)
    return output_path
