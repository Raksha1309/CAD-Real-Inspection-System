import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";

const MOCK_HEALTH = {
  status: "ok",
  project_name: "CADVISION AI",
  subtitle: "Industrial Component Inspection Platform",
  python_version: "3.11.0",
  opencv_version: "5.1.0",
  dataset_available: true,
  dataset_root: "AI_sample_CAD",
  resolution_source: "workspace_root (AI_sample_CAD/)",
  sample_group_count: 2,
  inspection_count: 1,
  limitations_notice: "Dataset contains only two physical assembly groups.",
};

const MOCK_DATASETS = {
  dataset_root: "AI_sample_CAD",
  resolution_source: "workspace_root (AI_sample_CAD/)",
  groups: [
    {
      group_name: "TestCase2",
      is_genuine_physical_defect_case: true,
      resolution: "2902x2176",
      width: 2902,
      height: 2176,
      cad_render_name: "FG_00.png",
      mask_name: "Mask_00_00.bmp",
      json_root_key: "0000_00.bmp",
      json_key_matches_mask: false,
      mapping_count: 32,
      zero_pixel_mapped_count: 10,
      physical_images: [
        {
          name: "BG_00.png",
          role: "bg_baseline",
          width: 2902,
          height: 2176,
          channels: 4,
          file_size_bytes: 5790228,
          is_digitally_modified_variant: false,
        },
      ],
    },
  ],
};

const MOCK_INSPECTION = {
  inspection_id: "pipeline--TestCase2--BG_00.png",
  source: "pipeline",
  group_name: "TestCase2",
  image_name: "BG_00.png",
  evaluation_category: "Genuine physical defect",
  global_alignment_method: "ecc_euclidean",
  edge_match_5px_after: 0.4646,
  chamfer_dist_after_px: 9.98,
  counts: {
    PRESENT: 6,
    ABSENT: 2,
    UNCERTAIN: 0,
    UNOBSERVABLE: 14,
    NOT_IN_MASK: 10,
  },
  total_mapped: 32,
  absent_components: "[30] Bolts_M8_2; [31] Bolts_M8_1",
  uncertain_components: "None",
  timestamp: "Baseline Pipeline Output",
};

const MOCK_COMPONENTS = {
  inspection_id: "pipeline--TestCase2--BG_00.png",
  total_components: 32,
  filtered_count: 1,
  page: 1,
  page_size: 12,
  items: [
    {
      group_name: "TestCase2",
      image_name: "BG_00.png",
      stencil_value: 30,
      component_name: "Bolts_M8_2",
      mask_category: "Valid mask region",
      status: "ABSENT",
      confidence: 0.88,
      pixel_area: 12172,
      interior_pixels_3x3: 11664,
      local_dx: 0,
      local_dy: 0,
      local_align_accepted: false,
      roi_intensity_std: 10.4,
      core_intensity_std: 11.0,
      roi_edge_density: 0.017,
      core_edge_density: 0.021,
      boundary_edge_recall: 0.01,
      lab_delta_vs_ring: 2.9,
      empty_hole_score: 0.88,
      reason: "Empty recessed circular mounting hole detected.",
      roi_available: true,
      cad_roi_url: "/api/inspections/pipeline--TestCase2--BG_00.png/components/30/roi/cad",
      mask_roi_url: "/api/inspections/pipeline--TestCase2--BG_00.png/components/30/roi/mask",
      physical_roi_url: "/api/inspections/pipeline--TestCase2--BG_00.png/components/30/roi/physical",
    },
  ],
};

function installMockFetch(failInitially = false) {
  let failedOnce = false;
  globalThis.fetch = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (failInitially && !failedOnce) {
      failedOnce = true;
      return new Response(JSON.stringify({ detail: "Backend offline" }), { status: 503 });
    }
    if (url.endsWith("/api/health")) {
      return new Response(JSON.stringify(MOCK_HEALTH), { status: 200 });
    }
    if (url.endsWith("/api/datasets")) {
      return new Response(JSON.stringify(MOCK_DATASETS), { status: 200 });
    }
    if (url.endsWith("/api/inspections")) {
      return new Response(JSON.stringify([MOCK_INSPECTION]), { status: 200 });
    }
    if (url.includes("/components")) {
      return new Response(JSON.stringify(MOCK_COMPONENTS), { status: 200 });
    }
    if (url.includes("/api/reports/")) {
      return new Response(
        JSON.stringify({
          inspection: MOCK_INSPECTION,
          absent_items: MOCK_COMPONENTS.items,
          uncertain_items: [],
          unobservable_count: 14,
          not_in_mask_count: 10,
          evaluation_markdown: "# Evaluation Summary\n\n- Verified sample",
          csv_download_url: "/api/reports/pipeline--TestCase2--BG_00.png/csv",
          pdf_download_url: "/api/reports/pipeline--TestCase2--BG_00.png/pdf",
          annotated_download_url: "/api/inspections/pipeline--TestCase2--BG_00.png/images/annotated?download=1",
        }),
        { status: 200 },
      );
    }
    if (url.includes("/api/inspections/")) {
      return new Response(
        JSON.stringify({
          inspection: MOCK_INSPECTION,
          images: {
            inspection_id: MOCK_INSPECTION.inspection_id,
            physical_url: "/api/inspections/x/images/physical",
            cad_reference_url: "/api/inspections/x/images/cad_reference",
            original_mask_url: "/api/inspections/x/images/original_mask",
            aligned_overlay_url: "/api/inspections/x/images/aligned_overlay",
            annotated_url: "/api/inspections/x/images/annotated",
            alignment_diagnostic_url: "/api/inspections/x/images/alignment_diagnostic",
          },
          limitations_notice: MOCK_HEALTH.limitations_notice,
        }),
        { status: 200 },
      );
    }
    return new Response(JSON.stringify({}), { status: 200 });
  }) as unknown as typeof fetch;
}

describe("CADVISION AI Frontend", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.removeAttribute("data-theme");
  });

  it("shows loading state, handles backend errors with retry, and navigates all 6 pages", async () => {
    installMockFetch(true);
    render(<App />);

    expect(screen.getByRole("status")).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Backend offline");
    });

    fireEvent.click(screen.getByRole("button", { name: "Retry" }));

    await waitFor(() => {
      expect(screen.getByText("Total Mapped")).toBeInTheDocument();
    });

    // Navigate across all remaining pages
    fireEvent.click(screen.getByRole("button", { name: "New Inspection" }));
    expect(screen.getByText("Inspection Configuration")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Visual Inspection" }));
    await waitFor(() => {
      expect(screen.getByText(/ecc_euclidean/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Component Explorer" }));
    await waitFor(() => {
      expect(screen.getAllByText("Bolts_M8_2").length).toBeGreaterThan(0);
    });

    fireEvent.click(screen.getByRole("button", { name: "Reports" }));
    await waitFor(() => {
      expect(screen.getByText("Export PDF Report")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Settings" }));
    expect(screen.getByText("Appearance & Interface Preferences")).toBeInTheDocument();
  });

  it("persists light and dark theme across localStorage and pages", async () => {
    installMockFetch(false);
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("Total Mapped")).toBeInTheDocument();
    });

    // Default theme is dark
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");

    // Toggle to light via topbar
    fireEvent.click(screen.getByRole("button", { name: /Toggle light or dark theme/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    expect(window.localStorage.getItem("cadvision-theme")).toBe("light");

    // Navigate to Settings and verify theme stays light, then switch back to dark
    fireEvent.click(screen.getByRole("button", { name: "Settings" }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");

    fireEvent.click(screen.getByRole("button", { name: "Dark Theme" }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(window.localStorage.getItem("cadvision-theme")).toBe("dark");
  });
});
