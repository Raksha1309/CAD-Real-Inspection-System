import React, { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Info, Play, Upload } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { apiClient } from "../services/api";
import type { DatasetListResponse, JobStatusResponse } from "../types/api";

interface NewInspectionPageProps {
  datasets: DatasetListResponse | null;
  onInspectionCompleted: (inspectionId: string) => Promise<void>;
}

const ALLOWED_EXT = [".png", ".jpg", ".jpeg", ".bmp"];

export const NewInspectionPage: React.FC<NewInspectionPageProps> = ({
  datasets,
  onInspectionCompleted,
}) => {
  const groups = datasets?.groups ?? [];
  const [groupName, setGroupName] = useState<string>(groups[0]?.group_name ?? "");
  const [sourceMode, setSourceMode] = useState<"existing" | "upload">("existing");
  const [existingImage, setExistingImage] = useState<string>("");
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadPreviewUrl, setUploadPreviewUrl] = useState<string | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [job, setJob] = useState<JobStatusResponse | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const selectedGroup = groups.find((g) => g.group_name === groupName) ?? groups[0] ?? null;

  useEffect(() => {
    if (!groupName && groups.length > 0) {
      setGroupName(groups[0].group_name);
    }
  }, [groups, groupName]);

  useEffect(() => {
    if (selectedGroup && selectedGroup.physical_images.length > 0) {
      setExistingImage(selectedGroup.physical_images[0].name);
    }
  }, [selectedGroup]);

  useEffect(() => {
    return () => {
      if (uploadPreviewUrl) URL.revokeObjectURL(uploadPreviewUrl);
    };
  }, [uploadPreviewUrl]);

  useEffect(() => {
    if (!job || (job.status !== "queued" && job.status !== "running")) return;
    const timer = window.setInterval(async () => {
      try {
        const next = await apiClient.getJobStatus(job.job_id);
        setJob(next);
        if (next.status === "completed" && next.inspection_id) {
          window.clearInterval(timer);
          await onInspectionCompleted(next.inspection_id);
        } else if (next.status === "failed") {
          window.clearInterval(timer);
        }
      } catch (err) {
        window.clearInterval(timer);
        setValidationError(err instanceof Error ? err.message : "Failed polling job status.");
      }
    }, 800);
    return () => window.clearInterval(timer);
  }, [job, onInspectionCompleted]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setValidationError(null);
    const f = e.target.files?.[0] ?? null;
    if (!f) {
      setUploadFile(null);
      setUploadPreviewUrl(null);
      return;
    }
    const lower = f.name.toLowerCase();
    if (!ALLOWED_EXT.some((ext) => lower.endsWith(ext))) {
      setValidationError(`Unsupported format '${f.name}'. Allowed: ${ALLOWED_EXT.join(", ")}`);
      setUploadFile(null);
      return;
    }
    setUploadFile(f);
    setUploadPreviewUrl(URL.createObjectURL(f));
  };

  const handleStart = async () => {
    if (!selectedGroup) {
      setValidationError("No dataset group available.");
      return;
    }
    if (sourceMode === "existing" && !existingImage) {
      setValidationError("Select an existing physical image.");
      return;
    }
    if (sourceMode === "upload" && !uploadFile) {
      setValidationError("Select a valid image file to upload.");
      return;
    }

    setValidationError(null);
    setSubmitting(true);
    try {
      const started = await apiClient.startInspection({
        groupName: selectedGroup.group_name,
        existingImageName: sourceMode === "existing" ? existingImage : undefined,
        file: sourceMode === "upload" ? uploadFile : null,
      });
      setJob(started);
    } catch (err) {
      setValidationError(err instanceof Error ? err.message : "Failed to start inspection.");
    } finally {
      setSubmitting(false);
    }
  };

  const canStart =
    Boolean(selectedGroup) &&
    !submitting &&
    job?.status !== "queued" &&
    job?.status !== "running" &&
    (sourceMode === "existing" ? Boolean(existingImage) : Boolean(uploadFile));

  return (
    <div>
      <div className="banner banner-info">
        <Info size={18} style={{ flexShrink: 0, marginTop: "2px", color: "var(--accent-primary)" }} />
        <div>
          <strong>CAD Reference & Viewpoint Requirement:</strong> The existing OpenCV alignment pipeline
          requires a matching pre-rendered CAD view (<span className="mono">FG_00.png</span>), Red-channel
          stencil mask (<span className="mono">Mask_00_00.bmp</span>), and JSON component map (
          <span className="mono">0000.json</span>). Arbitrary photos from unrelated viewpoints cannot be
          geometrically calibrated in 6-DoF and will route ambiguous regions conservatively to{" "}
          <strong>UNCERTAIN</strong>. Uploaded files are stored safely under{" "}
          <span className="mono">outputs/dashboard/uploads/</span>.
        </div>
      </div>

      <div className="grid-2">
        <section className="glass-panel">
          <div className="panel-header">
            <h2 className="panel-title">Inspection Configuration</h2>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "0.95rem" }}>
            <div>
              <label
                htmlFor="group-select"
                style={{ display: "block", fontSize: "0.8rem", color: "var(--text-secondary)", marginBottom: "0.35rem" }}
              >
                1. Dataset Assembly Group (CAD Reference & Mask)
              </label>
              <select
                id="group-select"
                className="select"
                style={{ width: "100%" }}
                value={groupName}
                onChange={(e) => {
                  setGroupName(e.target.value);
                  setValidationError(null);
                }}
              >
                {groups.map((g) => (
                  <option key={g.group_name} value={g.group_name}>
                    {g.group_name} ({g.resolution} · {g.mapping_count} components)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <span
                style={{ display: "block", fontSize: "0.8rem", color: "var(--text-secondary)", marginBottom: "0.35rem" }}
              >
                2. Physical Image Source
              </span>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button
                  type="button"
                  className={`btn ${sourceMode === "existing" ? "btn-primary" : ""}`}
                  onClick={() => {
                    setSourceMode("existing");
                    setValidationError(null);
                  }}
                >
                  Existing Dataset Image
                </button>
                <button
                  type="button"
                  className={`btn ${sourceMode === "upload" ? "btn-primary" : ""}`}
                  onClick={() => {
                    setSourceMode("upload");
                    setValidationError(null);
                  }}
                >
                  <Upload size={15} /> Upload Image
                </button>
              </div>
            </div>

            {sourceMode === "existing" && selectedGroup && (
              <div>
                <label
                  htmlFor="existing-image-select"
                  style={{ display: "block", fontSize: "0.8rem", color: "var(--text-secondary)", marginBottom: "0.35rem" }}
                >
                  3. Physical Assembly Image
                </label>
                <select
                  id="existing-image-select"
                  className="select"
                  style={{ width: "100%" }}
                  value={existingImage}
                  onChange={(e) => setExistingImage(e.target.value)}
                >
                  {selectedGroup.physical_images.map((img) => (
                    <option key={img.name} value={img.name}>
                      {img.name} ({img.width}x{img.height}){" "}
                      {img.is_digitally_modified_variant ? "[Digitally Modified]" : "[Baseline]"}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {sourceMode === "upload" && (
              <div>
                <label
                  htmlFor="upload-image-input"
                  style={{ display: "block", fontSize: "0.8rem", color: "var(--text-secondary)", marginBottom: "0.35rem" }}
                >
                  3. Upload Supported Image (.png, .jpg, .jpeg, .bmp)
                </label>
                <input
                  id="upload-image-input"
                  type="file"
                  accept=".png,.jpg,.jpeg,.bmp"
                  onChange={handleFileChange}
                  className="input"
                  style={{ width: "100%" }}
                />
                {uploadPreviewUrl && (
                  <div style={{ marginTop: "0.65rem" }}>
                    <img
                      src={uploadPreviewUrl}
                      alt="Uploaded physical assembly preview"
                      style={{
                        maxHeight: 180,
                        borderRadius: "var(--radius-sm)",
                        border: "1px solid var(--border-glass)",
                      }}
                    />
                  </div>
                )}
              </div>
            )}

            {selectedGroup && (
              <div
                style={{
                  padding: "0.75rem 0.9rem",
                  borderRadius: "var(--radius-sm)",
                  background: "var(--bg-surface)",
                  border: "1px solid var(--border-glass)",
                  fontSize: "0.8rem",
                }}
              >
                <div style={{ fontWeight: 600, marginBottom: "0.25rem" }}>Validated CAD Package</div>
                <div className="mono" style={{ color: "var(--text-secondary)", fontSize: "0.75rem" }}>
                  FG: {selectedGroup.cad_render_name} ({selectedGroup.resolution})
                  <br />
                  Mask: {selectedGroup.mask_name} (Red-channel, {selectedGroup.mapping_count} IDs)
                  <br />
                  JSON Key: {selectedGroup.json_root_key}{" "}
                  {!selectedGroup.json_key_matches_mask ? "(fallback resolved)" : ""}
                </div>
              </div>
            )}

            {validationError && (
              <div className="banner banner-error" role="alert" style={{ marginBottom: 0 }}>
                <AlertCircle size={16} />
                <span>{validationError}</span>
              </div>
            )}

            <button
              type="button"
              className="btn btn-primary"
              onClick={handleStart}
              disabled={!canStart}
            >
              <Play size={15} />
              <span>{submitting ? "Starting..." : "Run Inspection Pipeline"}</span>
            </button>
          </div>
        </section>

        <section className="glass-panel">
          <div className="panel-header">
            <h2 className="panel-title">Execution Progress & Result</h2>
          </div>

          {!job ? (
            <div style={{ color: "var(--text-secondary)", fontSize: "0.86rem" }}>
              Select a CAD group and physical image, then click <strong>Run Inspection Pipeline</strong> to
              execute Milestones 2–4 asynchronously via FastAPI. Progress reflects actual backend stages.
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span className="mono" style={{ fontSize: "0.8rem" }}>
                  Job: {job.job_id} ({job.status.toUpperCase()})
                </span>
                <span className="mono" style={{ fontSize: "0.82rem", color: "var(--accent-primary)" }}>
                  {job.progress_pct}%
                </span>
              </div>

              <div className="progress-track">
                <div className="progress-fill" style={{ width: `${job.progress_pct}%` }} />
              </div>

              <div style={{ fontSize: "0.85rem", color: "var(--text-secondary)" }}>{job.stage_message}</div>

              {job.warning && (
                <div className="banner banner-warn" style={{ marginBottom: 0 }}>
                  {job.warning}
                </div>
              )}

              {job.error && (
                <div className="banner banner-error" style={{ marginBottom: 0 }}>
                  {job.error}
                </div>
              )}

              {job.status === "completed" && job.inspection && (
                <div
                  style={{
                    padding: "0.9rem",
                    borderRadius: "var(--radius-sm)",
                    border: "1px solid var(--status-present-border)",
                    background: "var(--status-present-bg)",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontWeight: 600, marginBottom: "0.5rem" }}>
                    <CheckCircle2 size={17} />
                    <span>
                      Completed: {job.inspection.group_name} / {job.inspection.image_name}
                    </span>
                  </div>
                  <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
                    <StatusBadge status="PRESENT" /> {job.inspection.counts.PRESENT}
                    <StatusBadge status="ABSENT" /> {job.inspection.counts.ABSENT}
                    <StatusBadge status="UNCERTAIN" /> {job.inspection.counts.UNCERTAIN}
                  </div>
                  <div className="mono" style={{ fontSize: "0.76rem", marginTop: "0.45rem", color: "var(--text-secondary)" }}>
                    Alignment: {job.inspection.global_alignment_method} · Edge 5px:{" "}
                    {job.inspection.edge_match_5px_after.toFixed(4)} · Chamfer:{" "}
                    {job.inspection.chamfer_dist_after_px.toFixed(2)} px
                  </div>
                </div>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
