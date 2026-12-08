"""Unit and integration tests for the CADVISION AI Streamlit dashboard layer."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from src.dashboard.data_service import (
    filter_component_records,
    generate_pdf_report,
    get_dashboard_dirs,
    load_component_report_df,
    load_dataset_summary_safe,
    load_inspection_catalog,
    load_markdown_evaluation_report,
    run_single_dashboard_inspection,
    save_uploaded_image_safely,
    validate_image_path,
)
from src.dashboard.visualization import (
    build_cad_real_overlay,
    build_inspection_history_bar,
    build_status_distribution_donut,
    crop_zoom_region,
)


class TestDashboardService(unittest.TestCase):
    """Tests dashboard data loading, parsing, filtering, validation, and output isolation."""

    def test_dashboard_data_loading_and_report_parsing(self) -> None:
        root = Path.cwd()
        ds, err = load_dataset_summary_safe(project_root=root)
        self.assertIsNone(err)
        self.assertIsNotNone(ds)

        entries = load_inspection_catalog(project_root=root, dataset=ds)
        pipeline_entries = [e for e in entries if e.source == "pipeline"]
        self.assertEqual(len(pipeline_entries), 5)

        tc2 = next(
            e for e in pipeline_entries if e.group_name == "TestCase2" and e.image_name == "BG_00.png"
        )
        df = load_component_report_df(tc2.report_csv_path)
        self.assertEqual(len(df), 32)
        self.assertIn("stencil_value", df.columns)
        self.assertIn("component_name", df.columns)
        self.assertIn("status", df.columns)

        md = load_markdown_evaluation_report(root)
        self.assertIsNotNone(md)
        self.assertIn("TestCase2", md)

        # Verify Plotly figures build cleanly from real data
        donut = build_status_distribution_donut(tc2.counts, "TestCase2")
        hist = build_inspection_history_bar(pipeline_entries)
        self.assertGreater(len(donut.data), 0)
        self.assertGreater(len(hist.data), 0)

    def test_component_filtering(self) -> None:
        df = load_component_report_df(Path("outputs/reports/TestCase2_BG_00_report.csv"))
        absent_only = filter_component_records(df, statuses=["ABSENT"])
        self.assertEqual(len(absent_only), 2)
        self.assertEqual(set(absent_only["component_name"]), {"Bolts_M8_1", "Bolts_M8_2"})

        search_m10 = filter_component_records(df, statuses=None, search_query="Bolts_M10_1")
        self.assertEqual(len(search_m10), 1)
        self.assertEqual(int(search_m10.iloc[0]["stencil_value"]), 19)

        empty_match = filter_component_records(df, statuses=["ABSENT"], search_query="Side cover-1")
        self.assertTrue(empty_match.empty)

    def test_image_path_validation_and_missing_file_handling(self) -> None:
        ok_real, _ = validate_image_path(Path("outputs/annotated/TestCase2_BG_00_annotated.png"))
        self.assertTrue(ok_real)

        ok_missing, msg_missing = validate_image_path(Path("outputs/annotated/does_not_exist.png"))
        self.assertFalse(ok_missing)
        self.assertIn("does not exist", msg_missing)

        with tempfile.TemporaryDirectory() as tmp:
            bad_ext = Path(tmp) / "test.txt"
            bad_ext.write_text("not an image", encoding="utf-8")
            ok_ext, msg_ext = validate_image_path(bad_ext)
            self.assertFalse(ok_ext)
            self.assertIn("Unsupported", msg_ext)

            corrupt_png = Path(tmp) / "corrupt.png"
            corrupt_png.write_bytes(b"corrupt_bytes")
            ok_corrupt, _ = validate_image_path(corrupt_png)
            self.assertFalse(ok_corrupt)

            # Missing dataset directory graceful handling
            ds_missing, err_missing = load_dataset_summary_safe(project_root=Path(tmp))
            self.assertIsNone(ds_missing)
            self.assertIsNotNone(err_missing)

            with self.assertRaises(FileNotFoundError):
                load_component_report_df(Path(tmp) / "missing.csv")

    def test_upload_and_dashboard_run_isolation_from_pipeline_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            # Copy only dataset/raw? No, run against real dataset while routing outputs to tmp_root!
            ds, err = load_dataset_summary_safe(project_root=Path.cwd())
            self.assertIsNone(err)
            assert ds is not None
            tc2 = next(g for g in ds.sample_groups if g.group_name == "TestCase2")

            # Test safe upload saving under outputs/dashboard/uploads/
            src_bytes = tc2.bg_baseline.path.read_bytes()
            saved_upload, dims = save_uploaded_image_safely(
                src_bytes,
                "TestCase2_custom_check.png",
                project_root=tmp_root,
            )
            self.assertTrue(saved_upload.is_file())
            self.assertEqual(dims, (2902, 2176))
            dirs = get_dashboard_dirs(tmp_root)
            self.assertTrue(saved_upload.resolve().is_relative_to(dirs["uploads"].resolve()))

            # Reject invalid upload bytes without leaving stray file
            with self.assertRaises(ValueError):
                save_uploaded_image_safely(b"not-a-png", "bad.png", project_root=tmp_root)

            # Run dashboard inspection and verify outputs stay strictly in outputs/dashboard/runs/
            entry = run_single_dashboard_inspection(
                group=tc2,
                physical_image_path=saved_upload,
                image_display_name="TestCase2_custom_check.png",
                is_uploaded_image=True,
                project_root=tmp_root,
            )
            self.assertTrue(entry.report_csv_path.resolve().is_relative_to(dirs["runs"].resolve()))
            self.assertTrue(entry.annotated_image_path.resolve().is_relative_to(dirs["runs"].resolve()))
            self.assertFalse((dirs["reports"] / "evaluation_summary.csv").exists())
            self.assertFalse(dirs["annotated"].exists())

            # Test PDF export into outputs/dashboard/reports/
            df = load_component_report_df(entry.report_csv_path)
            pdf_path = dirs["dashboard"] / "reports" / "test_export.pdf"
            generate_pdf_report(entry, df, pdf_path)
            self.assertTrue(pdf_path.is_file())
            self.assertGreater(pdf_path.stat().st_size, 5_000)

    def test_overlay_and_zoom_helpers(self) -> None:
        a = np.full((240, 320, 3), 80, dtype=np.uint8)
        b = np.full((240, 320, 3), 180, dtype=np.uint8)
        ov = build_cad_real_overlay(a, b, alpha_cad=0.5, show_cad_edges=False)
        self.assertEqual(ov.shape, (240, 320, 3))
        zoomed = crop_zoom_region(ov, "Custom Pan & Zoom", zoom_factor=2.0, center_x_pct=50.0, center_y_pct=50.0)
        self.assertEqual(zoomed.shape, (120, 160, 3))

    def test_streamlit_all_six_pages_render_without_exceptions(self) -> None:
        from streamlit.testing.v1 import AppTest

        app_path = Path(__file__).resolve().parents[1] / "src" / "dashboard" / "app.py"
        at = AppTest.from_file(str(app_path), default_timeout=30)
        at.run()
        self.assertFalse(at.exception)
        for page in [
            "NEW INSPECTION",
            "VISUAL INSPECTION WORKSPACE",
            "COMPONENT EXPLORER",
            "REPORTS",
            "SYSTEM INFORMATION",
        ]:
            at.sidebar.radio[0].set_value(page).run()
            self.assertFalse(at.exception, f"Exception on page {page}: {at.exception}")


if __name__ == "__main__":
    unittest.main()
