export type PresenceStatus =
  | "PRESENT"
  | "ABSENT"
  | "UNCERTAIN"
  | "UNOBSERVABLE"
  | "NOT_IN_MASK";

export interface HealthResponse {
  status: "ok" | "degraded";
  project_name: string;
  subtitle: string;
  python_version: string;
  opencv_version: string;
  dataset_available: boolean;
  dataset_root: string | null;
  resolution_source: string | null;
  sample_group_count: number;
  inspection_count: number;
  limitations_notice: string;
}

export interface PhysicalImageAsset {
  name: string;
  role: string;
  width: number;
  height: number;
  channels: number;
  file_size_bytes: number;
  is_digitally_modified_variant: boolean;
}

export interface DatasetGroup {
  group_name: string;
  is_genuine_physical_defect_case: boolean;
  resolution: string;
  width: number;
  height: number;
  cad_render_name: string;
  mask_name: string;
  json_root_key: string;
  json_key_matches_mask: boolean;
  mapping_count: number;
  zero_pixel_mapped_count: number;
  physical_images: PhysicalImageAsset[];
}

export interface DatasetListResponse {
  dataset_root: string;
  resolution_source: string;
  groups: DatasetGroup[];
}

export interface StatusCounts {
  PRESENT: number;
  ABSENT: number;
  UNCERTAIN: number;
  UNOBSERVABLE: number;
  NOT_IN_MASK: number;
}

export interface InspectionSummary {
  inspection_id: string;
  source: "pipeline" | "dashboard_run";
  group_name: string;
  image_name: string;
  evaluation_category: string;
  global_alignment_method: string;
  edge_match_5px_after: number;
  chamfer_dist_after_px: number;
  counts: StatusCounts;
  total_mapped: number;
  absent_components: string;
  uncertain_components: string;
  timestamp: string;
}

export interface InspectionImageMap {
  inspection_id: string;
  physical_url: string | null;
  cad_reference_url: string | null;
  original_mask_url: string | null;
  aligned_overlay_url: string | null;
  annotated_url: string | null;
  alignment_diagnostic_url: string | null;
}

export interface InspectionDetailResponse {
  inspection: InspectionSummary;
  images: InspectionImageMap;
  limitations_notice: string;
}

export interface ComponentRecord {
  group_name: string;
  image_name: string;
  stencil_value: number;
  component_name: string;
  mask_category: string;
  status: PresenceStatus;
  confidence: number;
  pixel_area: number;
  interior_pixels_3x3: number;
  local_dx: number;
  local_dy: number;
  local_align_accepted: boolean;
  roi_intensity_std: number;
  core_intensity_std: number;
  roi_edge_density: number;
  core_edge_density: number;
  boundary_edge_recall: number;
  lab_delta_vs_ring: number;
  empty_hole_score: number;
  reason: string;
  roi_available: boolean;
  cad_roi_url: string | null;
  mask_roi_url: string | null;
  physical_roi_url: string | null;
}

export interface ComponentListResponse {
  inspection_id: string;
  total_components: number;
  filtered_count: number;
  page: number;
  page_size: number;
  items: ComponentRecord[];
}

export interface JobStatusResponse {
  job_id: string;
  status: "queued" | "running" | "completed" | "failed";
  progress_pct: number;
  stage_message: string;
  warning: string | null;
  error: string | null;
  inspection_id: string | null;
  inspection: InspectionSummary | null;
}

export interface ReportDetailResponse {
  inspection: InspectionSummary;
  absent_items: ComponentRecord[];
  uncertain_items: ComponentRecord[];
  unobservable_count: number;
  not_in_mask_count: number;
  evaluation_markdown: string | null;
  csv_download_url: string;
  pdf_download_url: string;
  annotated_download_url: string;
}
