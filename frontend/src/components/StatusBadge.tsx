import React from "react";
import type { PresenceStatus } from "../types/api";

export const StatusBadge: React.FC<{ status: PresenceStatus }> = ({ status }) => {
  return <span className={`status-pill status-${status}`}>{status}</span>;
};
