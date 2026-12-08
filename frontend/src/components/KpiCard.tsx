import React from "react";
import { motion, type MotionStyle } from "framer-motion";

interface KpiCardProps {
  label: string;
  value: string | number;
  subtitle?: string;
  accent?: string;
  chipBg?: string;
  icon?: React.ReactNode;
}

export const KpiCard: React.FC<KpiCardProps> = ({
  label,
  value,
  subtitle,
  accent,
  chipBg,
  icon,
}) => {
  const cardStyle = {
    "--kpi-accent": accent ?? "var(--accent-primary)",
    "--kpi-chip-bg": chipBg ?? "var(--accent-soft)",
  } as MotionStyle;

  return (
    <motion.div
      className="kpi-card"
      style={cardStyle}
      initial={{ opacity: 0.92, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
    >
      <div className="kpi-top">
        <div className="kpi-label">{label}</div>
        {icon && <div className="kpi-icon-chip">{icon}</div>}
      </div>
      <div className="kpi-value" style={accent ? { color: accent } : undefined}>
        {value}
      </div>
      {subtitle && <div className="kpi-sub">{subtitle}</div>}
    </motion.div>
  );
};
