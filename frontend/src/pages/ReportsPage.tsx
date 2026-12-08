import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText, Image as ImageIcon } from "lucide-react";
import { MarkdownPreview } from "../components/MarkdownPreview";
import { EmptyState, ErrorState, LoadingState } from "../components/PageState";
import { StatusBadge } from "../components/StatusBadge";
import { apiClient } from "../services/api";
import type { ReportDetailResponse } from "../types/api";

interface ReportsPageProps {
  inspectionId: string | null;
}

export const ReportsPage: React.FC<ReportsPageProps> = ({ inspectionId }) => {
  const [report, setReport] = useState<ReportDetailResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!inspectionId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    apiClient
      .getReportDetail(inspectionId)
      .then((res) => {
        if (!cancelled) setReport(res);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed loading report.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [inspectionId]);

  if (!inspectionId) {
    return (
      <EmptyState
        title="No Inspection Selected"
        detail="Select an inspection record from the top bar to view and export reports."
      />
    );
  }
  if (loading) return <LoadingState message="Loading inspection report..." />;
  if (error) return <ErrorState message={error} />;
  if (!report) return null;

  const { inspection } = report;

  return (
    <div>
      {/* Summary & Export Bar */}
      <section className="glass-panel" style={{ marginBottom: "1rem" }}>
        <div className="panel-header">
          <div>
            <h2 className="panel-title">
              Inspection Report — {inspection.group_name} / {inspection.image_name}
            </h2>
            <div style={{ fontSize: "0.78rem", color: "var(--text-secondary)", marginTop: "0.2rem" }}>
              {inspection.evaluation_category} · Alignment: <span className="mono">{inspection.global_alignment_method}</span>
            </div>
          </div>

          <div style={{ display: "flex", gap: "0.55rem", flexWrap: "wrap" }}>
            <a className="btn" href={report.csv_download_url} download>
              <FileSpreadsheet size={15} /> CSV Report
            </a>
            <a className="btn" href={report.annotated_download_url} download>
              <ImageIcon size={15} /> Annotated PNG
            </a>
            <a className="btn btn-primary" href={report.pdf_download_url} download>
              <Download size={15} /> Export PDF Report
            </a>
          </div>
        </div>

        <div style={{ display: "flex", gap: "0.65rem", flexWrap: "wrap", alignItems: "center" }}>
          <StatusBadge status="PRESENT" /> {inspection.counts.PRESENT}
          <StatusBadge status="ABSENT" /> {inspection.counts.ABSENT}
          <StatusBadge status="UNCERTAIN" /> {inspection.counts.UNCERTAIN}
          <StatusBadge status="UNOBSERVABLE" /> {report.unobservable_count}
          <StatusBadge status="NOT_IN_MASK" /> {report.not_in_mask_count}
        </div>
      </section>

      {/* Distinct Separation: ABSENT vs UNCERTAIN / UNOBSERVABLE */}
      <div className="grid-2" style={{ marginBottom: "1rem" }}>
        <section className="glass-panel">
          <div className="panel-header">
            <h2 className="panel-title">Confirmed Absent Components (Physical / Edited Defect)</h2>
            <StatusBadge status="ABSENT" />
          </div>
          {report.absent_items.length === 0 ? (
            <div style={{ color: "var(--status-present-fg)", fontSize: "0.86rem" }}>
              No confirmed ABSENT components in this inspection.
            </div>
          ) : (
            <div className="table-wrap">
              <table className="data-table compact">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Component</th>
                    <th>Conf</th>
                    <th>Hole Score</th>
                    <th>Explanation</th>
                  </tr>
                </thead>
                <tbody>
                  {report.absent_items.map((item) => (
                    <tr key={item.stencil_value}>
                      <td className="mono">#{item.stencil_value}</td>
                      <td style={{ fontWeight: 600 }}>{item.component_name}</td>
                      <td className="mono">{item.confidence.toFixed(2)}</td>
                      <td className="mono">{item.empty_hole_score.toFixed(2)}</td>
                      <td style={{ fontSize: "0.78rem" }}>{item.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="glass-panel">
          <div className="panel-header">
            <h2 className="panel-title">Uncertain & Unobservable Components (Distinct from Absent)</h2>
            <StatusBadge status="UNCERTAIN" />
          </div>
          <div style={{ fontSize: "0.8rem", color: "var(--text-secondary)", marginBottom: "0.6rem" }}>
            Unobservable edge artifacts: <strong>{report.unobservable_count}</strong> · Zero-pixel mask entries:{" "}
            <strong>{report.not_in_mask_count}</strong> (never reported as ABSENT).
          </div>
          {report.uncertain_items.length === 0 ? (
            <div style={{ color: "var(--text-secondary)", fontSize: "0.86rem" }}>
              No UNCERTAIN inspectable components flagged.
            </div>
          ) : (
            <div className="table-wrap">
              <table className="data-table compact">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Component</th>
                    <th>Conf</th>
                    <th>Edge Recall</th>
                    <th>Explanation</th>
                  </tr>
                </thead>
                <tbody>
                  {report.uncertain_items.map((item) => (
                    <tr key={item.stencil_value}>
                      <td className="mono">#{item.stencil_value}</td>
                      <td style={{ fontWeight: 600 }}>{item.component_name}</td>
                      <td className="mono">{item.confidence.toFixed(2)}</td>
                      <td className="mono">{item.boundary_edge_recall.toFixed(2)}</td>
                      <td style={{ fontSize: "0.78rem" }}>{item.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      {/* Markdown Evaluation Report */}
      <section className="glass-panel">
        <div className="panel-header">
          <h2 className="panel-title" style={{ display: "flex", alignItems: "center", gap: "0.45rem" }}>
            <FileText size={16} /> Pipeline Evaluation Report (`evaluation_summary.md`)
          </h2>
        </div>
        {report.evaluation_markdown ? (
          <MarkdownPreview markdown={report.evaluation_markdown} />
        ) : (
          <EmptyState title="Markdown Report Not Found" detail="Run `python -m src.pipeline` to generate evaluation_summary.md." />
        )}
      </section>
    </div>
  );
};
