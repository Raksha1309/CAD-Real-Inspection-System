"""Milestone 2: Red-channel mask extraction and component geometry analysis."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Sequence

import cv2
import numpy as np

from src.data.loader import ComponentMapping, SampleGroupData


class MaskRegionCategory(str, Enum):
    """Classification of a mapped CAD component within a rendered stencil mask."""

    VALID_MASK_REGION = "Valid mask region"
    ZERO_PIXEL_MAPPING = "Zero-pixel mapping"
    BOUNDARY_OR_POTENTIALLY_UNOBSERVABLE = "Boundary-only or potentially unobservable region"


@dataclass
class ExtractedComponent:
    """Extracted geometric properties and mask classification for one CAD component."""

    stencil_value: int
    name: str
    node_id: int
    category: MaskRegionCategory
    pixel_area: int
    interior_pixels_3x3: int
    connected_components: int
    largest_cc_area: int
    max_half_width_px: float
    bbox_xyxy: tuple[int, int, int, int] | None  # (x1, y1, x2, y2) inclusive on full mask
    largest_cc_bbox_xyxy: tuple[int, int, int, int] | None
    centroid_xy: tuple[float, float] | None
    largest_cc_centroid_xy: tuple[float, float] | None
    category_reason: str


@dataclass
class ComponentExtractionResult:
    """Full component extraction output for a sample group."""

    group_name: str
    red_mask: np.ndarray  # Unmodified 2D uint8 Red-channel stencil map
    components: list[ExtractedComponent]

    def summary_counts(self) -> dict[str, int]:
        """Return counts of components in each MaskRegionCategory."""
        counts = {cat.value: 0 for cat in MaskRegionCategory}
        for comp in self.components:
            counts[comp.category.value] += 1
        return counts


def extract_red_channel_mask(mask_rgb: np.ndarray) -> np.ndarray:
    """Extract the Red channel from an RGB/BGR-decoded BMP mask without modifying values.

    Note: SampleGroupData.mask.array is loaded via Pillow in RGB order, so channel 0 is Red.
    """
    if mask_rgb.ndim != 3 or mask_rgb.shape[2] < 3:
        raise ValueError(f"Expected 3-channel mask image, got shape {mask_rgb.shape}")
    # Return a read-only copy so downstream steps cannot mutate original stencil values.
    red = mask_rgb[:, :, 0].copy()
    red.setflags(write=False)
    return red


def _classify_mask_region(
    pixel_area: int,
    interior_pixels_3x3: int,
    connected_components: int,
    largest_cc_area: int,
    max_half_width_px: float,
    min_valid_area: int = 250,
) -> tuple[MaskRegionCategory, str]:
    """Classify component mask region using multi-feature geometry (not erosion alone)."""
    if pixel_area == 0:
        return (
            MaskRegionCategory.ZERO_PIXEL_MAPPING,
            "No pixels in Red channel carry this StencilValue.",
        )

    # Purely 1-px fragmented boundary/anti-aliasing bleed: no solid 2D core and small largest CC.
    if interior_pixels_3x3 == 0 and max_half_width_px < 1.5 and largest_cc_area < min_valid_area:
        return (
            MaskRegionCategory.BOUNDARY_OR_POTENTIALLY_UNOBSERVABLE,
            (
                f"Fragmented 1-px boundary pixels (cc={connected_components}, "
                f"largest_cc={largest_cc_area} px, max_radius={max_half_width_px:.2f} px, "
                f"interior_3x3=0); likely stencil anti-aliasing or extreme edge sliver."
            ),
        )

    if largest_cc_area < min_valid_area and interior_pixels_3x3 < 50:
        return (
            MaskRegionCategory.BOUNDARY_OR_POTENTIALLY_UNOBSERVABLE,
            (
                f"Very small contiguous region (largest_cc={largest_cc_area} px, "
                f"interior_3x3={interior_pixels_3x3} px); potentially unobservable in real image."
            ),
        )

    return (
        MaskRegionCategory.VALID_MASK_REGION,
        (
            f"Coherent surface region (area={pixel_area} px, largest_cc={largest_cc_area} px, "
            f"interior_3x3={interior_pixels_3x3} px, max_radius={max_half_width_px:.2f} px)."
        ),
    )


def extract_components(
    group: SampleGroupData,
    min_valid_area: int = 250,
) -> ComponentExtractionResult:
    """Extract all mapped components, their geometry, and visibility categories."""
    red_mask = extract_red_channel_mask(group.mask.array)
    kernel3 = np.ones((3, 3), dtype=np.uint8)
    extracted: list[ExtractedComponent] = []

    for mapping in group.mappings:
        sv = mapping.stencil_value
        binary = (red_mask == sv).astype(np.uint8)
        pixel_area = int(binary.sum())

        if pixel_area == 0:
            extracted.append(
                ExtractedComponent(
                    stencil_value=sv,
                    name=mapping.name,
                    node_id=mapping.node_id,
                    category=MaskRegionCategory.ZERO_PIXEL_MAPPING,
                    pixel_area=0,
                    interior_pixels_3x3=0,
                    connected_components=0,
                    largest_cc_area=0,
                    max_half_width_px=0.0,
                    bbox_xyxy=None,
                    largest_cc_bbox_xyxy=None,
                    centroid_xy=None,
                    largest_cc_centroid_xy=None,
                    category_reason="No pixels in Red channel carry this StencilValue.",
                )
            )
            continue

        ys, xs = np.where(binary > 0)
        bbox_xyxy = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
        centroid_xy = (float(xs.mean()), float(ys.mean()))

        eroded = cv2.erode(binary, kernel3, iterations=1)
        interior_px = int(eroded.sum())

        # Compute distance transform inside bounding box for speed and thickness estimation
        x1, y1, x2, y2 = bbox_xyxy
        pad_bin = np.pad(binary[y1 : y2 + 1, x1 : x2 + 1], pad_width=1, mode="constant")
        dist = cv2.distanceTransform(pad_bin, cv2.DIST_L2, 3)
        max_half_width = float(dist.max())

        num_labels, _, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)
        cc_count = int(num_labels - 1)
        if cc_count > 0:
            areas = stats[1:, cv2.CC_STAT_AREA]
            best_idx = int(np.argmax(areas)) + 1
            lx, ly, lw, lh, l_area = [int(v) for v in stats[best_idx]]
            largest_cc_bbox = (lx, ly, lx + lw - 1, ly + lh - 1)
            largest_cc_centroid = (float(centroids[best_idx][0]), float(centroids[best_idx][1]))
        else:
            l_area = 0
            largest_cc_bbox = None
            largest_cc_centroid = None

        category, reason = _classify_mask_region(
            pixel_area=pixel_area,
            interior_pixels_3x3=interior_px,
            connected_components=cc_count,
            largest_cc_area=l_area,
            max_half_width_px=max_half_width,
            min_valid_area=min_valid_area,
        )

        extracted.append(
            ExtractedComponent(
                stencil_value=sv,
                name=mapping.name,
                node_id=mapping.node_id,
                category=category,
                pixel_area=pixel_area,
                interior_pixels_3x3=interior_px,
                connected_components=cc_count,
                largest_cc_area=l_area,
                max_half_width_px=max_half_width,
                bbox_xyxy=bbox_xyxy,
                largest_cc_bbox_xyxy=largest_cc_bbox,
                centroid_xy=centroid_xy,
                largest_cc_centroid_xy=largest_cc_centroid,
                category_reason=reason,
            )
        )

    return ComponentExtractionResult(
        group_name=group.group_name,
        red_mask=red_mask,
        components=extracted,
    )
