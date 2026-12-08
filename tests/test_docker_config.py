"""Verification tests for Docker containerization files and environment overrides."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.main import _get_cors_origins
from src.dashboard.data_service import get_dashboard_dirs


class TestDockerConfiguration(unittest.TestCase):
    """Validate Dockerfiles, Nginx proxy config, Compose topology, and env overrides."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = Path(__file__).resolve().parent.parent

    def test_required_container_files_exist(self) -> None:
        required = [
            "backend/Dockerfile",
            "backend/requirements.txt",
            "frontend/Dockerfile",
            "frontend/nginx.conf",
            "docker-compose.yml",
            ".env.example",
            ".dockerignore",
            "frontend/.dockerignore",
        ]
        for rel in required:
            with self.subTest(file=rel):
                self.assertTrue((self.root / rel).is_file(), f"Missing container file: {rel}")

    def test_backend_dockerfile_and_nginx_compose_contracts(self) -> None:
        backend_df = (self.root / "backend/Dockerfile").read_text(encoding="utf-8")
        self.assertIn("FROM python:3.11-slim", backend_df)
        self.assertIn("USER appuser", backend_df)
        self.assertIn("/api/health", backend_df)
        self.assertIn("backend.main:app", backend_df)
        self.assertIn("0.0.0.0", backend_df)
        self.assertIn("${PORT:-8000}", backend_df)

        nginx_conf = (self.root / "frontend/nginx.conf").read_text(encoding="utf-8")
        self.assertIn("location /api/", nginx_conf)
        self.assertIn("proxy_pass ${BACKEND_INTERNAL_URL};", nginx_conf)
        self.assertNotIn("proxy_pass http://localhost", nginx_conf)
        self.assertNotIn("proxy_pass http://127.0.0.1", nginx_conf)
        self.assertIn("try_files $uri $uri/ /index.html;", nginx_conf)
        self.assertIn("client_max_body_size ${NGINX_CLIENT_MAX_BODY_SIZE};", nginx_conf)

        compose = (self.root / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn(":/app/AI_sample_CAD:ro", compose)
        self.assertIn("condition: service_healthy", compose)
        self.assertIn("inspection_uploads:", compose)
        self.assertIn("inspection_runs:", compose)
        self.assertIn(":-3000}:80", compose)
        self.assertIn(":-8000}:${BACKEND_INTERNAL_PORT:-8000}", compose)
        self.assertIn("BACKEND_INTERNAL_URL:", compose)

    def test_environment_variable_overrides(self) -> None:
        with patch.dict(
            os.environ,
            {
                "CORS_ORIGINS": "http://localhost:3000, https://cadvision.local",
                "OUTPUT_DIR": "/tmp/cadvision_out",
                "UPLOAD_DIR": "/tmp/cadvision_uploads",
            },
            clear=False,
        ):
            origins = _get_cors_origins()
            self.assertEqual(origins, ["http://localhost:3000", "https://cadvision.local"])
            dirs = get_dashboard_dirs()
            self.assertEqual(dirs["outputs"], Path("/tmp/cadvision_out"))
            self.assertEqual(dirs["uploads"], Path("/tmp/cadvision_uploads"))
            self.assertEqual(dirs["runs"], Path("/tmp/cadvision_out/dashboard/runs"))

        # Explicit project_root passed by tests must still bypass global env overrides
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"OUTPUT_DIR": "/tmp/ignored"}, clear=False):
                scoped_dirs = get_dashboard_dirs(project_root=Path(tmp))
                self.assertEqual(scoped_dirs["outputs"], Path(tmp) / "outputs")
