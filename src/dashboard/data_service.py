"""Dashboard data access, upload safety, run management, filtering, and PDF export."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import cv2
import matplotlib
import numpy as np
import pandas as pd
from PIL import Image

matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.pyplot as plt

from src.data.components import ComponentExtractionResult, extract_components
from src.data.loader import DatasetSummary, SampleGroupData, discover_and_load_dataset
from src.inspection.alignment import AlignmentResult, align_cad_to_physical
from src.inspection.presence import ImageInspectionResult, PresenceStatus, inspect_component_presence
from src.visualization.overlays import (
    save_alignment_diagnostic,
    save_annotated_inspection_image,
)

SUPPORTED_UPLOAD_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp"}


@dataclass
class InspectionEntry:
    """Represents one available inspection record (pre-computed pipeline or dashboard run)."""

    entry_id: str
    source: str  # "pipeline" or "dashboard_run"
    group_name: str
    image_name: str
    evaluation_category: str
    global_alignment_method: str
    edge_match_5px_after: float
    chamfer_dist_after_px: float
    counts: dict[str, int]
    absent_components: str
    uncertain_components: str
    report_csv_path: Path
    annotated_image_path: Path
    alignment_diagnostic_path: Path
    physical_image_path: Path | None
    timestamp: str = ""


def _rel_to_root(path: Path, root: Path) -> str:
    """Return path relative to root when possible, falling back to string path."""
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


def _resolve_stored_path(root: Path, stored: str) -> Path:
    """Resolve a stored relative or absolute artifact path."""
    p = Path(stored)
    return p if p.is_absolute() else root / p


def get_dashboard_dirs(project_root: Path | str | None = None) -> dict[str, Path]:
    """Return canonical relative dashboard and pipeline directories."""
    root = Path(project_root) if project_root is not None else Path(".")
    is_default_root = project_root is None or Path(project_root) == Path(".")
    env_output = os.environ.get("OUTPUT_DIR", "").strip() if is_default_root else ""
    env_upload = os.environ.get("UPLOAD_DIR", "").strip() if is_default_root else ""

    outputs_dir = Path(env_output) if env_output else root / "outputs"
    dashboard_dir = outputs_dir / "dashboard"
    uploads_dir = Path(env_upload) if env_upload else dashboard_dir / "uploads"

    return {
        "root": root,
        "outputs": outputs_dir,
        "annotated": outputs_dir / "annotated",
        "reports": outputs_dir / "reports",
        "dashboard": dashboard_dir,
        "uploads": uploads_dir,
        "runs": dashboard_dir / "runs",
    }


def load_dataset_summary_safe(project_root: Path | str | None = None) -> tuple[DatasetSummary | None, str | None]:
    """Load dataset cleanly via existing Milestone 1 loader, returning error string on failure."""
    try:
        is_default_root = project_root is None or Path(project_root) == Path(".")
        env_dataset = os.environ.get("DATASET_DIR", "").strip() if is_default_root else ""
        explicit_root = env_dataset if env_dataset else None
        ds = discover_and_load_dataset(workspace_root=project_root, explicit_root=explicit_root)
        return ds, None
    except Exception as exc:
        return None, str(exc)


def load_dataset_json_metadata(project_root: Path | str | None = None) -> dict[str, Any] | None:
    """Load outputs/reports/dataset_summary.json if present."""
    dirs = get_dashboard_dirs(project_root)
    p = dirs["reports"] / "dataset_summary.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def load_markdown_evaluation_report(project_root: Path | str | None = None) -> str | None:
    """Load outputs/reports/evaluation_summary.md if present."""
    dirs = get_dashboard_dirs(project_root)
    p = dirs["reports"] / "evaluation_summary.md"
    if not p.is_file():
        return None
    return p.read_text(encoding="utf-8")


def validate_image_path(path: Path | str | None) -> tuple[bool, str]:
    """Validate that an image file exists and is readable via Pillow."""
    if path is None:
        return False, "No image path provided."
    p = Path(path)
    if not p.is_file():
        return False, f"Image file does not exist: {p}"
    if p.suffix.lower() not in SUPPORTED_UPLOAD_EXTENSIONS:
        return False, f"Unsupported image extension '{p.suffix}'. Supported: {sorted(SUPPORTED_UPLOAD_EXTENSIONS)}"
    try:
        with Image.open(p) as img:
            img.verify()
        return True, "ok"
    except Exception as exc:
        return False, f"Unreadable or corrupted image '{p.name}': {exc}"


def load_rgb_image(path: Path | str) -> np.ndarray:
    """Load an image file safely as uint8 RGB array."""
    ok, msg = validate_image_path(path)
    if not ok:
        raise ValueError(msg)
    with Image.open(path) as img:
        return np.array(img.convert("RGB"))


def save_uploaded_image_safely(
    file_bytes: bytes,
    original_filename: str,
    project_root: Path | str | None = None,
) -> tuple[Path, tuple[int, int]]:
    """Validate uploaded bytes and save strictly under outputs/dashboard/uploads/."""
    if not file_bytes:
        raise ValueError("Uploaded file is empty.")

    raw_name = Path(original_filename).name
    ext = Path(raw_name).suffix.lower()
    if ext not in SUPPORTED_UPLOAD_EXTENSIONS:
        raise ValueError(
            f"Unsupported upload format '{ext}'. Allowed: {', '.join(sorted(SUPPORTED_UPLOAD_EXTENSIONS))}"
        )

    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(raw_name).stem).strip("_") or "upload"
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    dirs = get_dashboard_dirs(project_root)
    dirs["uploads"].mkdir(parents=True, exist_ok=True)
    target = dirs["uploads"] / f"{safe_stem}_{ts}{ext}"

    target.write_bytes(file_bytes)
    try:
        with Image.open(target) as img:
            img.load()
            dims = img.size  # (width, height)
    except Exception as exc:
        target.unlink(missing_ok=True)
        raise ValueError(f"Uploaded file is not a valid image: {exc}") from exc

    return target, dims


def load_inspection_catalog(
    project_root: Path | str | None = None,
    dataset: DatasetSummary | None = None,
) -> list[InspectionEntry]:
    """Load both pre-computed pipeline outputs and dashboard-run inspection history."""
    dirs = get_dashboard_dirs(project_root)
    entries: list[InspectionEntry] = []

    # Map group/image -> physical image path from dataset if available
    phys_lookup: dict[tuple[str, str], Path] = {}
    if dataset is not None:
        for g in dataset.sample_groups:
            for asset in [g.bg_baseline, *g.bg_test_variants]:
                phys_lookup[(g.group_name, asset.name)] = asset.path

    # 1. Existing pipeline outputs in outputs/reports/evaluation_summary.csv
    eval_csv = dirs["reports"] / "evaluation_summary.csv"
    if eval_csv.is_file():
        df = pd.read_csv(eval_csv)
        for _, row in df.iterrows():
            group = str(row["group_name"])
            img_name = str(row["image_name"])
            stem = Path(img_name).stem
            counts = {
                s.value: int(row.get(s.value, 0))
                for s in PresenceStatus
            }
            entries.append(
                InspectionEntry(
                    entry_id=f"pipeline::{group}::{img_name}",
                    source="pipeline",
                    group_name=group,
                    image_name=img_name,
                    evaluation_category=str(row.get("evaluation_category", "")),
                    global_alignment_method=str(row.get("global_alignment_method", "unknown")),
                    edge_match_5px_after=float(row.get("edge_match_5px_after", 0.0)),
                    chamfer_dist_after_px=float(row.get("chamfer_dist_after_px", 0.0)),
                    counts=counts,
                    absent_components=str(row.get("absent_components", "None")),
                    uncertain_components=str(row.get("uncertain_components", "None")),
                    report_csv_path=dirs["reports"] / f"{group}_{stem}_report.csv",
                    annotated_image_path=dirs["annotated"] / f"{group}_{stem}_annotated.png",
                    alignment_diagnostic_path=dirs["annotated"] / f"{group}_{stem}_alignment_diagnostic.png",
                    physical_image_path=phys_lookup.get((group, img_name)),
                    timestamp="Baseline Pipeline Output",
                )
            )

    # 2. Dashboard-triggered runs under outputs/dashboard/runs/<run_id>/metadata.json
    if dirs["runs"].is_dir():
        run_dirs = sorted(
            [p for p in dirs["runs"].iterdir() if p.is_dir()],
            key=lambda p: p.name,
            reverse=True,
        )
        for rdir in run_dirs:
            meta_file = rdir / "metadata.json"
            if not meta_file.is_file():
                continue
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
                entries.append(
                    InspectionEntry(
                        entry_id=f"dashboard::{rdir.name}",
                        source="dashboard_run",
                        group_name=str(meta["group_name"]),
                        image_name=str(meta["image_name"]),
                        evaluation_category=str(meta["evaluation_category"]),
                        global_alignment_method=str(meta["global_alignment_method"]),
                        edge_match_5px_after=float(meta["edge_match_5px_after"]),
                        chamfer_dist_after_px=float(meta["chamfer_dist_after_px"]),
                        counts={k: int(v) for k, v in meta["counts"].items()},
                        absent_components=str(meta["absent_components"]),
                        uncertain_components=str(meta["uncertain_components"]),
                        report_csv_path=_resolve_stored_path(dirs["root"], str(meta["report_csv_rel"])),
                        annotated_image_path=_resolve_stored_path(dirs["root"], str(meta["annotated_image_rel"])),
                        alignment_diagnostic_path=_resolve_stored_path(
                            dirs["root"], str(meta["alignment_diagnostic_rel"])
                        ),
                        physical_image_path=(
                            _resolve_stored_path(dirs["root"], str(meta["physical_image_rel"]))
                            if meta.get("physical_image_rel")
                            else phys_lookup.get((str(meta["group_name"]), str(meta["image_name"])))
                        ),
                        timestamp=str(meta.get("timestamp", rdir.name)),
                    )
                )
            except Exception:
                continue

    return entries


def load_component_report_df(csv_path: Path | str) -> pd.DataFrame:
    """Load a component-wise CSV inspection report cleanly."""
    p = Path(csv_path)
    if not p.is_file():
        raise FileNotFoundError(f"Component report CSV not found: {p}")
    df = pd.read_csv(p)
    if "stencil_value" in df.columns:
        df = df.sort_values("stencil_value").reset_index(drop=True)
    return df


def filter_component_records(
    df: pd.DataFrame,
    statuses: list[str] | None = None,
    search_query: str = "",
) -> pd.DataFrame:
    """Filter a component report DataFrame by status list and substring query on ID/name/reason."""
    if df.empty:
        return df.copy()

    filtered = df.copy()
    if statuses:
        filtered = filtered[filtered["status"].isin(statuses)]

    q = search_query.strip().lower()
    if q:
        mask = (
            filtered["stencil_value"].astype(str).str.lower().str.contains(q, regex=False)
            | filtered["component_name"].astype(str).str.lower().str.contains(q, regex=False)
            | filtered["mask_category"].astype(str).str.lower().str.contains(q, regex=False)
            | filtered["reason"].astype(str).str.lower().str.contains(q, regex=False)
        )
        filtered = filtered[mask]

    return filtered.reset_index(drop=True)


def run_single_dashboard_inspection(
    group: SampleGroupData,
    physical_image_path: Path,
    image_display_name: str,
    is_uploaded_image: bool,
    is_digitally_modified_variant: bool = False,
    project_root: Path | str | None = None,
    progress_callback: Callable[[int, str], None] | None = None,
) -> InspectionEntry:
    """Invoke existing M2-M4 pipeline modules on one image and save outputs to outputs/dashboard/runs/."""
    dirs = get_dashboard_dirs(project_root)
    ok, msg = validate_image_path(physical_image_path)
    if not ok:
        raise ValueError(msg)

    run_id = datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
    run_dir = dirs["runs"] / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    def _notify(pct: int, text: str) -> None:
        if progress_callback is not None:
            progress_callback(pct, text)

    _notify(15, "Stage 1/4: Loading physical image & extracting CAD stencil components...")
    with Image.open(physical_image_path) as pil_img:
        bg_rgba = np.array(pil_img.convert("RGBA"))
    extraction: ComponentExtractionResult = extract_components(group)

    _notify(45, "Stage 2/4: Running CAD-to-Real alignment & numerical validation...")
    alignment: AlignmentResult = align_cad_to_physical(
        group_name=group.group_name,
        bg_image_name=image_display_name,
        bg_rgba=bg_rgba,
        fg_rgba=group.fg_cad.array,
        extraction=extraction,
    )

    _notify(75, "Stage 3/4: Evaluating component presence & physical cues...")
    inspection: ImageInspectionResult = inspect_component_presence(
        group_name=group.group_name,
        image_name=image_display_name,
        bg_rgba=bg_rgba,
        extraction=extraction,
        alignment=alignment,
        is_digitally_modified_variant=is_digitally_modified_variant,
        is_genuine_physical_defect_case=group.is_genuine_physical_defect_case and not is_uploaded_image,
    )

    _notify(90, "Stage 4/4: Saving annotated visuals & CSV report under outputs/dashboard/runs/...")
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(image_display_name).stem) or "image"
    ann_path = run_dir / f"{group.group_name}_{stem}_annotated.png"
    diag_path = run_dir / f"{group.group_name}_{stem}_alignment_diagnostic.png"
    csv_path = run_dir / f"{group.group_name}_{stem}_report.csv"

    save_alignment_diagnostic(bg_rgba, group.fg_cad.array, alignment, diag_path)
    save_annotated_inspection_image(bg_rgba, inspection, ann_path)
    df = inspection.to_dataframe()
    df.to_csv(csv_path, index=False)

    counts = inspection.status_counts()
    absent_names = [
        f"[{r.stencil_value}] {r.component_name}"
        for r in inspection.records
        if r.status == PresenceStatus.ABSENT
    ]
    uncertain_names = [
        f"[{r.stencil_value}] {r.component_name}"
        for r in inspection.records
        if r.status == PresenceStatus.UNCERTAIN
    ]

    if is_uploaded_image:
        eval_cat = "User-uploaded image (paired with existing CAD reference)"
    elif group.is_genuine_physical_defect_case:
        eval_cat = "Genuine physical defect"
    elif is_digitally_modified_variant:
        eval_cat = "Digitally modified test variant"
    else:
        eval_cat = "Baseline physical reference"

    rel_phys = _rel_to_root(physical_image_path, dirs["root"])

    meta = {
        "run_id": run_id,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "group_name": group.group_name,
        "image_name": image_display_name,
        "evaluation_category": eval_cat,
        "global_alignment_method": alignment.chosen_method,
        "edge_match_5px_after": round(alignment.metrics_after_global.cad_edge_match_5px, 4),
        "chamfer_dist_after_px": round(alignment.metrics_after_global.chamfer_mean_dist_px, 2),
        "counts": counts,
        "absent_components": "; ".join(absent_names) if absent_names else "None",
        "uncertain_components": "; ".join(uncertain_names) if uncertain_names else "None",
        "report_csv_rel": _rel_to_root(csv_path, dirs["root"]),
        "annotated_image_rel": _rel_to_root(ann_path, dirs["root"]),
        "alignment_diagnostic_rel": _rel_to_root(diag_path, dirs["root"]),
        "physical_image_rel": rel_phys,
        "validation_notes": alignment.validation_notes,
    }
    (run_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    _notify(100, "Inspection complete.")

    return InspectionEntry(
        entry_id=f"dashboard::{run_id}",
        source="dashboard_run",
        group_name=group.group_name,
        image_name=image_display_name,
        evaluation_category=eval_cat,
        global_alignment_method=alignment.chosen_method,
        edge_match_5px_after=float(meta["edge_match_5px_after"]),
        chamfer_dist_after_px=float(meta["chamfer_dist_after_px"]),
        counts=counts,
        absent_components=str(meta["absent_components"]),
        uncertain_components=str(meta["uncertain_components"]),
        report_csv_path=csv_path,
        annotated_image_path=ann_path,
        alignment_diagnostic_path=diag_path,
        physical_image_path=physical_image_path,
        timestamp=str(meta["timestamp"]),
    )


def extract_component_roi_visuals(
    group: SampleGroupData,
    physical_image_path: Path | None,
    stencil_value: int,
    local_dx: float = 0.0,
    local_dy: float = 0.0,
) -> tuple[np.ndarray | None, np.ndarray | None, np.ndarray | None]:
    """Extract CAD crop, CAD mask crop, and physical ROI crop for a selected component."""
    red_mask = group.mask.array[:, :, 0]
    binary = (red_mask == stencil_value).astype(np.uint8)
    if binary.sum() == 0:
        return None, None, None

    nl, labs, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    if nl <= 1:
        return None, None, None

    bid = int(np.argmax(stats[1:, cv2.CC_STAT_AREA])) + 1
    x, y, w, h, _ = [int(v) for v in stats[bid]]
    ih, iw = red_mask.shape
    pad = max(28, int(0.30 * max(w, h)))
    x1, y1 = max(0, x - pad), max(0, y - pad)
    x2, y2 = min(iw, x + w + pad), min(ih, y + h + pad)

    fg_rgb = group.fg_cad.array[:, :, :3]
    cad_crop = fg_rgb[y1:y2, x1:x2].copy()

    mask_crop_bin = (red_mask[y1:y2, x1:x2] == stencil_value)
    mask_vis = cad_crop.copy()
    mask_vis[mask_crop_bin] = (0.45 * mask_vis[mask_crop_bin] + 0.55 * np.array([6, 182, 212])).astype(
        np.uint8
    )
    contours, _ = cv2.findContours(
        mask_crop_bin.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    cv2.drawContours(mask_vis, contours, -1, (34, 211, 238), 2)

    phys_crop: np.ndarray | None = None
    if physical_image_path is not None and physical_image_path.is_file():
        phys_rgb = load_rgb_image(physical_image_path)
        if phys_rgb.shape[:2] != (ih, iw):
            phys_rgb = cv2.resize(phys_rgb, (iw, ih), interpolation=cv2.INTER_LINEAR)
        px1 = max(0, min(iw - 1, int(x1 + local_dx)))
        py1 = max(0, min(ih - 1, int(y1 + local_dy)))
        px2 = max(px1 + 1, min(iw, int(x2 + local_dx)))
        py2 = max(py1 + 1, min(ih, int(y2 + local_dy)))
        phys_crop = phys_rgb[py1:py2, px1:px2].copy()
        if phys_crop.shape[:2] == mask_crop_bin.shape:
            cv2.drawContours(phys_crop, contours, -1, (56, 189, 248), 2)

    return cad_crop, mask_vis, phys_crop


def generate_pdf_report(
    entry: InspectionEntry,
    report_df: pd.DataFrame,
    output_pdf_path: Path,
) -> Path:
    """Generate a multi-page engineering inspection PDF from real report data and visuals."""
    if report_df.empty:
        raise ValueError("Cannot generate PDF report from an empty DataFrame.")

    output_pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(output_pdf_path) as pdf:
        # Page 1: Summary + Annotated Image
        fig = plt.figure(figsize=(11, 8.5), dpi=150)
        fig.patch.set_facecolor("#FFFFFF")
        ax_txt = fig.add_axes([0.05, 0.72, 0.90, 0.23])
        ax_txt.axis("off")
        summary_lines = [
            f"CADVISION AI — Inspection Report: {entry.group_name} / {entry.image_name}",
            f"Category: {entry.evaluation_category}   |   Alignment: {entry.global_alignment_method} "
            f"(edge_5px={entry.edge_match_5px_after:.4f}, chamfer={entry.chamfer_dist_after_px:.2f}px)",
            f"Counts -> PRESENT: {entry.counts.get('PRESENT', 0)} | ABSENT: {entry.counts.get('ABSENT', 0)} | "
            f"UNCERTAIN: {entry.counts.get('UNCERTAIN', 0)} | UNOBSERVABLE: {entry.counts.get('UNOBSERVABLE', 0)} | "
            f"NOT_IN_MASK: {entry.counts.get('NOT_IN_MASK', 0)}",
            f"Absent Components: {entry.absent_components}",
            f"Uncertain Components: {entry.uncertain_components}",
            "Note: Dataset contains N=2 physical assembly groups; findings reflect these samples only.",
        ]
        ax_txt.text(0.0, 0.95, "\n".join(summary_lines), va="top", fontsize=9.5, family="monospace")

        ax_img = fig.add_axes([0.05, 0.05, 0.90, 0.64])
        ax_img.axis("off")
        if entry.annotated_image_path.is_file():
            ax_img.imshow(load_rgb_image(entry.annotated_image_path))
            ax_img.set_title("Annotated Physical Inspection Image", fontsize=10)
        else:
            ax_img.text(0.5, 0.5, "Annotated image unavailable", ha="center", va="center")
        pdf.savefig(fig)
        plt.close(fig)

        # Page 2: Inspectable Component Table
        inspectable = report_df[
            report_df["status"].isin(["PRESENT", "ABSENT", "UNCERTAIN"])
        ][
            ["stencil_value", "component_name", "status", "confidence", "roi_intensity_std", "boundary_edge_recall"]
        ].copy()
        if not inspectable.empty:
            fig2, ax2 = plt.subplots(figsize=(11, 8.5), dpi=150)
            ax2.axis("off")
            ax2.set_title("Inspectable Components Breakdown (32 Total Mapped Entries)", fontsize=11, pad=12)
            cell_rows = inspectable.values.tolist()
            col_labels = ["ID", "Component Name", "Status", "Conf", "ROI Std", "Edge Recall"]
            table = ax2.table(
                cellText=cell_rows,
                colLabels=col_labels,
                loc="center",
                cellLoc="left",
            )
            table.auto_set_font_size(False)
            table.set_fontsize(8)
            table.scale(1.0, 1.35)
            pdf.savefig(fig2, bbox_inches="tight")
            plt.close(fig2)

    return output_pdf_path
