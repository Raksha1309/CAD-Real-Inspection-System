"""Final validation regression tests: output consistency and failed-alignment safety."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

from src.data.components import extract_components
from src.data.loader import discover_and_load_dataset
from src.inspection.alignment import AlignmentMetrics, AlignmentResult, LocalROIAlignment
from src.inspection.presence import PresenceStatus, inspect_component_presence


class TestOutputValidationAndSafety(unittest.TestCase):
    """Validates generated outputs, cross-report agreement, and failed-alignment safety."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = Path.cwd()
        cls.ann_dir = cls.root / "outputs" / "annotated"
        cls.rep_dir = cls.root / "outputs" / "reports"

    def test_all_expected_outputs_exist_and_are_non_empty(self) -> None:
        expected_annotated = [
            "Main_sample_original_mask.png",
            "Main_sample_cad_components_overview.png",
            "Main_sample_cad_components_grid.png",
            "Main_sample_BG_00_alignment_diagnostic.png",
            "Main_sample_BG_00_annotated.png",
            "Main_sample_BG_00_TestImage_alignment_diagnostic.png",
            "Main_sample_BG_00_TestImage_annotated.png",
            "Main_sample_BG_00_TestImage2_alignment_diagnostic.png",
            "Main_sample_BG_00_TestImage2_annotated.png",
            "Main_sample_BG_00_TestImage3_alignment_diagnostic.png",
            "Main_sample_BG_00_TestImage3_annotated.png",
            "TestCase2_original_mask.png",
            "TestCase2_cad_components_overview.png",
            "TestCase2_cad_components_grid.png",
            "TestCase2_BG_00_alignment_diagnostic.png",
            "TestCase2_BG_00_annotated.png",
        ]
        for fname in expected_annotated:
            fpath = self.ann_dir / fname
            self.assertTrue(fpath.is_file(), f"Missing annotated image: {fpath}")
            self.assertGreater(fpath.stat().st_size, 10_000, f"Empty/corrupt PNG: {fpath}")

        expected_reports = [
            "dataset_summary.json",
            "evaluation_summary.csv",
            "evaluation_summary.md",
            "Main_sample_BG_00_report.csv",
            "Main_sample_BG_00_TestImage_report.csv",
            "Main_sample_BG_00_TestImage2_report.csv",
            "Main_sample_BG_00_TestImage3_report.csv",
            "TestCase2_BG_00_report.csv",
        ]
        for fname in expected_reports:
            fpath = self.rep_dir / fname
            self.assertTrue(fpath.is_file(), f"Missing report: {fpath}")
            self.assertGreater(fpath.stat().st_size, 100, f"Empty report: {fpath}")

    def test_csv_markdown_and_annotated_image_consistency(self) -> None:
        eval_csv = pd.read_csv(self.rep_dir / "evaluation_summary.csv")
        md_text = (self.rep_dir / "evaluation_summary.md").read_text(encoding="utf-8")

        with open(self.rep_dir / "dataset_summary.json", "r", encoding="utf-8") as f:
            ds_meta = json.load(f)
        self.assertEqual(ds_meta["sample_group_count"], 2)

        dataset = discover_and_load_dataset(workspace_root=self.root)
        json_by_group = {
            g.group_name: {m.stencil_value: m.name for m in g.mappings}
            for g in dataset.sample_groups
        }
        dims_by_group = {
            g.group_name: (g.bg_baseline.width, g.bg_baseline.height)
            for g in dataset.sample_groups
        }

        for _, row in eval_csv.iterrows():
            group = str(row["group_name"])
            img_name = str(row["image_name"])
            stem = Path(img_name).stem

            # Verify per-image CSV exists and matches JSON mapping IDs/names and summary counts
            rep_df = pd.read_csv(self.rep_dir / f"{group}_{stem}_report.csv")
            self.assertEqual(len(rep_df), 32)
            csv_mapping = dict(zip(rep_df["stencil_value"], rep_df["component_name"]))
            self.assertEqual(csv_mapping, json_by_group[group])

            counts = rep_df["status"].value_counts().to_dict()
            for status in PresenceStatus:
                self.assertEqual(int(row[status.value]), int(counts.get(status.value, 0)))

            # Verify absent/uncertain component strings appear in Markdown evaluation summary
            self.assertIn(img_name, md_text)
            absent_rows = rep_df[rep_df["status"] == "ABSENT"]
            for _, arow in absent_rows.iterrows():
                token = f"[{int(arow['stencil_value'])}] {arow['component_name']}"
                self.assertIn(token, str(row["absent_components"]))
                self.assertIn(token, md_text)

            # Verify annotated PNG matches image dimensions and reflects status color cues
            ann_path = self.ann_dir / f"{group}_{stem}_annotated.png"
            with Image.open(ann_path) as img:
                self.assertEqual(img.size, dims_by_group[group])
                arr = np.array(img.convert("RGB"))

            # Green contours for PRESENT components
            green_px = np.sum((arr[:, :, 1] > 180) & (arr[:, :, 0] < 90) & (arr[:, :, 2] < 110))
            self.assertGreater(green_px, 500)

            # Red highlight pixels must exist iff ABSENT > 0
            red_px = np.sum((arr[:, :, 0] > 190) & (arr[:, :, 1] < 90) & (arr[:, :, 2] < 90))
            if int(row["ABSENT"]) > 0:
                self.assertGreater(red_px, 500)
            else:
                self.assertLess(red_px, 100)

            # Amber highlight pixels must exist if UNCERTAIN > 0
            amber_px = np.sum((arr[:, :, 0] > 190) & (arr[:, :, 1] > 140) & (arr[:, :, 2] < 70))
            if int(row["UNCERTAIN"]) > 0:
                self.assertGreater(amber_px, 500)

    def test_failed_alignment_never_becomes_absent(self) -> None:
        dataset = discover_and_load_dataset(workspace_root=self.root)
        tc2 = next(g for g in dataset.sample_groups if g.group_name == "TestCase2")
        ext = extract_components(tc2)

        # Simulate a catastrophic failed alignment where CAD mask is pushed completely off-frame
        h, w = tc2.bg_baseline.height, tc2.bg_baseline.width
        empty_mask = np.zeros((h, w), dtype=np.uint8)
        empty_fg = np.zeros((h, w, 3), dtype=np.uint8)
        failed_local = {
            c.stencil_value: LocalROIAlignment(
                stencil_value=c.stencil_value,
                name=c.name,
                dx_local=0.0,
                dy_local=0.0,
                peak_corr=0.02,
                peak_sharpness=0.01,
                edge_match_before=0.0,
                edge_match_after=0.0,
                accepted=False,
                reason="Simulated failed alignment",
            )
            for c in ext.components
            if c.pixel_area > 0
        }
        failed_alignment = AlignmentResult(
            group_name=tc2.group_name,
            bg_image_name=tc2.bg_baseline.name,
            scale_x=1.0,
            scale_y=1.0,
            chosen_method="identity",
            global_warp_2x3=np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32),
            global_accepted=False,
            validation_notes=["Simulated complete alignment failure."],
            metrics_before=AlignmentMetrics(0.0, 30.0, 0.0),
            metrics_after_global=AlignmentMetrics(0.0, 30.0, 0.0),
            aligned_fg_rgb=empty_fg,
            aligned_red_mask=empty_mask,
            local_refinements=failed_local,
        )

        inspection = inspect_component_presence(
            group_name=tc2.group_name,
            image_name=tc2.bg_baseline.name,
            bg_rgba=tc2.bg_baseline.array,
            extraction=ext,
            alignment=failed_alignment,
            is_digitally_modified_variant=False,
            is_genuine_physical_defect_case=True,
        )
        # Valid regions whose aligned masks are missing/unaligned must be UNCERTAIN, NEVER ABSENT
        self.assertEqual(inspection.status_counts()[PresenceStatus.ABSENT.value], 0)
        self.assertEqual(inspection.status_counts()[PresenceStatus.UNCERTAIN.value], 8)


if __name__ == "__main__":
    unittest.main()
