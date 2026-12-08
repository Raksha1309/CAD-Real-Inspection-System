"""Milestone 3: Experimental edge/gradient/ECC + local ROI alignment with numerical validation."""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from src.data.components import (
    ComponentExtractionResult,
    ExtractedComponent,
    MaskRegionCategory,
)


@dataclass
class AlignmentMetrics:
    """Numerical alignment quality metrics inside the CAD assembly region."""

    cad_edge_match_5px: float
    chamfer_mean_dist_px: float
    grad_corr: float


@dataclass
class LocalROIAlignment:
    """Per-component local refinement result."""

    stencil_value: int
    name: str
    dx_local: float
    dy_local: float
    peak_corr: float
    peak_sharpness: float
    edge_match_before: float
    edge_match_after: float
    accepted: bool
    reason: str


@dataclass
class AlignmentResult:
    """Complete global + local alignment output and validation status."""

    group_name: str
    bg_image_name: str
    scale_x: float
    scale_y: float
    chosen_method: str  # "identity", "edge_shift", "ecc_euclidean"
    global_warp_2x3: np.ndarray  # Maps FG/Mask coords -> BG coords
    global_accepted: bool
    validation_notes: list[str]
    metrics_before: AlignmentMetrics
    metrics_after_global: AlignmentMetrics
    aligned_fg_rgb: np.ndarray
    aligned_red_mask: np.ndarray
    local_refinements: dict[int, LocalROIAlignment] = field(default_factory=dict)


def _sobel_grad_mag(gray: np.ndarray) -> np.ndarray:
    """Compute blurred Sobel gradient magnitude as float32."""
    blurred = cv2.GaussianBlur(gray, (5, 5), 1.0)
    gx = cv2.Sobel(blurred, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(blurred, cv2.CV_32F, 0, 1, ksize=3)
    return np.hypot(gx, gy)


def _evaluate_alignment_metrics(
    bg_gray: np.ndarray,
    fg_gray: np.ndarray,
    red_mask: np.ndarray,
) -> AlignmentMetrics:
    """Evaluate CAD-to-Real edge proximity, Chamfer distance, and gradient correlation."""
    fg_silhouette = (red_mask > 0).astype(np.uint8)
    roi_dil = cv2.dilate(fg_silhouette, np.ones((31, 31), dtype=np.uint8)) > 0

    fg_edges = cv2.Canny(cv2.GaussianBlur(fg_gray, (5, 5), 0), 30, 100) > 0
    bg_edges = cv2.Canny(cv2.GaussianBlur(bg_gray, (5, 5), 0), 50, 150) > 0

    # Distance from each pixel to the nearest physical BG edge
    inv_bg = (~bg_edges).astype(np.uint8)
    dist_map = cv2.distanceTransform(inv_bg, cv2.DIST_L2, 3)

    cad_edge_pts = fg_edges & roi_dil
    if np.any(cad_edge_pts):
        dists = np.minimum(dist_map[cad_edge_pts], 30.0)
        edge_match_5px = float(np.mean(dists <= 5.0))
        chamfer_mean = float(np.mean(dists))
    else:
        edge_match_5px = 0.0
        chamfer_mean = 30.0

    # Normalized gradient correlation inside dilated assembly ROI
    bg_g = _sobel_grad_mag(bg_gray)[roi_dil]
    fg_g = _sobel_grad_mag(fg_gray)[roi_dil]
    bg_z = bg_g - float(bg_g.mean())
    fg_z = fg_g - float(fg_g.mean())
    denom = float(np.linalg.norm(bg_z) * np.linalg.norm(fg_z))
    grad_corr = float(np.dot(bg_z, fg_z) / denom) if denom > 1e-6 else 0.0

    return AlignmentMetrics(
        cad_edge_match_5px=edge_match_5px,
        chamfer_mean_dist_px=chamfer_mean,
        grad_corr=grad_corr,
    )


def _warp_cad_and_mask(
    fg_rgb: np.ndarray,
    red_mask: np.ndarray,
    warp_2x3: np.ndarray,
    target_wh: tuple[int, int],
) -> tuple[np.ndarray, np.ndarray]:
    """Warp FG CAD image (bilinear) and stencil mask (nearest-neighbor to preserve IDs)."""
    w, h = target_wh
    warped_fg = cv2.warpAffine(
        fg_rgb[:, :, :3],
        warp_2x3,
        (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0, 0, 0),
    )
    warped_mask = cv2.warpAffine(
        red_mask,
        warp_2x3,
        (w, h),
        flags=cv2.INTER_NEAREST,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )
    return warped_fg, warped_mask


def _is_warp_sane(warp_2x3: np.ndarray, width: int, height: int) -> tuple[bool, str]:
    """Check rotation, scale, and translation sanity bounds."""
    a, b, tx = float(warp_2x3[0, 0]), float(warp_2x3[0, 1]), float(warp_2x3[0, 2])
    c, d, ty = float(warp_2x3[1, 0]), float(warp_2x3[1, 1]), float(warp_2x3[1, 2])
    sx = float(np.hypot(a, c))
    sy = float(np.hypot(b, d))
    rot_deg = float(np.degrees(np.arctan2(c, a)))

    if not (0.85 <= sx <= 1.15 and 0.85 <= sy <= 1.15):
        return False, f"Scale drift out of bounds (sx={sx:.3f}, sy={sy:.3f})"
    if abs(rot_deg) > 12.0:
        return False, f"Rotation out of bounds ({rot_deg:.2f} deg)"
    if abs(tx) > 0.15 * width or abs(ty) > 0.15 * height:
        return False, f"Translation out of bounds (tx={tx:.1f}, ty={ty:.1f})"
    return True, "ok"


def _estimate_edge_translation(
    bg_gray: np.ndarray,
    fg_gray: np.ndarray,
    red_mask: np.ndarray,
    search_margin_px: int = 80,
) -> tuple[float, float]:
    """Estimate coarse 2D translation via downscaled blurred-edge template matching."""
    ys, xs = np.where(red_mask > 0)
    if len(xs) == 0:
        return 0.0, 0.0

    scale = 0.25
    bg_s = cv2.resize(bg_gray, (0, 0), fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    fg_s = cv2.resize(fg_gray, (0, 0), fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

    bg_e = cv2.GaussianBlur(cv2.Canny(bg_s, 40, 120).astype(np.float32), (7, 7), 1.5)
    fg_e = cv2.GaussianBlur(cv2.Canny(fg_s, 30, 100).astype(np.float32), (7, 7), 1.5)

    x1 = max(0, int(xs.min() * scale))
    y1 = max(0, int(ys.min() * scale))
    x2 = min(fg_s.shape[1], int(xs.max() * scale) + 1)
    y2 = min(fg_s.shape[0], int(ys.max() * scale) + 1)

    tmpl = fg_e[y1:y2, x1:x2]
    if tmpl.shape[0] < 10 or tmpl.shape[1] < 10:
        return 0.0, 0.0

    margin = int(search_margin_px * scale)
    sx1 = max(0, x1 - margin)
    sy1 = max(0, y1 - margin)
    sx2 = min(bg_s.shape[1], x2 + margin)
    sy2 = min(bg_s.shape[0], y2 + margin)
    search = bg_e[sy1:sy2, sx1:sx2]

    if search.shape[0] <= tmpl.shape[0] or search.shape[1] <= tmpl.shape[1]:
        return 0.0, 0.0

    res = cv2.matchTemplate(search, tmpl, cv2.TM_CCOEFF_NORMED)
    _, _, _, max_loc = cv2.minMaxLoc(res)
    dx = ((sx1 + max_loc[0]) - x1) / scale
    dy = ((sy1 + max_loc[1]) - y1) / scale
    return float(dx), float(dy)


def _refine_local_roi(
    comp: ExtractedComponent,
    bg_gray: np.ndarray,
    fg_gray_aligned: np.ndarray,
    mask_aligned: np.ndarray,
    search_radius: int = 35,
) -> LocalROIAlignment:
    """Perform bounded local ROI template refinement and validate numerically."""
    binary = (mask_aligned == comp.stencil_value).astype(np.uint8)
    if binary.sum() == 0:
        return LocalROIAlignment(
            stencil_value=comp.stencil_value,
            name=comp.name,
            dx_local=0.0,
            dy_local=0.0,
            peak_corr=0.0,
            peak_sharpness=0.0,
            edge_match_before=0.0,
            edge_match_after=0.0,
            accepted=False,
            reason="Component absent from aligned mask.",
        )

    # Skip huge parent chassis (>15% of image area) for local translation
    if comp.pixel_area > 0.15 * binary.size:
        return LocalROIAlignment(
            stencil_value=comp.stencil_value,
            name=comp.name,
            dx_local=0.0,
            dy_local=0.0,
            peak_corr=1.0,
            peak_sharpness=0.0,
            edge_match_before=0.0,
            edge_match_after=0.0,
            accepted=False,
            reason="Large structural chassis component; local translation skipped.",
        )

    num_labels, _, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    if num_labels <= 1:
        return LocalROIAlignment(
            stencil_value=comp.stencil_value,
            name=comp.name,
            dx_local=0.0,
            dy_local=0.0,
            peak_corr=0.0,
            peak_sharpness=0.0,
            edge_match_before=0.0,
            edge_match_after=0.0,
            accepted=False,
            reason="No connected component in aligned mask.",
        )

    best_id = int(np.argmax(stats[1:, cv2.CC_STAT_AREA])) + 1
    x, y, w, h, _ = [int(v) for v in stats[best_id]]
    pad = 12
    ih, iw = bg_gray.shape[:2]
    tx1, ty1 = max(0, x - pad), max(0, y - pad)
    tx2, ty2 = min(iw, x + w + pad), min(ih, y + h + pad)

    sx1, sy1 = max(0, tx1 - search_radius), max(0, ty1 - search_radius)
    sx2, sy2 = min(iw, tx2 + search_radius), min(ih, ty2 + search_radius)

    fg_patch = cv2.GaussianBlur(
        cv2.Canny(cv2.GaussianBlur(fg_gray_aligned[ty1:ty2, tx1:tx2], (5, 5), 0), 30, 100).astype(np.float32),
        (7, 7),
        1.5,
    )
    bg_search = cv2.GaussianBlur(
        cv2.Canny(cv2.GaussianBlur(bg_gray[sy1:sy2, sx1:sx2], (5, 5), 0), 50, 150).astype(np.float32),
        (7, 7),
        1.5,
    )

    if bg_search.shape[0] <= fg_patch.shape[0] or bg_search.shape[1] <= fg_patch.shape[1]:
        return LocalROIAlignment(
            stencil_value=comp.stencil_value,
            name=comp.name,
            dx_local=0.0,
            dy_local=0.0,
            peak_corr=0.0,
            peak_sharpness=0.0,
            edge_match_before=0.0,
            edge_match_after=0.0,
            accepted=False,
            reason="ROI near image border; insufficient search margin.",
        )

    res = cv2.matchTemplate(bg_search, fg_patch, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(res)
    med_val = float(np.median(res))
    sharpness = float(max_val - med_val)

    dx = float((sx1 + max_loc[0]) - tx1)
    dy = float((sy1 + max_loc[1]) - ty1)

    # Evaluate edge match before and after local shift on component boundary
    comp_fg_edges = cv2.Canny(cv2.GaussianBlur(fg_gray_aligned[ty1:ty2, tx1:tx2], (5, 5), 0), 30, 100) > 0
    bg_edges_search = cv2.Canny(cv2.GaussianBlur(bg_gray[sy1:sy2, sx1:sx2], (5, 5), 0), 50, 150) > 0
    dist_search = cv2.distanceTransform((~bg_edges_search).astype(np.uint8), cv2.DIST_L2, 3)

    ox0, oy0 = tx1 - sx1, ty1 - sy1
    ox1, oy1 = int(ox0 + dx), int(oy0 + dy)
    th, tw = comp_fg_edges.shape
    if np.any(comp_fg_edges):
        em_before = float(np.mean(dist_search[oy0 : oy0 + th, ox0 : ox0 + tw][comp_fg_edges] <= 5.0))
        em_after = float(np.mean(dist_search[oy1 : oy1 + th, ox1 : ox1 + tw][comp_fg_edges] <= 5.0))
    else:
        em_before = 0.0
        em_after = 0.0

    # Accept only if edge-template correlation and sharpness are strong AND edge match improves or stays high
    accepted = (
        max_val >= 0.22
        and sharpness >= 0.14
        and (em_after >= em_before + 0.02 or (em_after >= 0.55 and em_after >= em_before))
    )
    reason = (
        f"Accepted local shift ({dx:+.1f}, {dy:+.1f}) px: corr={max_val:.3f}, "
        f"sharpness={sharpness:.3f}, edge_5px {em_before:.2f}->{em_after:.2f}"
        if accepted
        else f"Rejected local shift ({dx:+.1f}, {dy:+.1f}) px: corr={max_val:.3f}, "
        f"sharpness={sharpness:.3f}, edge_5px {em_before:.2f}->{em_after:.2f}"
    )

    return LocalROIAlignment(
        stencil_value=comp.stencil_value,
        name=comp.name,
        dx_local=dx if accepted else 0.0,
        dy_local=dy if accepted else 0.0,
        peak_corr=float(max_val),
        peak_sharpness=sharpness,
        edge_match_before=em_before,
        edge_match_after=em_after if accepted else em_before,
        accepted=accepted,
        reason=reason,
    )


def align_cad_to_physical(
    group_name: str,
    bg_image_name: str,
    bg_rgba: np.ndarray,
    fg_rgba: np.ndarray,
    extraction: ComponentExtractionResult,
) -> AlignmentResult:
    """Run multi-stage Edge + Gradient + ECC global alignment and local ROI refinement."""
    bg_rgb = bg_rgba[:, :, :3]
    fg_rgb = fg_rgba[:, :, :3]
    bg_h, bg_w = bg_rgb.shape[:2]
    fg_h, fg_w = fg_rgb.shape[:2]

    scale_x = bg_w / fg_w
    scale_y = bg_h / fg_h
    if (fg_w, fg_h) != (bg_w, bg_h):
        fg_scaled = cv2.resize(fg_rgb, (bg_w, bg_h), interpolation=cv2.INTER_LINEAR)
        mask_scaled = cv2.resize(
            extraction.red_mask, (bg_w, bg_h), interpolation=cv2.INTER_NEAREST
        )
    else:
        fg_scaled = fg_rgb
        mask_scaled = extraction.red_mask

    bg_gray = cv2.cvtColor(bg_rgb, cv2.COLOR_RGB2GRAY)
    fg_gray = cv2.cvtColor(fg_scaled, cv2.COLOR_RGB2GRAY)

    identity_warp = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32)
    metrics_before = _evaluate_alignment_metrics(bg_gray, fg_gray, mask_scaled)

    candidates: list[tuple[str, np.ndarray, AlignmentMetrics]] = [
        ("identity", identity_warp, metrics_before)
    ]
    notes: list[str] = [
        f"Identity baseline: edge_5px={metrics_before.cad_edge_match_5px:.3f}, "
        f"chamfer={metrics_before.chamfer_mean_dist_px:.2f}px, grad_corr={metrics_before.grad_corr:.3f}"
    ]

    # Candidate 1: Coarse Edge-Based Translation
    dx_e, dy_e = _estimate_edge_translation(bg_gray, fg_gray, mask_scaled)
    edge_warp = np.array([[1.0, 0.0, dx_e], [0.0, 1.0, dy_e]], dtype=np.float32)
    sane_e, sane_msg_e = _is_warp_sane(edge_warp, bg_w, bg_h)
    if sane_e and (abs(dx_e) > 0.5 or abs(dy_e) > 0.5):
        fg_e, m_e = _warp_cad_and_mask(fg_scaled, mask_scaled, edge_warp, (bg_w, bg_h))
        met_e = _evaluate_alignment_metrics(bg_gray, cv2.cvtColor(fg_e, cv2.COLOR_RGB2GRAY), m_e)
        candidates.append(("edge_shift", edge_warp, met_e))
        notes.append(
            f"Edge-shift ({dx_e:+.1f}, {dy_e:+.1f}): edge_5px={met_e.cad_edge_match_5px:.3f}, "
            f"chamfer={met_e.chamfer_mean_dist_px:.2f}px, grad_corr={met_e.grad_corr:.3f}"
        )
    else:
        notes.append(f"Edge-shift skipped/unchanged (dx={dx_e:.1f}, dy={dy_e:.1f}, {sane_msg_e})")

    # Candidate 2: Gradient-based ECC Euclidean refinement (on downscaled 0.5x assembly ROI for speed & stability)
    ys, xs = np.where(mask_scaled > 0)
    if len(xs) > 0:
        ecc_scale = 0.5
        bg_half = cv2.resize(bg_gray, (0, 0), fx=ecc_scale, fy=ecc_scale, interpolation=cv2.INTER_AREA)
        fg_half = cv2.resize(fg_gray, (0, 0), fx=ecc_scale, fy=ecc_scale, interpolation=cv2.INTER_AREA)
        mask_half = cv2.resize(mask_scaled, (bg_half.shape[1], bg_half.shape[0]), interpolation=cv2.INTER_NEAREST)

        bg_g = cv2.GaussianBlur(_sobel_grad_mag(bg_half), (5, 5), 1.0)
        fg_g = cv2.GaussianBlur(_sobel_grad_mag(fg_half), (5, 5), 1.0)
        roi_mask = cv2.dilate((mask_half > 0).astype(np.uint8), np.ones((21, 21), dtype=np.uint8))

        warp_ecc_half = np.eye(2, 3, dtype=np.float32)
        criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 80, 1e-4)
        try:
            _, warp_ecc_half = cv2.findTransformECC(
                fg_g,
                bg_g,
                warp_ecc_half,
                cv2.MOTION_EUCLIDEAN,
                criteria,
                inputMask=roi_mask,
            )
            warp_ecc = warp_ecc_half.copy()
            warp_ecc[0, 2] /= ecc_scale
            warp_ecc[1, 2] /= ecc_scale
            sane_ecc, sane_msg_ecc = _is_warp_sane(warp_ecc, bg_w, bg_h)
            if sane_ecc:
                fg_c, m_c = _warp_cad_and_mask(fg_scaled, mask_scaled, warp_ecc, (bg_w, bg_h))
                met_c = _evaluate_alignment_metrics(
                    bg_gray, cv2.cvtColor(fg_c, cv2.COLOR_RGB2GRAY), m_c
                )
                candidates.append(("ecc_euclidean", warp_ecc, met_c))
                notes.append(
                    f"ECC-Euclidean (tx={warp_ecc[0,2]:+.1f}, ty={warp_ecc[1,2]:+.1f}): "
                    f"edge_5px={met_c.cad_edge_match_5px:.3f}, "
                    f"chamfer={met_c.chamfer_mean_dist_px:.2f}px, grad_corr={met_c.grad_corr:.3f}"
                )
            else:
                notes.append(f"ECC-Euclidean rejected by sanity bounds: {sane_msg_ecc}")
        except cv2.error as exc:
            notes.append(f"ECC-Euclidean did not converge; rejected ({exc.err}).")

    # Select best candidate only if it meaningfully improves composite alignment over identity
    def _score(m: AlignmentMetrics) -> float:
        return 0.5 * m.cad_edge_match_5px + 0.5 * m.grad_corr - 0.02 * m.chamfer_mean_dist_px

    base_score = _score(metrics_before)
    best_name, best_warp, best_metrics = candidates[0]
    best_score = base_score
    for cname, cwarp, cmet in candidates[1:]:
        sc = _score(cmet)
        # Require meaningful composite gain AND non-degrading Chamfer distance & edge match
        if (
            sc > best_score + 0.02
            and cmet.chamfer_mean_dist_px <= metrics_before.chamfer_mean_dist_px + 0.05
            and cmet.cad_edge_match_5px >= metrics_before.cad_edge_match_5px + 0.02
        ):
            best_name, best_warp, best_metrics, best_score = cname, cwarp, cmet, sc

    global_accepted = best_name != "identity"
    if not global_accepted:
        notes.append(
            "Validation decision: Kept identity global transform (candidates did not beat baseline margin)."
        )
    else:
        notes.append(f"Validation decision: Accepted global transform '{best_name}'.")

    aligned_fg, aligned_mask = _warp_cad_and_mask(fg_scaled, mask_scaled, best_warp, (bg_w, bg_h))
    aligned_fg_gray = cv2.cvtColor(aligned_fg, cv2.COLOR_RGB2GRAY)

    # Stage C: Local ROI refinement for valid components
    local_refinements: dict[int, LocalROIAlignment] = {}
    for comp in extraction.components:
        if comp.category == MaskRegionCategory.VALID_MASK_REGION:
            local_refinements[comp.stencil_value] = _refine_local_roi(
                comp=comp,
                bg_gray=bg_gray,
                fg_gray_aligned=aligned_fg_gray,
                mask_aligned=aligned_mask,
            )

    return AlignmentResult(
        group_name=group_name,
        bg_image_name=bg_image_name,
        scale_x=scale_x,
        scale_y=scale_y,
        chosen_method=best_name,
        global_warp_2x3=best_warp,
        global_accepted=global_accepted,
        validation_notes=notes,
        metrics_before=metrics_before,
        metrics_after_global=best_metrics,
        aligned_fg_rgb=aligned_fg,
        aligned_red_mask=aligned_mask,
        local_refinements=local_refinements,
    )
