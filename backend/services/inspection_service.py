"""Service layer bridging FastAPI routes to existing src/ pipeline without duplicating logic."""

from __future__ import annotations

import io
import platform
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import Literal

import cv2
import numpy as np
import pandas as pd
from PIL import Image

from backend.schemas.inspection import (
    ComponentListResponse,
    ComponentRecordSchema,
    DatasetGroupSchema,
    DatasetListResponse,
    HealthResponse,
    InspectionDetailResponse,
    InspectionImageMapSchema,
    InspectionSummarySchema,
    JobStatusResponse,
    PhysicalImageAssetSchema,
    ReportDetailResponse,
    StatusCountsSchema,
)
from src.dashboard.data_service import (
    InspectionEntry,
    extract_component_roi_visuals,
    filter_component_records,
    generate_pdf_report,
    get_dashboard_dirs,
    load_component_report_df,
    load_dataset_summary_safe,
    load_inspection_catalog,
    load_markdown_evaluation_report,
    load_rgb_image,
    run_single_dashboard_inspection,
    save_uploaded_image_safely,
)
from src.dashboard.visualization import build_cad_real_overlay
from src.data.loader import DatasetSummary, SampleGroupData

LIMITATIONS_NOTICE = (
    "Dataset contains only two physical assembly groups (Main_sample and TestCase2). "
    "Main_sample/BG_00_TestImage*.png are digitally edited variants, not independent physical captures. "
    "Current sample size is insufficient to claim industrial-level accuracy."
)


def to_api_id(entry_id: str) -> str:
    """Convert internal InspectionEntry ID to URL-safe API inspection_id."""
    return entry_id.replace("::", "--")


class InspectionBackendService:
    """Thread-safe FastAPI service delegating all CV work to existing src/ modules."""

    def __init__(self, project_root: Path | str | None = None) -> None:
        self.project_root = Path(project_root) if project_root is not None else Path(".")
        self._dataset_lock = threading.Lock()
        self._dataset_cache: DatasetSummary | None = None
        self._dataset_error: str | None = None
        self._jobs_lock = threading.Lock()
        self._jobs: dict[str, JobStatusResponse] = {}
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cadvision-job")

    def get_dataset(self, force_reload: bool = False) -> tuple[DatasetSummary | None, str | None]:
        """Load dataset once via existing Milestone 1 loader and cache in memory."""
        with self._dataset_lock:
            if self._dataset_cache is None or force_reload:
                ds, err = load_dataset_summary_safe(project_root=self.project_root)
                self._dataset_cache = ds
                self._dataset_error = err
            return self._dataset_cache, self._dataset_error

    def get_health(self) -> HealthResponse:
        ds, _ = self.get_dataset()
        entries = load_inspection_catalog(project_root=self.project_root, dataset=ds)
        return HealthResponse(
            status="ok" if ds is not None else "degraded",
            python_version=platform.python_version(),
            opencv_version=cv2.__version__,
            dataset_available=ds is not None,
            dataset_root=str(ds.dataset_root) if ds is not None else None,
            resolution_source=ds.resolution_source if ds is not None else None,
            sample_group_count=len(ds.sample_groups) if ds is not None else 0,
            inspection_count=len(entries),
            limitations_notice=LIMITATIONS_NOTICE,
        )

    def list_datasets(self) -> DatasetListResponse:
        ds, err = self.get_dataset()
        if ds is None:
            raise FileNotFoundError(err or "Dataset could not be loaded.")
        groups: list[DatasetGroupSchema] = []
        for g in ds.sample_groups:
            assets = [g.bg_baseline, *g.bg_test_variants]
            groups.append(
                DatasetGroupSchema(
                    group_name=g.group_name,
                    is_genuine_physical_defect_case=g.is_genuine_physical_defect_case,
                    resolution=f"{g.bg_baseline.width}x{g.bg_baseline.height}",
                    width=g.bg_baseline.width,
                    height=g.bg_baseline.height,
                    cad_render_name=g.fg_cad.name,
                    mask_name=g.mask.name,
                    json_root_key=g.validation.json_root_key,
                    json_key_matches_mask=g.validation.json_key_matches_mask_filename,
                    mapping_count=len(g.mappings),
                    zero_pixel_mapped_count=len(g.validation.zero_pixel_mapped_stencils),
                    physical_images=[
                        PhysicalImageAssetSchema(
                            name=a.name,
                            role=a.role,
                            width=a.width,
                            height=a.height,
                            channels=a.channels,
                            file_size_bytes=a.file_size_bytes,
                            is_digitally_modified_variant=a.is_digitally_modified_variant,
                        )
                        for a in assets
                    ],
                )
            )
        return DatasetListResponse(
            dataset_root=str(ds.dataset_root),
            resolution_source=ds.resolution_source,
            groups=groups,
        )

    def _entry_to_summary(self, e: InspectionEntry) -> InspectionSummarySchema:
        counts = StatusCountsSchema(
            PRESENT=e.counts.get("PRESENT", 0),
            ABSENT=e.counts.get("ABSENT", 0),
            UNCERTAIN=e.counts.get("UNCERTAIN", 0),
            UNOBSERVABLE=e.counts.get("UNOBSERVABLE", 0),
            NOT_IN_MASK=e.counts.get("NOT_IN_MASK", 0),
        )
        return InspectionSummarySchema(
            inspection_id=to_api_id(e.entry_id),
            source=e.source,  # type: ignore[arg-type]
            group_name=e.group_name,
            image_name=e.image_name,
            evaluation_category=e.evaluation_category,
            global_alignment_method=e.global_alignment_method,
            edge_match_5px_after=e.edge_match_5px_after,
            chamfer_dist_after_px=e.chamfer_dist_after_px,
            counts=counts,
            total_mapped=sum(e.counts.values()),
            absent_components=e.absent_components,
            uncertain_components=e.uncertain_components,
            timestamp=e.timestamp,
        )

    def list_inspections(self) -> list[InspectionSummarySchema]:
        ds, _ = self.get_dataset()
        entries = load_inspection_catalog(project_root=self.project_root, dataset=ds)
        return [self._entry_to_summary(e) for e in entries]

    def _find_entry(self, inspection_id: str) -> InspectionEntry:
        ds, _ = self.get_dataset()
        entries = load_inspection_catalog(project_root=self.project_root, dataset=ds)
        for e in entries:
            if to_api_id(e.entry_id) == inspection_id or e.entry_id == inspection_id:
                return e
        raise KeyError(f"Inspection '{inspection_id}' not found.")

    def _find_group(self, group_name: str) -> SampleGroupData:
        ds, err = self.get_dataset()
        if ds is None:
            raise FileNotFoundError(err or "Dataset unavailable.")
        for g in ds.sample_groups:
            if g.group_name == group_name:
                return g
        raise KeyError(f"Dataset group '{group_name}' not found.")

    def get_image_map(self, inspection_id: str) -> InspectionImageMapSchema:
        entry = self._find_entry(inspection_id)
        api_id = to_api_id(entry.entry_id)
        dirs = get_dashboard_dirs(self.project_root)
        orig_mask = dirs["annotated"] / f"{entry.group_name}_original_mask.png"

        return InspectionImageMapSchema(
            inspection_id=api_id,
            physical_url=(
                f"/api/inspections/{api_id}/images/physical"
                if entry.physical_image_path and entry.physical_image_path.is_file()
                else None
            ),
            cad_reference_url=f"/api/inspections/{api_id}/images/cad_reference",
            original_mask_url=(
                f"/api/inspections/{api_id}/images/original_mask" if orig_mask.is_file() else None
            ),
            aligned_overlay_url=(
                f"/api/inspections/{api_id}/images/aligned_overlay"
                if entry.physical_image_path and entry.physical_image_path.is_file()
                else None
            ),
            annotated_url=(
                f"/api/inspections/{api_id}/images/annotated"
                if entry.annotated_image_path.is_file()
                else None
            ),
            alignment_diagnostic_url=(
                f"/api/inspections/{api_id}/images/alignment_diagnostic"
                if entry.alignment_diagnostic_path.is_file()
                else None
            ),
        )

    def get_inspection_detail(self, inspection_id: str) -> InspectionDetailResponse:
        entry = self._find_entry(inspection_id)
        return InspectionDetailResponse(
            inspection=self._entry_to_summary(entry),
            images=self.get_image_map(inspection_id),
            limitations_notice=LIMITATIONS_NOTICE,
        )

    def _row_to_schema(self, row: pd.Series, api_id: str) -> ComponentRecordSchema:
        sv = int(row["stencil_value"])
        roi_ok = str(row["status"]) not in {"NOT_IN_MASK"} and int(row["pixel_area"]) > 0
        return ComponentRecordSchema(
            group_name=str(row["group_name"]),
            image_name=str(row["image_name"]),
            stencil_value=sv,
            component_name=str(row["component_name"]),
            mask_category=str(row["mask_category"]),
            status=str(row["status"]),  # type: ignore[arg-type]
            confidence=float(row["confidence"]),
            pixel_area=int(row["pixel_area"]),
            interior_pixels_3x3=int(row["interior_pixels_3x3"]),
            local_dx=float(row["local_dx"]),
            local_dy=float(row["local_dy"]),
            local_align_accepted=bool(row["local_align_accepted"]),
            roi_intensity_std=float(row["roi_intensity_std"]),
            core_intensity_std=float(row["core_intensity_std"]),
            roi_edge_density=float(row["roi_edge_density"]),
            core_edge_density=float(row["core_edge_density"]),
            boundary_edge_recall=float(row["boundary_edge_recall"]),
            lab_delta_vs_ring=float(row["lab_delta_vs_ring"]),
            empty_hole_score=float(row["empty_hole_score"]),
            reason=str(row["reason"]),
            roi_available=roi_ok,
            cad_roi_url=f"/api/inspections/{api_id}/components/{sv}/roi/cad" if roi_ok else None,
            mask_roi_url=f"/api/inspections/{api_id}/components/{sv}/roi/mask" if roi_ok else None,
            physical_roi_url=f"/api/inspections/{api_id}/components/{sv}/roi/physical" if roi_ok else None,
        )

    def get_components(
        self,
        inspection_id: str,
        statuses: list[str] | None = None,
        search: str = "",
        sort_by: str = "stencil_value",
        sort_dir: Literal["asc", "desc"] = "asc",
        page: int = 1,
        page_size: int = 50,
    ) -> ComponentListResponse:
        entry = self._find_entry(inspection_id)
        api_id = to_api_id(entry.entry_id)
        df = load_component_report_df(entry.report_csv_path)
        filtered = filter_component_records(df, statuses=statuses, search_query=search)

        allowed_sort = {
            "stencil_value",
            "component_name",
            "status",
            "confidence",
            "pixel_area",
            "roi_intensity_std",
            "boundary_edge_recall",
            "empty_hole_score",
        }
        if sort_by in allowed_sort and not filtered.empty:
            filtered = filtered.sort_values(
                by=sort_by, ascending=(sort_dir == "asc"), kind="mergesort"
            ).reset_index(drop=True)

        total_filtered = len(filtered)
        start = max(0, (page - 1) * page_size)
        end = start + page_size
        page_df = filtered.iloc[start:end]

        items = [self._row_to_schema(row, api_id) for _, row in page_df.iterrows()]
        return ComponentListResponse(
            inspection_id=api_id,
            total_components=len(df),
            filtered_count=total_filtered,
            page=page,
            page_size=page_size,
            items=items,
        )

    def render_image_bytes(
        self,
        inspection_id: str,
        kind: Literal[
            "physical",
            "cad_reference",
            "original_mask",
            "aligned_overlay",
            "annotated",
            "alignment_diagnostic",
        ],
        opacity: float = 0.38,
        show_edges: bool = True,
    ) -> tuple[bytes, str]:
        """Return PNG bytes and suggested filename for the requested inspection image layer."""
        entry = self._find_entry(inspection_id)
        dirs = get_dashboard_dirs(self.project_root)

        if kind == "annotated":
            if not entry.annotated_image_path.is_file():
                raise FileNotFoundError("Annotated image not found.")
            return entry.annotated_image_path.read_bytes(), entry.annotated_image_path.name

        if kind == "alignment_diagnostic":
            if not entry.alignment_diagnostic_path.is_file():
                raise FileNotFoundError("Alignment diagnostic image not found.")
            return entry.alignment_diagnostic_path.read_bytes(), entry.alignment_diagnostic_path.name

        if kind == "original_mask":
            p = dirs["annotated"] / f"{entry.group_name}_original_mask.png"
            if not p.is_file():
                raise FileNotFoundError("Original mask visualization not found.")
            return p.read_bytes(), p.name

        if kind == "physical":
            if entry.physical_image_path is None or not entry.physical_image_path.is_file():
                raise FileNotFoundError("Physical source image not found.")
            return entry.physical_image_path.read_bytes(), entry.physical_image_path.name

        group = self._find_group(entry.group_name)
        if kind == "cad_reference":
            buf = io.BytesIO()
            Image.fromarray(group.fg_cad.array[:, :, :3]).save(buf, format="PNG")
            return buf.getvalue(), f"{group.group_name}_{group.fg_cad.name}"

        if kind == "aligned_overlay":
            if entry.physical_image_path is None or not entry.physical_image_path.is_file():
                raise FileNotFoundError("Physical image required for overlay is unavailable.")
            phys_rgb = load_rgb_image(entry.physical_image_path)
            overlay = build_cad_real_overlay(
                phys_rgb,
                group.fg_cad.array[:, :, :3],
                alpha_cad=max(0.0, min(1.0, opacity)),
                show_cad_edges=show_edges,
            )
            buf = io.BytesIO()
            Image.fromarray(overlay).save(buf, format="PNG")
            return buf.getvalue(), f"{entry.group_name}_{Path(entry.image_name).stem}_overlay.png"

        raise ValueError(f"Unsupported image kind: {kind}")

    def render_component_roi_bytes(
        self,
        inspection_id: str,
        stencil_value: int,
        kind: Literal["cad", "mask", "physical"],
    ) -> bytes:
        entry = self._find_entry(inspection_id)
        group = self._find_group(entry.group_name)
        df = load_component_report_df(entry.report_csv_path)
        match = df[df["stencil_value"] == stencil_value]
        if match.empty:
            raise KeyError(f"StencilValue {stencil_value} not found in report.")
        row = match.iloc[0]

        cad_crop, mask_crop, phys_crop = extract_component_roi_visuals(
            group=group,
            physical_image_path=entry.physical_image_path,
            stencil_value=stencil_value,
            local_dx=float(row["local_dx"]),
            local_dy=float(row["local_dy"]),
        )
        mapping = {"cad": cad_crop, "mask": mask_crop, "physical": phys_crop}
        arr = mapping.get(kind)
        if arr is None:
            raise FileNotFoundError(f"ROI image '{kind}' is unavailable for StencilValue {stencil_value}.")
        buf = io.BytesIO()
        Image.fromarray(arr).save(buf, format="PNG")
        return buf.getvalue()

    def get_report_detail(self, inspection_id: str) -> ReportDetailResponse:
        entry = self._find_entry(inspection_id)
        api_id = to_api_id(entry.entry_id)
        df = load_component_report_df(entry.report_csv_path)
        absent_rows = df[df["status"] == "ABSENT"]
        uncertain_rows = df[df["status"] == "UNCERTAIN"]
        md_text = load_markdown_evaluation_report(self.project_root)

        return ReportDetailResponse(
            inspection=self._entry_to_summary(entry),
            absent_items=[self._row_to_schema(r, api_id) for _, r in absent_rows.iterrows()],
            uncertain_items=[self._row_to_schema(r, api_id) for _, r in uncertain_rows.iterrows()],
            unobservable_count=int((df["status"] == "UNOBSERVABLE").sum()),
            not_in_mask_count=int((df["status"] == "NOT_IN_MASK").sum()),
            evaluation_markdown=md_text,
            csv_download_url=f"/api/reports/{api_id}/csv",
            pdf_download_url=f"/api/reports/{api_id}/pdf",
            annotated_download_url=f"/api/inspections/{api_id}/images/annotated?download=1",
        )

    def get_report_csv_path(self, inspection_id: str) -> Path:
        entry = self._find_entry(inspection_id)
        if not entry.report_csv_path.is_file():
            raise FileNotFoundError("Report CSV not found.")
        return entry.report_csv_path

    def generate_report_pdf_path(self, inspection_id: str) -> Path:
        entry = self._find_entry(inspection_id)
        df = load_component_report_df(entry.report_csv_path)
        dirs = get_dashboard_dirs(self.project_root)
        stem = Path(entry.image_name).stem
        out_pdf = dirs["dashboard"] / "reports" / f"{entry.group_name}_{stem}_{to_api_id(entry.entry_id)}.pdf"
        return generate_pdf_report(entry, df, out_pdf)

    def start_inspection_job(
        self,
        group_name: str,
        existing_image_name: str | None = None,
        upload_bytes: bytes | None = None,
        upload_filename: str | None = None,
        async_mode: bool = True,
    ) -> JobStatusResponse:
        """Validate inputs, save any upload safely under outputs/dashboard/uploads/, and run M2-M4."""
        group = self._find_group(group_name)
        warning_msg: str | None = None
        is_uploaded = False
        is_modified = False

        if upload_bytes is not None and upload_filename:
            phys_path, dims = save_uploaded_image_safely(
                upload_bytes, upload_filename, project_root=self.project_root
            )
            display_name = Path(upload_filename).name
            is_uploaded = True
            cad_ar = group.fg_cad.width / group.fg_cad.height
            up_ar = dims[0] / max(1, dims[1])
            if abs(cad_ar - up_ar) > 0.15:
                warning_msg = (
                    f"Aspect ratio mismatch: uploaded {dims[0]}x{dims[1]} vs CAD {group.fg_cad.width}x{group.fg_cad.height}. "
                    "Ambiguous regions will route conservatively to UNCERTAIN."
                )
        elif existing_image_name:
            assets = {a.name: a for a in [group.bg_baseline, *group.bg_test_variants]}
            if existing_image_name not in assets:
                raise KeyError(
                    f"Image '{existing_image_name}' not found in group '{group_name}'. "
                    f"Available: {sorted(assets.keys())}"
                )
            chosen = assets[existing_image_name]
            phys_path = chosen.path
            display_name = chosen.name
            is_modified = chosen.is_digitally_modified_variant
        else:
            raise ValueError("Provide either 'existing_image_name' or a supported image file upload.")

        job_id = uuid.uuid4().hex[:12]
        initial = JobStatusResponse(
            job_id=job_id,
            status="queued",
            progress_pct=5,
            stage_message="Inspection job queued...",
            warning=warning_msg,
        )
        with self._jobs_lock:
            self._jobs[job_id] = initial

        def _execute() -> JobStatusResponse:
            def _progress(pct: int, msg: str) -> None:
                with self._jobs_lock:
                    cur = self._jobs[job_id]
                    self._jobs[job_id] = cur.model_copy(
                        update={"status": "running", "progress_pct": pct, "stage_message": msg}
                    )

            try:
                entry = run_single_dashboard_inspection(
                    group=group,
                    physical_image_path=phys_path,
                    image_display_name=display_name,
                    is_uploaded_image=is_uploaded,
                    is_digitally_modified_variant=is_modified,
                    project_root=self.project_root,
                    progress_callback=_progress,
                )
                summary = self._entry_to_summary(entry)
                done = JobStatusResponse(
                    job_id=job_id,
                    status="completed",
                    progress_pct=100,
                    stage_message="Inspection completed.",
                    warning=warning_msg,
                    inspection_id=summary.inspection_id,
                    inspection=summary,
                )
            except Exception as exc:
                done = JobStatusResponse(
                    job_id=job_id,
                    status="failed",
                    progress_pct=100,
                    stage_message="Inspection failed.",
                    warning=warning_msg,
                    error=str(exc),
                )
            with self._jobs_lock:
                self._jobs[job_id] = done
            return done

        if async_mode:
            self._executor.submit(_execute)
            return initial
        return _execute()

    def get_job_status(self, job_id: str) -> JobStatusResponse:
        with self._jobs_lock:
            if job_id not in self._jobs:
                raise KeyError(f"Job '{job_id}' not found.")
            return self._jobs[job_id]


@lru_cache(maxsize=1)
def get_default_service() -> InspectionBackendService:
    """Singleton service instance for FastAPI app."""
    return InspectionBackendService()
