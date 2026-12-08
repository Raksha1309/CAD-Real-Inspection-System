import React from "react";
import {
  AlertTriangle,
  Boxes,
  CheckCircle2,
  EyeOff,
  SquareSlash,
  XCircle,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { KpiCard } from "../components/KpiCard";
import { EmptyState } from "../components/PageState";
import { useTheme } from "../context/ThemeContext";
import type { DatasetListResponse, HealthResponse, InspectionSummary } from "../types/api";

interface OverviewPageProps {
  inspections: InspectionSummary[];
  activeInspection: InspectionSummary | null;
  datasets: DatasetListResponse | null;
  health: HealthResponse | null;
  onSelectInspection: (id: string) => void;
  onNavigateVisual: () => void;
}

const CHART_COLORS = {
  PRESENT: "#22c55e",
  ABSENT: "#ef4444",
  UNCERTAIN: "#f59e0b",
  UNOBSERVABLE: "#64748b",
  NOT_IN_MASK: "#475569",
};

const TOOLTIP_STYLE: React.CSSProperties = {
  backgroundColor: "var(--tooltip-bg)",
  border: "1px solid var(--border-strong)",
  borderRadius: "10px",
  color: "var(--text-primary)",
  fontSize: "0.78rem",
  boxShadow: "var(--shadow-glass)",
};

export const OverviewPage: React.FC<OverviewPageProps> = ({
  inspections,
  activeInspection,
  datasets,
  health,
  onSelectInspection,
  onNavigateVisual,
}) => {
  const { preferences } = useTheme();

  if (!activeInspection) {
    return (
      <EmptyState
        title="No Inspections Available"
        detail="Run the backend pipeline or start a New Inspection to populate overview telemetry."
      />
    );
  }

  const c = activeInspection.counts;
  const donutData = (
    [
      { name: "PRESENT", value: c.PRESENT },
      { name: "ABSENT", value: c.ABSENT },
      { name: "UNCERTAIN", value: c.UNCERTAIN },
      { name: "UNOBSERVABLE", value: c.UNOBSERVABLE },
      { name: "NOT_IN_MASK", value: c.NOT_IN_MASK },
    ] as const
  ).filter((d) => d.value > 0);

  const historyData = inspections.map((ins) => ({
    label: `${ins.group_name} · ${ins.image_name.replace(".png", "")}`,
    PRESENT: ins.counts.PRESENT,
    ABSENT: ins.counts.ABSENT,
    UNCERTAIN: ins.counts.UNCERTAIN,
    UNOBSERVABLE: ins.counts.UNOBSERVABLE,
    NOT_IN_MASK: ins.counts.NOT_IN_MASK,
  }));

  const isOnline = health?.status === "ok";

  return (
    <div>
      <div className="kpi-grid">
        <KpiCard
          label="Total Mapped"
          value={activeInspection.total_mapped}
          subtitle={activeInspection.group_name}
          accent="var(--accent-primary)"
          chipBg="var(--accent-soft)"
          icon={<Boxes size={15} />}
        />
        <KpiCard
          label="Present"
          value={c.PRESENT}
          subtitle="Verified on physical"
          accent="var(--status-present-fg)"
          chipBg="var(--status-present-bg)"
          icon={<CheckCircle2 size={15} />}
        />
        <KpiCard
          label="Absent"
          value={c.ABSENT}
          subtitle="Confirmed missing"
          accent="var(--status-absent-fg)"
          chipBg="var(--status-absent-bg)"
          icon={<XCircle size={15} />}
        />
        <KpiCard
          label="Uncertain"
          value={c.UNCERTAIN}
          subtitle="Operator review"
          accent="var(--status-uncertain-fg)"
          chipBg="var(--status-uncertain-bg)"
          icon={<AlertTriangle size={15} />}
        />
        <KpiCard
          label="Unobservable"
          value={c.UNOBSERVABLE}
          subtitle="Boundary / edge only"
          accent="var(--status-unobs-fg)"
          chipBg="var(--status-unobs-bg)"
          icon={<EyeOff size={15} />}
        />
        <KpiCard
          label="Not In Mask"
          value={c.NOT_IN_MASK}
          subtitle="Zero mask pixels"
          accent="var(--status-notmask-fg)"
          chipBg="var(--status-notmask-bg)"
          icon={<SquareSlash size={15} />}
        />
      </div>

      <div className="grid-2" style={{ marginBottom: "1rem" }}>
        <section className="glass-panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Classification Distribution</h2>
              <div className="panel-subtitle">
                {activeInspection.group_name} / {activeInspection.image_name}
              </div>
            </div>
            <button type="button" className="btn" onClick={onNavigateVisual}>
              Inspect Images
            </button>
          </div>
          <div className="donut-wrap">
            <ResponsiveContainer>
              <PieChart>
                <Pie
                  data={donutData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="45%"
                  innerRadius={64}
                  outerRadius={98}
                  paddingAngle={2.5}
                  cornerRadius={4}
                  stroke="none"
                >
                  {donutData.map((entry) => (
                    <Cell
                      key={entry.name}
                      fill={CHART_COLORS[entry.name as keyof typeof CHART_COLORS]}
                    />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={TOOLTIP_STYLE}
                  itemStyle={{ color: "var(--text-primary)" }}
                  formatter={(value: number, name: string) => [
                    `${value} (${((value / Math.max(1, activeInspection.total_mapped)) * 100).toFixed(1)}%)`,
                    name,
                  ]}
                />
                <Legend
                  verticalAlign="bottom"
                  iconType="circle"
                  iconSize={8}
                  wrapperStyle={{ fontSize: "0.74rem", paddingTop: "0.35rem" }}
                />
              </PieChart>
            </ResponsiveContainer>
            <div className="donut-center">
              <div className="donut-center-value">{activeInspection.total_mapped}</div>
              <div className="donut-center-label">Mapped</div>
            </div>
          </div>
        </section>

        <section className="glass-panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Inspection History Comparison</h2>
              <div className="panel-subtitle">Mapped components across available records</div>
            </div>
            <span className="mono" style={{ fontSize: "0.74rem", color: "var(--text-muted)" }}>
              {inspections.length} records
            </span>
          </div>
          <div style={{ width: "100%", height: 285 }}>
            <ResponsiveContainer>
              <BarChart
                data={historyData}
                layout="vertical"
                margin={{ top: 4, left: 6, right: 16, bottom: 4 }}
                barSize={18}
              >
                <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" horizontal={false} />
                <XAxis
                  type="number"
                  domain={[0, 32]}
                  ticks={[0, 8, 16, 24, 32]}
                  tick={{ fill: "var(--chart-text)", fontSize: 11 }}
                  axisLine={{ stroke: "var(--chart-grid)" }}
                  tickLine={false}
                />
                <YAxis
                  type="category"
                  dataKey="label"
                  width={185}
                  tick={{ fill: "var(--chart-text)", fontSize: 11 }}
                  axisLine={{ stroke: "var(--chart-grid)" }}
                  tickLine={false}
                />
                <Tooltip
                  contentStyle={TOOLTIP_STYLE}
                  cursor={{ fill: "var(--accent-soft)" }}
                />
                <Legend
                  verticalAlign="bottom"
                  iconType="circle"
                  iconSize={8}
                  wrapperStyle={{ fontSize: "0.74rem", paddingTop: "0.35rem" }}
                />
                <Bar dataKey="PRESENT" stackId="a" fill={CHART_COLORS.PRESENT} />
                <Bar dataKey="ABSENT" stackId="a" fill={CHART_COLORS.ABSENT} />
                <Bar dataKey="UNCERTAIN" stackId="a" fill={CHART_COLORS.UNCERTAIN} />
                <Bar dataKey="UNOBSERVABLE" stackId="a" fill={CHART_COLORS.UNOBSERVABLE} />
                <Bar
                  dataKey="NOT_IN_MASK"
                  stackId="a"
                  fill={CHART_COLORS.NOT_IN_MASK}
                  radius={[0, 4, 4, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      <div className="grid-sidebar-split">
        <section className="glass-panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Recent Inspection Results</h2>
              <div className="panel-subtitle">Click any row to switch active telemetry</div>
            </div>
          </div>
          <div className="table-wrap">
            <table className={`data-table ${preferences.compactTables ? "compact" : ""}`}>
              <thead>
                <tr>
                  <th>Group / Image</th>
                  <th>Category</th>
                  <th>Alignment</th>
                  <th style={{ textAlign: "center" }}>Present</th>
                  <th style={{ textAlign: "center" }}>Absent</th>
                  <th style={{ textAlign: "center" }}>Uncertain</th>
                </tr>
              </thead>
              <tbody>
                {inspections.map((ins) => (
                  <tr
                    key={ins.inspection_id}
                    className={
                      ins.inspection_id === activeInspection.inspection_id ? "selected-row" : ""
                    }
                    onClick={() => onSelectInspection(ins.inspection_id)}
                    style={{ cursor: "pointer" }}
                  >
                    <td>
                      <div style={{ fontWeight: 600 }}>{ins.group_name}</div>
                      <div className="mono" style={{ fontSize: "0.73rem", color: "var(--text-muted)" }}>
                        {ins.image_name}
                      </div>
                    </td>
                    <td style={{ color: "var(--text-secondary)" }}>{ins.evaluation_category}</td>
                    <td className="mono" style={{ fontSize: "0.78rem" }}>{ins.global_alignment_method}</td>
                    <td style={{ textAlign: "center" }}>
                      <span className="count-chip status-PRESENT">{ins.counts.PRESENT}</span>
                    </td>
                    <td style={{ textAlign: "center" }}>
                      <span className="count-chip status-ABSENT">{ins.counts.ABSENT}</span>
                    </td>
                    <td style={{ textAlign: "center" }}>
                      <span className="count-chip status-UNCERTAIN">{ins.counts.UNCERTAIN}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="glass-panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Dataset Groups & System Status</h2>
              <div className="panel-subtitle">Verified CAD-Real sample assemblies</div>
            </div>
            <span className={`status-pill ${isOnline ? "status-PRESENT" : "status-ABSENT"}`}>
              <span className={`status-dot ${isOnline ? "online" : "offline"}`} />
              {isOnline ? "ONLINE" : "DEGRADED"}
            </span>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
            {datasets?.groups.map((g) => (
              <div key={g.group_name} className="dataset-card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
                  <strong style={{ color: "var(--accent-primary)", fontSize: "0.92rem" }}>
                    {g.group_name}
                  </strong>
                  <span className="status-pill status-NOT_IN_MASK">{g.resolution}</span>
                </div>
                <div style={{ fontSize: "0.79rem", color: "var(--text-secondary)", marginTop: "0.28rem" }}>
                  {g.is_genuine_physical_defect_case
                    ? "Genuine physical defect assembly (2 missing top bolts)"
                    : "Baseline assembly + 3 digitally edited test variants"}
                </div>
                <div className="dataset-meta-grid">
                  <div className="dataset-meta-item">
                    <span>CAD Render</span>
                    <span className="mono">{g.cad_render_name}</span>
                  </div>
                  <div className="dataset-meta-item">
                    <span>Stencil Mask</span>
                    <span className="mono">{g.mask_name}</span>
                  </div>
                  <div className="dataset-meta-item">
                    <span>Mapped IDs</span>
                    <span className="mono">{g.mapping_count}</span>
                  </div>
                  <div className="dataset-meta-item">
                    <span>Physical Images</span>
                    <span className="mono">{g.physical_images.length}</span>
                  </div>
                </div>
              </div>
            ))}

            {health && (
              <div className="banner banner-warn" style={{ marginBottom: 0 }}>
                <div style={{ fontSize: "0.78rem" }}>{health.limitations_notice}</div>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
};
