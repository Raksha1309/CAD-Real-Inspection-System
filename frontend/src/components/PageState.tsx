import React from "react";
import { AlertTriangle, Inbox, Loader2 } from "lucide-react";

export const LoadingState: React.FC<{ message?: string; showSkeleton?: boolean }> = ({
  message = "Loading inspection data...",
  showSkeleton = true,
}) => (
  <div role="status" aria-live="polite" style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
    <div className="glass-panel" style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
      <Loader2 size={18} className="spin" style={{ color: "var(--accent-primary)" }} />
      <span style={{ color: "var(--text-secondary)", fontSize: "0.86rem" }}>{message}</span>
    </div>
    {showSkeleton && (
      <>
        <div className="kpi-grid">
          {Array.from({ length: 6 }).map((_, idx) => (
            <div key={idx} className="kpi-card">
              <div className="skeleton" style={{ height: 12, width: "60%" }} />
              <div className="skeleton" style={{ height: 28, width: "42%", margin: "0.55rem 0 0.35rem" }} />
              <div className="skeleton" style={{ height: 11, width: "75%" }} />
            </div>
          ))}
        </div>
        <div className="grid-2">
          <div className="glass-panel">
            <div className="skeleton" style={{ height: 220, width: "100%" }} />
          </div>
          <div className="glass-panel">
            <div className="skeleton" style={{ height: 220, width: "100%" }} />
          </div>
        </div>
      </>
    )}
  </div>
);

export const ErrorState: React.FC<{ message: string; onRetry?: () => void }> = ({
  message,
  onRetry,
}) => (
  <div className="banner banner-error" role="alert">
    <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
    <div style={{ flex: 1 }}>
      <strong>Unable to load data:</strong> {message}
    </div>
    {onRetry && (
      <button type="button" className="btn" onClick={onRetry}>
        Retry
      </button>
    )}
  </div>
);

export const EmptyState: React.FC<{ title: string; detail: string }> = ({ title, detail }) => (
  <div className="glass-panel" style={{ textAlign: "center", padding: "2rem 1.25rem" }}>
    <Inbox size={26} style={{ color: "var(--text-muted)", marginBottom: "0.45rem" }} />
    <div style={{ fontWeight: 600, marginBottom: "0.25rem" }}>{title}</div>
    <div style={{ fontSize: "0.84rem", color: "var(--text-secondary)" }}>{detail}</div>
  </div>
);
