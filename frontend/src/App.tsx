import React, { useCallback, useEffect, useState } from "react";
import { motion } from "framer-motion";
import { ErrorState, LoadingState } from "./components/PageState";
import { ThemeProvider } from "./context/ThemeContext";
import { AppShell, type PageId } from "./layouts/AppShell";
import { ComponentExplorerPage } from "./pages/ComponentExplorerPage";
import { NewInspectionPage } from "./pages/NewInspectionPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { VisualInspectionPage } from "./pages/VisualInspectionPage";
import { apiClient } from "./services/api";
import type { DatasetListResponse, HealthResponse, InspectionSummary } from "./types/api";

function getInitialPageFromUrl(): PageId {
  try {
    const p = new URLSearchParams(window.location.search).get("page");
    if (
      p === "overview" ||
      p === "new-inspection" ||
      p === "visual-inspection" ||
      p === "component-explorer" ||
      p === "reports" ||
      p === "settings"
    ) {
      return p;
    }
  } catch {
    // Ignore invalid URL
  }
  return "overview";
}

export const CadvisionAppContent: React.FC = () => {
  const [activePage, setActivePage] = useState<PageId>(getInitialPageFromUrl);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [datasets, setDatasets] = useState<DatasetListResponse | null>(null);
  const [inspections, setInspections] = useState<InspectionSummary[]>([]);
  const [selectedInspectionId, setSelectedInspectionId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadWorkspaceData = useCallback(async (preferInspectionId?: string) => {
    setLoading(true);
    setError(null);
    try {
      const [h, ds, list] = await Promise.all([
        apiClient.getHealth(),
        apiClient.getDatasets(),
        apiClient.listInspections(),
      ]);
      setHealth(h);
      setDatasets(ds);
      setInspections(list);
      setSelectedInspectionId((prev) => {
        if (preferInspectionId && list.some((x) => x.inspection_id === preferInspectionId)) {
          return preferInspectionId;
        }
        if (prev && list.some((x) => x.inspection_id === prev)) {
          return prev;
        }
        return list[0]?.inspection_id ?? null;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed connecting to CADVISION AI backend.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkspaceData();
  }, [loadWorkspaceData]);

  const activeInspection =
    inspections.find((i) => i.inspection_id === selectedInspectionId) ?? inspections[0] ?? null;

  const handleInspectionCompleted = useCallback(
    async (newInspectionId: string) => {
      await loadWorkspaceData(newInspectionId);
    },
    [loadWorkspaceData],
  );

  return (
    <AppShell
      activePage={activePage}
      onNavigate={setActivePage}
      inspections={inspections}
      selectedInspectionId={selectedInspectionId}
      onSelectInspection={setSelectedInspectionId}
      health={health}
    >
      {loading && inspections.length === 0 ? (
        <LoadingState message="Connecting to FastAPI inspection backend..." />
      ) : error && inspections.length === 0 ? (
        <ErrorState message={error} onRetry={() => void loadWorkspaceData()} />
      ) : (
        <>
          {error && <ErrorState message={error} onRetry={() => void loadWorkspaceData()} />}
          <motion.div
            key={activePage}
            initial={{ opacity: 0.92, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.16 }}
          >
            {activePage === "overview" && (
              <OverviewPage
                inspections={inspections}
                activeInspection={activeInspection}
                datasets={datasets}
                health={health}
                onSelectInspection={setSelectedInspectionId}
                onNavigateVisual={() => setActivePage("visual-inspection")}
              />
            )}
            {activePage === "new-inspection" && (
              <NewInspectionPage
                datasets={datasets}
                onInspectionCompleted={handleInspectionCompleted}
              />
            )}
            {activePage === "visual-inspection" && (
              <VisualInspectionPage inspectionId={selectedInspectionId} />
            )}
            {activePage === "component-explorer" && (
              <ComponentExplorerPage inspectionId={selectedInspectionId} />
            )}
            {activePage === "reports" && <ReportsPage inspectionId={selectedInspectionId} />}
            {activePage === "settings" && <SettingsPage health={health} datasets={datasets} />}
          </motion.div>
        </>
      )}
    </AppShell>
  );
};

export const App: React.FC = () => (
  <ThemeProvider>
    <CadvisionAppContent />
  </ThemeProvider>
);

export default App;
