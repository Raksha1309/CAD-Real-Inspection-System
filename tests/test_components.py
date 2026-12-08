"""Unit tests for Milestone 2 component extraction."""

from __future__ import annotations

import unittest

import numpy as np

from src.data.components import (
    MaskRegionCategory,
    extract_components,
    extract_red_channel_mask,
)
from src.data.loader import discover_and_load_dataset


class TestComponentExtraction(unittest.TestCase):
    """Tests Red-channel extraction, immutability, geometry, and categorization."""

    def test_red_channel_read_only_and_unchanged(self) -> None:
        summary = discover_and_load_dataset()
        main = next(g for g in summary.sample_groups if g.group_name == "Main_sample")
        red = extract_red_channel_mask(main.mask.array)
        self.assertFalse(red.flags.writeable)
        self.assertTrue(np.array_equal(red, main.mask.array[:, :, 0]))

    def test_extract_components_main_and_testcase2(self) -> None:
        summary = discover_and_load_dataset()
        by_name = {g.group_name: g for g in summary.sample_groups}

        main_res = extract_components(by_name["Main_sample"])
        main_counts = main_res.summary_counts()
        self.assertEqual(len(main_res.components), 32)
        self.assertEqual(main_counts[MaskRegionCategory.VALID_MASK_REGION.value], 14)
        self.assertEqual(main_counts[MaskRegionCategory.ZERO_PIXEL_MAPPING.value], 3)
        self.assertEqual(
            main_counts[MaskRegionCategory.BOUNDARY_OR_POTENTIALLY_UNOBSERVABLE.value], 15
        )

        # Ensure zero-pixel and boundary components are retained, never discarded
        by_sv = {c.stencil_value: c for c in main_res.components}
        self.assertEqual(by_sv[29].category, MaskRegionCategory.ZERO_PIXEL_MAPPING)
        self.assertEqual(by_sv[1].category, MaskRegionCategory.BOUNDARY_OR_POTENTIALLY_UNOBSERVABLE)
        self.assertEqual(by_sv[24].category, MaskRegionCategory.VALID_MASK_REGION)
        self.assertIsNotNone(by_sv[24].centroid_xy)
        self.assertIsNotNone(by_sv[24].bbox_xyxy)

        tc2_res = extract_components(by_name["TestCase2"])
        tc2_counts = tc2_res.summary_counts()
        self.assertEqual(len(tc2_res.components), 32)
        self.assertEqual(tc2_counts[MaskRegionCategory.VALID_MASK_REGION.value], 8)
        self.assertEqual(tc2_counts[MaskRegionCategory.ZERO_PIXEL_MAPPING.value], 10)
        self.assertEqual(
            tc2_counts[MaskRegionCategory.BOUNDARY_OR_POTENTIALLY_UNOBSERVABLE.value], 14
        )


if __name__ == "__main__":
    unittest.main()
