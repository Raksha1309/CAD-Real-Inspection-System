"""Milestone 4: Component presence inspection with 5-state classification."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from src.data.components import (
    ComponentExtractionResult,
    ExtractedComponent,
    MaskRegionCategory,
)
from src.inspection.alignment import AlignmentResult


class PresenceStatus(str, Enum):
    """Five-state component inspection status required by Milestone 4."""

    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    UNCERTAIN = "UNCERTAIN"
    UNOBSERVABLE = "UNOBSERVABLE"
    NOT_IN_MASK = "NOT_IN_MASK"


@dataclass
class ComponentInspectionRecord:
    """Detailed inspection result and supporting measurements for one component."""

    group_name: str
    image_name: str
    stencil_value: int
    component_name: str
    mask_category: str
    status: PresenceStatus
    confidence: float
    pixel_area: int
    interior_pixels_3x3: int
    local_dx: float
    local_dy: float
    local_align_accepted: bool
    roi_intensity_std: float
    core_intensity_std: float
    roi_edge_density: float
    core_edge_density: float
    boundary_edge_recall: float
    lab_delta_vs_ring: float
    empty_hole_score: float
    reason: str


@dataclass
class ImageInspectionResult:
    """Complete inspection output for a single physical image."""

    group_name: str
    image_name: str
    is_digitally_modified_variant: bool
    is_genuine_physical_defect_case: bool
    alignment: AlignmentResult
    records: list[ComponentInspectionRecord]

    def status_counts(self) -> dict[str, int]:
        """Return counts per PresenceStatus."""
        counts = {s.value: 0 for s in PresenceStatus}
        for rec in self.records:
            counts[rec.status.value] += 1
        return counts

    def to_dataframe(self) -> pd.DataFrame:
        """Convert component records to a Pandas DataFrame."""
        rows = [
            {
                "group_name": r.group_name,
                "image_name": r.image_name,
                "stencil_value": r.stencil_value,
                "component_name": r.component_name,
                "mask_category": r.mask_category,
                "status": r.status.value,
                "confidence": round(r.confidence, 4),
                "pixel_area": r.pixel_area,
                "interior_pixels_3x3": r.interior_pixels_3x3,
                "local_dx": round(r.local_dx, 2),
                "local_dy": round(r.local_dy, 2),
                "local_align_accepted": r.local_align_accepted,
                "roi_intensity_std": round(r.roi_intensity_std, 2),
                "core_intensity_std": round(r.core_intensity_std, 2),
                "roi_edge_density": round(r.roi_edge_density, 4),
                "core_edge_density": round(r.core_edge_density, 4),
                "boundary_edge_recall": round(r.boundary_edge_recall, 4),
                "lab_delta_vs_ring": round(r.lab_delta_vs_ring, 2),
                "empty_hole_score": round(r.empty_hole_score, 4),
                "reason": r.reason,
            }
            for r in self.records
        ]
        return pd.DataFrame(rows)


def _detect_empty_hole_score(
    bg_gray: np.ndarray,
    bg_edges: np.ndarray,
    roi_mask: np.ndarray,
    ring_mean: float,
) -> float:
    """Detect whether a fastener-sized ROI shows an empty circular hole rather than a 3D bolt.

    Returns a score in [0, 1] combining:
    - circular contour / Hough circle presence inside dilated ROI,
    - smooth darker interior (absence of bright metallic bolt facets).
    """
    ys, xs = np.where(roi_mask)
    if len(xs) == 0 or roi_mask.sum() > 150000:
        return 0.0

    ih, iw = bg_gray.shape
    x1, y1, x2, y2 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    pad = max(25, int(0.35 * max(x2 - x1 + 1, y2 - y1 + 1)))
    px1, py1 = max(0, x1 - pad), max(0, y1 - pad)
    px2, py2 = min(iw, x2 + pad + 1), min(ih, y2 + pad + 1)

    patch_gray = bg_gray[py1:py2, px1:px2]
    patch_edges = bg_edges[py1:py2, px1:px2]
    if patch_gray.shape[0] < 30 or patch_gray.shape[1] < 30:
        return 0.0

    # Check if there is a dark smooth circular core via adaptive/Otsu or intensity below ring_mean
    roi_local = roi_mask[py1:py2, px1:px2]
    core_local = cv2.erode(roi_local.astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
    if core_local.sum() < 25:
        core_local = roi_local

    core_vals = patch_gray[core_local].astype(np.float32)
    core_std = float(core_vals.std())
    core_p95 = float(np.percentile(core_vals, 95))
    core_mean = float(core_vals.mean())

    # Metallic bolts have specular/faceted contrast (p95 - mean > 25 or core_std > 18); empty holes are dim & uniform
    is_dim_and_smooth = (core_mean < ring_mean - 1.5) and (core_std < 17.5) and (core_p95 < 145.0)
    if not is_dim_and_smooth:
        return 0.0

    # Look for circular dark contour inside the ROI patch
    blurred = cv2.GaussianBlur(patch_gray, (7, 7), 1.5)
    min_r = max(8, int(0.18 * min(x2 - x1 + 1, y2 - y1 + 1)))
    max_r = max(min_r + 4, int(0.55 * max(x2 - x1 + 1, y2 - y1 + 1)))
    circles = cv2.HoughCircles(
        blurred,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=max(20, min_r),
        param1=80,
        param2=22,
        minRadius=min_r,
        maxRadius=max_r,
    )
    if circles is not None and len(circles[0]) > 0:
        # Verify at least one circle sits near ROI center and has dark interior
        rcx, rcy = (x1 + x2) / 2.0 - px1, (y1 + y2) / 2.0 - py1
        for cx, cy, cr in circles[0]:
            dist_center = float(np.hypot(cx - rcx, cy - rcy))
            if dist_center <= 0.65 * max(x2 - x1 + 1, y2 - y1 + 1):
                yy, xx = np.ogrid[: patch_gray.shape[0], : patch_gray.shape[1]]
                inside_c = ((xx - cx) ** 2 + (yy - cy) ** 2) <= (0.7 * cr) ** 2
                if inside_c.sum() > 20 and float(patch_gray[inside_c].mean()) < ring_mean - 4.0:
                    return 0.88

    # Even without Hough lock, check circular dark blob via local thresholding
    dark_thr = max(20.0, ring_mean - 12.0)
    dark_bin = ((patch_gray < dark_thr) & roi_local).astype(np.uint8)
    contours, _ = cv2.findContours(dark_bin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for cnt in contours:
        area = cv2.contourArea(cnt)
        perim = cv2.arcLength(cnt, True)
        if area > 150 and perim > 0:
            circularity = float(4.0 * np.pi * area / (perim * perim))
            if circularity > 0.60:
                return 0.78

    return 0.35 if (core_std < 15.0 and float(np.mean(patch_edges[core_local])) < 0.04) else 0.0


def inspect_component_presence(
    group_name: str,
    image_name: str,
    bg_rgba: np.ndarray,
    extraction: ComponentExtractionResult,
    alignment: AlignmentResult,
    is_digitally_modified_variant: bool,
    is_genuine_physical_defect_case: bool,
) -> ImageInspectionResult:
    """Evaluate all CAD-mapped components against the aligned physical image."""
    bg_rgb = bg_rgba[:, :, :3]
    bg_gray = cv2.cvtColor(bg_rgb, cv2.COLOR_RGB2GRAY)
    bg_lab = cv2.cvtColor(bg_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    bg_edges = cv2.Canny(cv2.GaussianBlur(bg_gray, (5, 5), 0), 50, 150) > 0
    dist_bg = cv2.distanceTransform((~bg_edges).astype(np.uint8), cv2.DIST_L2, 3)

    mask = alignment.aligned_red_mask
    ih, iw = bg_gray.shape
    records: list[ComponentInspectionRecord] = []

    for comp in extraction.components:
        # 1. Handle unrendered or unobservable CAD mask categories first
        if comp.category == MaskRegionCategory.ZERO_PIXEL_MAPPING:
            records.append(
                ComponentInspectionRecord(
                    group_name=group_name,
                    image_name=image_name,
                    stencil_value=comp.stencil_value,
                    component_name=comp.name,
                    mask_category=comp.category.value,
                    status=PresenceStatus.NOT_IN_MASK,
                    confidence=1.0,
                    pixel_area=0,
                    interior_pixels_3x3=0,
                    local_dx=0.0,
                    local_dy=0.0,
                    local_align_accepted=False,
                    roi_intensity_std=0.0,
                    core_intensity_std=0.0,
                    roi_edge_density=0.0,
                    core_edge_density=0.0,
                    boundary_edge_recall=0.0,
                    lab_delta_vs_ring=0.0,
                    empty_hole_score=0.0,
                    reason="Mapped in JSON with zero pixels in CAD mask (occluded or out of view).",
                )
            )
            continue

        if comp.category == MaskRegionCategory.BOUNDARY_OR_POTENTIALLY_UNOBSERVABLE:
            records.append(
                ComponentInspectionRecord(
                    group_name=group_name,
                    image_name=image_name,
                    stencil_value=comp.stencil_value,
                    component_name=comp.name,
                    mask_category=comp.category.value,
                    status=PresenceStatus.UNOBSERVABLE,
                    confidence=0.90,
                    pixel_area=comp.pixel_area,
                    interior_pixels_3x3=comp.interior_pixels_3x3,
                    local_dx=0.0,
                    local_dy=0.0,
                    local_align_accepted=False,
                    roi_intensity_std=0.0,
                    core_intensity_std=0.0,
                    roi_edge_density=0.0,
                    core_edge_density=0.0,
                    boundary_edge_recall=0.0,
                    lab_delta_vs_ring=0.0,
                    empty_hole_score=0.0,
                    reason=comp.category_reason,
                )
            )
            continue

        # 2. Evaluate VALID_MASK_REGION component on aligned physical image
        sv = comp.stencil_value
        comp_m = (mask == sv).astype(np.uint8)
        loc = alignment.local_refinements.get(sv)
        dx_loc = loc.dx_local if (loc and loc.accepted) else 0.0
        dy_loc = loc.dy_local if (loc and loc.accepted) else 0.0
        loc_ok = bool(loc and loc.accepted)

        if loc_ok:
            warp_m = np.float32([[1.0, 0.0, dx_loc], [0.0, 1.0, dy_loc]])
            comp_m = cv2.warpAffine(comp_m, warp_m, (iw, ih), flags=cv2.INTER_NEAREST)

        nl, labs, stats, _ = cv2.connectedComponentsWithStats(comp_m, connectivity=8)
        if nl <= 1:
            records.append(
                ComponentInspectionRecord(
                    group_name=group_name,
                    image_name=image_name,
                    stencil_value=sv,
                    component_name=comp.name,
                    mask_category=comp.category.value,
                    status=PresenceStatus.UNCERTAIN,
                    confidence=0.30,
                    pixel_area=comp.pixel_area,
                    interior_pixels_3x3=comp.interior_pixels_3x3,
                    local_dx=dx_loc,
                    local_dy=dy_loc,
                    local_align_accepted=loc_ok,
                    roi_intensity_std=0.0,
                    core_intensity_std=0.0,
                    roi_edge_density=0.0,
                    core_edge_density=0.0,
                    boundary_edge_recall=0.0,
                    lab_delta_vs_ring=0.0,
                    empty_hole_score=0.0,
                    reason="Component mask fell outside aligned image frame; marked UNCERTAIN.",
                )
            )
            continue

        bid = int(np.argmax(stats[1:, cv2.CC_STAT_AREA])) + 1
        roi = labs == bid
        roi_area = int(roi.sum())
        core = cv2.erode(roi.astype(np.uint8), np.ones((9, 9), dtype=np.uint8)) > 0
        if core.sum() < 25:
            core = roi

        dil_outer = cv2.dilate(roi.astype(np.uint8), np.ones((35, 35), dtype=np.uint8)) > 0
        dil_inner = cv2.dilate(roi.astype(np.uint8), np.ones((9, 9), dtype=np.uint8)) > 0
        ring = dil_outer & (~dil_inner)

        roi_vals = bg_gray[roi].astype(np.float32)
        core_vals = bg_gray[core].astype(np.float32)
        ring_vals = bg_gray[ring].astype(np.float32) if ring.sum() > 25 else roi_vals

        std_roi = float(roi_vals.std())
        std_core = float(core_vals.std())
        ring_mean = float(ring_vals.mean())

        edge_dens = float(np.mean(bg_edges[roi]))
        core_edge_dens = float(np.mean(bg_edges[core]))

        boundary = (
            cv2.dilate(roi.astype(np.uint8), np.ones((3, 3), dtype=np.uint8))
            - cv2.erode(roi.astype(np.uint8), np.ones((3, 3), dtype=np.uint8))
        ) > 0
        b_recall = float(np.mean(dist_bg[boundary] <= 5.0)) if boundary.sum() > 0 else 0.0
        b_recall_12 = float(np.mean(dist_bg[boundary] <= 12.0)) if boundary.sum() > 0 else 0.0

        lab_delta = (
            float(np.linalg.norm(bg_lab[core].mean(axis=0) - bg_lab[ring].mean(axis=0)))
            if ring.sum() > 25
            else 0.0
        )

        # Large structural assemblies (> 150,000 px, e.g., Box, Side cover)
        if roi_area > 150000:
            if b_recall >= 0.22 and std_roi >= 8.0:
                status = PresenceStatus.PRESENT
                conf = min(0.98, 0.55 + b_recall)
                reason = (
                    f"Large structural component aligned with physical edges "
                    f"(boundary_recall={b_recall:.2f}, std={std_roi:.1f})."
                )
            else:
                status = PresenceStatus.UNCERTAIN
                conf = 0.45
                reason = (
                    f"Large structural component has weak boundary alignment "
                    f"(boundary_recall={b_recall:.2f}); routed to UNCERTAIN."
                )
            hole_score = 0.0
        else:
            # Fastener / washer / small sub-part decision logic
            hole_score = _detect_empty_hole_score(bg_gray, bg_edges, roi, ring_mean)

            # Case A: Positive evidence of bare painted parent surface (e.g., digitally/physically missing bolt with no hole)
            if std_roi < 4.0 and edge_dens < 0.002 and lab_delta < 2.0:
                status = PresenceStatus.ABSENT
                conf = 0.92
                reason = (
                    f"Uniform bare parent surface inside ROI (std={std_roi:.2f}, "
                    f"edge_dens={edge_dens:.4f}, lab_delta={lab_delta:.2f}); positive absence evidence."
                )
            # Case B: Positive evidence of empty circular mounting hole (e.g., TestCase2 missing top bolts)
            elif hole_score >= 0.70 and b_recall < 0.20 and std_roi < 16.0:
                status = PresenceStatus.ABSENT
                conf = min(0.95, hole_score)
                reason = (
                    f"Empty recessed circular mounting hole detected (hole_score={hole_score:.2f}, "
                    f"std={std_roi:.1f}, boundary_recall={b_recall:.2f})."
                )
            # Case C: Ambiguous / corrupted / displaced / dim-interior / weak-cue regions -> UNCERTAIN
            elif (
                (core_edge_dens < 0.004 and std_core < 17.5 and b_recall < 0.35)
                or (std_roi < 16.0 and b_recall < 0.25)
                or (std_roi >= 20.0 and b_recall_12 < 0.12 and not loc_ok and hole_score == 0.0)
            ):
                status = PresenceStatus.UNCERTAIN
                conf = 0.45
                reason = (
                    f"Ambiguous or degraded visual cues (std={std_roi:.1f}, core_std={std_core:.1f}, "
                    f"core_edge={core_edge_dens:.4f}, boundary_recall={b_recall:.2f}); "
                    "cannot confirm presence or absence reliably."
                )
            # Case D: Clear fastener/washer texture + edges + contrast
            elif (std_roi >= 16.5 and (edge_dens >= 0.007 or b_recall >= 0.25)):
                status = PresenceStatus.PRESENT
                conf = min(
                    0.96,
                    0.50 + 0.25 * min(1.0, std_roi / 35.0) + 0.25 * min(1.0, max(b_recall, edge_dens * 12.0)),
                )
                reason = (
                    f"Metallic/3D component signature verified (std={std_roi:.1f}, "
                    f"edge_dens={edge_dens:.4f}, boundary_recall={b_recall:.2f})."
                )
            else:
                status = PresenceStatus.UNCERTAIN
                conf = 0.40
                reason = (
                    f"Borderline component metrics (std={std_roi:.1f}, edge_dens={edge_dens:.4f}, "
                    f"boundary_recall={b_recall:.2f}); defaulted to UNCERTAIN."
                )

        records.append(
            ComponentInspectionRecord(
                group_name=group_name,
                image_name=image_name,
                stencil_value=sv,
                component_name=comp.name,
                mask_category=comp.category.value,
                status=status,
                confidence=conf,
                pixel_area=comp.pixel_area,
                interior_pixels_3x3=comp.interior_pixels_3x3,
                local_dx=dx_loc,
                local_dy=dy_loc,
                local_align_accepted=loc_ok,
                roi_intensity_std=std_roi,
                core_intensity_std=std_core,
                roi_edge_density=edge_dens,
                core_edge_density=core_edge_dens,
                boundary_edge_recall=b_recall,
                lab_delta_vs_ring=lab_delta,
                empty_hole_score=hole_score,
                reason=reason,
            )
        )

    return ImageInspectionResult(
        group_name=group_name,
        image_name=image_name,
        is_digitally_modified_variant=is_digitally_modified_variant,
        is_genuine_physical_defect_case=is_genuine_physical_defect_case,
        alignment=alignment,
        records=records,
    )
