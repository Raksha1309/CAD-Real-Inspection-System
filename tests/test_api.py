"""FastAPI backend API tests for CADVISION AI."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api.routes import get_default_service
from backend.main import app
from backend.services.inspection_service import InspectionBackendService


class TestFastAPIBackend(unittest.TestCase):
    """Tests all REST endpoints, error handling, upload safety, and report exports."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_health_and_datasets(self) -> None:
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["dataset_available"])
        self.assertEqual(data["sample_group_count"], 2)
        self.assertGreaterEqual(data["inspection_count"], 5)

        ds_resp = self.client.get("/api/datasets")
        self.assertEqual(ds_resp.status_code, 200)
        ds_data = ds_resp.json()
        group_names = {g["group_name"] for g in ds_data["groups"]}
        self.assertEqual(group_names, {"Main_sample", "TestCase2"})

    def test_inspections_components_images_and_reports(self) -> None:
        list_resp = self.client.get("/api/inspections")
        self.assertEqual(list_resp.status_code, 200)
        items = list_resp.json()
        self.assertGreaterEqual(len(items), 5)

        tc2 = next(
            i for i in items if i["group_name"] == "TestCase2" and i["image_name"] == "BG_00.png"
        )
        iid = tc2["inspection_id"]

        detail = self.client.get(f"/api/inspections/{iid}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["inspection"]["counts"]["ABSENT"], 2)

        # Component filtering & sorting
        comp_absent = self.client.get(
            f"/api/inspections/{iid}/components",
            params={"status": "ABSENT", "sort_by": "stencil_value", "sort_dir": "asc"},
        )
        self.assertEqual(comp_absent.status_code, 200)
        cdata = comp_absent.json()
        self.assertEqual(cdata["total_components"], 32)
        self.assertEqual(cdata["filtered_count"], 2)
        self.assertEqual(
            [c["component_name"] for c in cdata["items"]],
            ["Bolts_M8_2", "Bolts_M8_1"],
        )

        # Image endpoints
        imgs = self.client.get(f"/api/inspections/{iid}/images").json()
        self.assertIsNotNone(imgs["annotated_url"])
        ann_png = self.client.get(imgs["annotated_url"])
        self.assertEqual(ann_png.status_code, 200)
        self.assertEqual(ann_png.headers["content-type"], "image/png")
        self.assertGreater(len(ann_png.content), 10_000)

        overlay_png = self.client.get(f"/api/inspections/{iid}/images/aligned_overlay?opacity=0.5&edges=true")
        self.assertEqual(overlay_png.status_code, 200)
        self.assertEqual(overlay_png.headers["content-type"], "image/png")

        roi_png = self.client.get(f"/api/inspections/{iid}/components/30/roi/physical")
        self.assertEqual(roi_png.status_code, 200)
        self.assertEqual(roi_png.headers["content-type"], "image/png")

        # Report detail + CSV download
        rep = self.client.get(f"/api/reports/{iid}")
        self.assertEqual(rep.status_code, 200)
        rdata = rep.json()
        self.assertEqual(len(rdata["absent_items"]), 2)
        csv_dl = self.client.get(rdata["csv_download_url"])
        self.assertEqual(csv_dl.status_code, 200)
        self.assertIn("Bolts_M8_1", csv_dl.text)

    def test_post_inspection_execution_and_error_handling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            svc = InspectionBackendService(project_root=tmp_root)
            # Point dataset lookup to real workspace while writing outputs to tmp_root
            real_ds, _ = InspectionBackendService(project_root=Path.cwd()).get_dataset()
            svc._dataset_cache = real_ds
            app.dependency_overrides[get_default_service] = lambda: svc

            # Execute inspection on existing TestCase2 image (sync mode for deterministic assertion)
            resp = self.client.post(
                "/api/inspections",
                data={
                    "group_name": "TestCase2",
                    "existing_image_name": "BG_00.png",
                    "async_mode": "false",
                },
            )
            self.assertEqual(resp.status_code, 202)
            body = resp.json()
            self.assertEqual(body["status"], "completed")
            self.assertEqual(body["inspection"]["counts"]["ABSENT"], 2)

            # PDF generation endpoint on the newly run inspection
            new_iid = body["inspection_id"]
            pdf_resp = self.client.get(f"/api/reports/{new_iid}/pdf")
            self.assertEqual(pdf_resp.status_code, 200)
            self.assertEqual(pdf_resp.headers["content-type"], "application/pdf")
            self.assertGreater(len(pdf_resp.content), 5_000)

            # Invalid upload (unsupported extension)
            bad_ext = self.client.post(
                "/api/inspections",
                data={"group_name": "TestCase2", "async_mode": "false"},
                files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
            )
            self.assertEqual(bad_ext.status_code, 400)

            # Invalid upload (corrupted PNG)
            bad_png = self.client.post(
                "/api/inspections",
                data={"group_name": "TestCase2", "async_mode": "false"},
                files={"file": ("broken.png", b"not-a-png", "image/png")},
            )
            self.assertEqual(bad_png.status_code, 400)

            # Missing inspection / missing group
            self.assertEqual(self.client.get("/api/inspections/missing-id").status_code, 404)
            self.assertEqual(
                self.client.post(
                    "/api/inspections",
                    data={"group_name": "UnknownGroup", "existing_image_name": "BG_00.png"},
                ).status_code,
                404,
            )


if __name__ == "__main__":
    unittest.main()
