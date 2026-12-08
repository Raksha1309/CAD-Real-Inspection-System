"""Pydantic request and response schemas aligned with existing pipeline outputs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    project_name: str = "CADVISION AI"
    subtitle: str = "Industrial Component Inspection Platform"
    python_version: str
    opencv_version: str
    dataset_available: bool
    dataset_root: str | None = None
    resolution_source: str | None = None
    sample_group_count: int = 0
    inspection_count: int = 0
    limitations_notice: str


class PhysicalImageAssetSchema(BaseModel):
    name: str
    role: str
    width: int
    height: int
    channels: int
    file_size_bytes: int
    is_digitally_modified_variant: bool


class DatasetGroupSchema(BaseModel):
    group_name: str
    is_genuine_physical_defect_case: bool
    resolution: str
    width: int
    height: int
    cad_render_name: str
    mask_name: str
    json_root_key: str
    json_key_matches_mask: bool
    mapping_count: int
    zero_pixel_mapped_count: int
    physical_images: list[PhysicalImageAssetSchema]


class DatasetListResponse(BaseModel):
    dataset_root: str
    resolution_source: str
    groups: list[DatasetGroupSchema]


class StatusCountsSchema(BaseModel):
    PRESENT: int = 0
    ABSENT: int = 0
    UNCERTAIN: int = 0
    UNOBSERVABLE: int = 0
    NOT_IN_MASK: int = 0


class InspectionSummarySchema(BaseModel):
    inspection_id: str
    source: Literal["pipeline", "dashboard_run"]
    group_name: str
    image_name: str
    evaluation_category: str
    global_alignment_method: str
    edge_match_5px_after: float
    chamfer_dist_after_px: float
    counts: StatusCountsSchema
    total_mapped: int
    absent_components: str
    uncertain_components: str
    timestamp: str


class InspectionImageMapSchema(BaseModel):
    inspection_id: str
    physical_url: str | None = None
    cad_reference_url: str | None = None
    original_mask_url: str | None = None
    aligned_overlay_url: str | None = None
    annotated_url: str | None = None
    alignment_diagnostic_url: str | None = None


class InspectionDetailResponse(BaseModel):
    inspection: InspectionSummarySchema
    images: InspectionImageMapSchema
    limitations_notice: str


class ComponentRecordSchema(BaseModel):
    group_name: str
    image_name: str
    stencil_value: int
    component_name: str
    mask_category: str
    status: Literal["PRESENT", "ABSENT", "UNCERTAIN", "UNOBSERVABLE", "NOT_IN_MASK"]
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
    roi_available: bool = False
    cad_roi_url: str | None = None
    mask_roi_url: str | None = None
    physical_roi_url: str | None = None


class ComponentListResponse(BaseModel):
    inspection_id: str
    total_components: int
    filtered_count: int
    page: int
    page_size: int
    items: list[ComponentRecordSchema]


class JobStatusResponse(BaseModel):
    job_id: str
    status: Literal["queued", "running", "completed", "failed"]
    progress_pct: int = Field(ge=0, le=100)
    stage_message: str
    warning: str | None = None
    error: str | None = None
    inspection_id: str | None = None
    inspection: InspectionSummarySchema | None = None


class ReportDetailResponse(BaseModel):
    inspection: InspectionSummarySchema
    absent_items: list[ComponentRecordSchema]
    uncertain_items: list[ComponentRecordSchema]
    unobservable_count: int
    not_in_mask_count: int
    evaluation_markdown: str | None = None
    csv_download_url: str
    pdf_download_url: str
    annotated_download_url: str
