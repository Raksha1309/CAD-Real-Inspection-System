"""Unit tests for Milestone 1 data loader."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from src.data.loader import discover_and_load_dataset, resolve_dataset_root


class TestDataLoader(unittest.TestCase):
    """Tests dataset path resolution, loading, and validation."""

    def test_resolve_prefers_workspace_root_when_both_exist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            preferred = root / "AI_sample_CAD"
            fallback = root / "dataset" / "raw" / "AI_sample_CAD"
            preferred.mkdir(parents=True)
            fallback.mkdir(parents=True)
            (preferred / "marker.txt").write_text("pref", encoding="utf-8")
            (fallback / "marker.txt").write_text("fall", encoding="utf-8")

            resolved, src = resolve_dataset_root(workspace_root=root)
            self.assertEqual(resolved, preferred.resolve())
            self.assertIn("workspace_root", src)

    def test_resolve_falls_back_to_dataset_raw(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fallback = root / "dataset" / "raw" / "AI_sample_CAD"
            fallback.mkdir(parents=True)
            (fallback / "marker.txt").write_text("fall", encoding="utf-8")

            resolved, src = resolve_dataset_root(workspace_root=root)
            self.assertEqual(resolved, fallback.resolve())
            self.assertIn("dataset_raw", src)

    def test_resolve_raises_when_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                resolve_dataset_root(workspace_root=Path(tmp))

    def test_load_actual_dataset_and_validate_metadata(self) -> None:
        summary = discover_and_load_dataset()
        self.assertEqual(len(summary.sample_groups), 2)

        by_name = {g.group_name: g for g in summary.sample_groups}
        self.assertIn("Main_sample", by_name)
        self.assertIn("TestCase2", by_name)

        main = by_name["Main_sample"]
        self.assertEqual((main.bg_baseline.width, main.bg_baseline.height), (4032, 3024))
        self.assertEqual(len(main.bg_test_variants), 3)
        self.assertEqual(len(main.mappings), 32)
        self.assertTrue(main.validation.dimensions_match)
        self.assertTrue(main.validation.json_key_matches_mask_filename)
        self.assertTrue(main.validation.mask_g_all_zero)
        self.assertTrue(main.validation.mask_b_all_zero)
        self.assertEqual(main.validation.unmapped_mask_values, [])
        self.assertEqual(main.validation.zero_pixel_mapped_stencils, [29, 30, 31])

        tc2 = by_name["TestCase2"]
        self.assertEqual((tc2.bg_baseline.width, tc2.bg_baseline.height), (2902, 2176))
        self.assertEqual(len(tc2.bg_test_variants), 0)
        self.assertEqual(len(tc2.mappings), 32)
        self.assertTrue(tc2.validation.dimensions_match)
        self.assertFalse(tc2.validation.json_key_matches_mask_filename)
        self.assertEqual(tc2.validation.json_root_key, "0000_00.bmp")
        self.assertEqual(tc2.validation.unmapped_mask_values, [])
        self.assertEqual(
            tc2.validation.zero_pixel_mapped_stencils,
            [1, 3, 6, 10, 12, 13, 18, 20, 26, 27],
        )


if __name__ == "__main__":
    unittest.main()
