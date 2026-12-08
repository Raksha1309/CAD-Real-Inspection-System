"""Integration and ground-truth regression tests for Milestones 3 & 4."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.inspection.presence import PresenceStatus
from src.pipeline import run_pipeline


class TestInspectionPipeline(unittest.TestCase):
    """Validates end-to-end ground-truth regression and classification invariants."""

    def test_end_to_end_pipeline_outputs_and_classifications(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            results = run_pipeline(output_dir=Path(tmp))
            self.assertEqual(len(results), 5)

            by_key = {(r.group_name, r.image_name): r for r in results}

            # Consistency invariant: all 32 mapped components accounted for,
            # and UNOBSERVABLE / NOT_IN_MASK are never treated as ABSENT.
            for res in results:
                self.assertEqual(len(res.records), 32)
                stencils = {r.stencil_value for r in res.records}
                self.assertEqual(stencils, set(range(1, 33)))
                for r in res.records:
                    if r.mask_category == "Zero-pixel mapping":
                        self.assertEqual(r.status, PresenceStatus.NOT_IN_MASK)
                        self.assertNotEqual(r.status, PresenceStatus.ABSENT)
                    elif r.mask_category == "Boundary-only or potentially unobservable region":
                        self.assertEqual(r.status, PresenceStatus.UNOBSERVABLE)
                        self.assertNotEqual(r.status, PresenceStatus.ABSENT)

            # 1. Main baseline: 12 PRESENT, 0 ABSENT, 2 UNCERTAIN
            main_base = by_key[("Main_sample", "BG_00.png")]
            base_counts = main_base.status_counts()
            self.assertEqual(base_counts[PresenceStatus.PRESENT.value], 12)
            self.assertEqual(base_counts[PresenceStatus.ABSENT.value], 0)
            self.assertEqual(base_counts[PresenceStatus.UNCERTAIN.value], 2)
            self.assertEqual(base_counts[PresenceStatus.UNOBSERVABLE.value], 15)
            self.assertEqual(base_counts[PresenceStatus.NOT_IN_MASK.value], 3)

            # 2. Main TestImage: 10 PRESENT, 2 ABSENT (top-right washer [10] & bolt [24])
            main_test1 = by_key[("Main_sample", "BG_00_TestImage.png")]
            t1_counts = main_test1.status_counts()
            self.assertEqual(t1_counts[PresenceStatus.PRESENT.value], 10)
            self.assertEqual(t1_counts[PresenceStatus.ABSENT.value], 2)
            absent_sv = {
                r.stencil_value for r in main_test1.records if r.status == PresenceStatus.ABSENT
            }
            self.assertEqual(absent_sv, {10, 24})

            # 3. Main TestImage2: shifted component must NOT be classified as ABSENT
            main_test2 = by_key[("Main_sample", "BG_00_TestImage2.png")]
            self.assertEqual(main_test2.status_counts()[PresenceStatus.ABSENT.value], 0)
            t2_by_sv = {r.stencil_value: r for r in main_test2.records}
            self.assertNotEqual(t2_by_sv[10].status, PresenceStatus.ABSENT)
            self.assertNotEqual(t2_by_sv[24].status, PresenceStatus.ABSENT)
            self.assertEqual(t2_by_sv[10].status, PresenceStatus.UNCERTAIN)

            # 4. Main TestImage3: corrupted component ([25]) must NOT be classified as ABSENT
            main_test3 = by_key[("Main_sample", "BG_00_TestImage3.png")]
            self.assertEqual(main_test3.status_counts()[PresenceStatus.ABSENT.value], 0)
            t3_by_sv = {r.stencil_value: r for r in main_test3.records}
            self.assertNotEqual(t3_by_sv[25].status, PresenceStatus.ABSENT)
            self.assertEqual(t3_by_sv[25].status, PresenceStatus.UNCERTAIN)

            # 5. TestCase2: 6 PRESENT, 2 ABSENT, with missing M8 bolts [30] & [31] identified
            tc2 = by_key[("TestCase2", "BG_00.png")]
            self.assertTrue(tc2.is_genuine_physical_defect_case)
            tc2_counts = tc2.status_counts()
            self.assertEqual(tc2_counts[PresenceStatus.PRESENT.value], 6)
            self.assertEqual(tc2_counts[PresenceStatus.ABSENT.value], 2)
            self.assertEqual(tc2_counts[PresenceStatus.UNCERTAIN.value], 0)
            self.assertEqual(tc2_counts[PresenceStatus.NOT_IN_MASK.value], 10)
            self.assertEqual(tc2_counts[PresenceStatus.UNOBSERVABLE.value], 14)
            tc2_absent = {
                (r.stencil_value, r.component_name)
                for r in tc2.records
                if r.status == PresenceStatus.ABSENT
            }
            self.assertEqual(tc2_absent, {(30, "Bolts_M8_2"), (31, "Bolts_M8_1")})

            # Verify expected report and image files in temp output directory
            self.assertTrue((Path(tmp) / "reports" / "evaluation_summary.csv").is_file())
            self.assertTrue((Path(tmp) / "reports" / "evaluation_summary.md").is_file())
            self.assertTrue((Path(tmp) / "annotated" / "TestCase2_BG_00_annotated.png").is_file())


if __name__ == "__main__":
    unittest.main()
