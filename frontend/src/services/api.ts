import type {
  ComponentListResponse,
  DatasetListResponse,
  HealthResponse,
  InspectionDetailResponse,
  InspectionSummary,
  JobStatusResponse,
  PresenceStatus,
  ReportDetailResponse,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(apiUrl(path), init);
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const errBody = await response.json();
      if (typeof errBody?.detail === "string") {
        message = errBody.detail;
      }
    } catch {
      // Keep status message
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export const apiClient = {
  getHealth: () => requestJson<HealthResponse>("/api/health"),

  getDatasets: () => requestJson<DatasetListResponse>("/api/datasets"),

  listInspections: () => requestJson<InspectionSummary[]>("/api/inspections"),

  getInspectionDetail: (inspectionId: string) =>
    requestJson<InspectionDetailResponse>(`/api/inspections/${encodeURIComponent(inspectionId)}`),

  getComponents: (
    inspectionId: string,
    params: {
      statuses?: PresenceStatus[];
      search?: string;
      sortBy?: string;
      sortDir?: "asc" | "desc";
      page?: number;
      pageSize?: number;
    } = {},
  ) => {
    const q = new URLSearchParams();
    if (params.statuses && params.statuses.length > 0) {
      params.statuses.forEach((s) => q.append("status", s));
    }
    if (params.search) q.set("search", params.search);
    if (params.sortBy) q.set("sort_by", params.sortBy);
    if (params.sortDir) q.set("sort_dir", params.sortDir);
    if (params.page) q.set("page", String(params.page));
    if (params.pageSize) q.set("page_size", String(params.pageSize));
    const qs = q.toString();
    return requestJson<ComponentListResponse>(
      `/api/inspections/${encodeURIComponent(inspectionId)}/components${qs ? `?${qs}` : ""}`,
    );
  },

  startInspection: (payload: {
    groupName: string;
    existingImageName?: string;
    file?: File | null;
  }) => {
    const form = new FormData();
    form.append("group_name", payload.groupName);
    form.append("async_mode", "true");
    if (payload.existingImageName) {
      form.append("existing_image_name", payload.existingImageName);
    }
    if (payload.file) {
      form.append("file", payload.file);
    }
    return requestJson<JobStatusResponse>("/api/inspections", {
      method: "POST",
      body: form,
    });
  },

  getJobStatus: (jobId: string) =>
    requestJson<JobStatusResponse>(`/api/jobs/${encodeURIComponent(jobId)}`),

  getReportDetail: (inspectionId: string) =>
    requestJson<ReportDetailResponse>(`/api/reports/${encodeURIComponent(inspectionId)}`),
};
