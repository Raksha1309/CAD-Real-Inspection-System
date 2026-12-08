# CADVISION AI — Docker Containerization & Validation Report

**Date:** 2026-12-09  
**Toolchain Observed:** `Docker version 29.10.1, build c48360f` · `Docker Compose version v5.8.1` (`linux/x86_64`)  
**Pipeline & Dataset Integrity:** Zero modifications to `src/` CV algorithms or `AI_sample_CAD/` original dataset files (`11` files preserved untouched).

---

## 1. Containerization Deliverables Created / Updated

| Artifact | Purpose & Verified Configuration |
| :--- | :--- |
| [backend/Dockerfile](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/backend/Dockerfile) | `python:3.11-slim` base, installs OpenCV runtime libs (`libgl1`, `libglib2.0-0`, `libsm6`, `libxext6`), installs [backend/requirements.txt](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/backend/requirements.txt), creates non-root `appuser` (`uid=100`), pre-seeds `outputs/annotated` & `outputs/reports`, defines `/api/health` `HEALTHCHECK`, runs `uvicorn backend.main:app --host 0.0.0.0 --port 8000`. |
| [backend/requirements.txt](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/backend/requirements.txt) | Pinned direct runtime dependencies (`fastapi==0.165.2`, `uvicorn==0.55.0`, `opencv-python==5.1.0.95`, `numpy==2.4.6`, `scipy==1.17.1`, `pandas==3.1.2`, `scikit-image==0.26.0`, `pillow==13.0.0`, `matplotlib==3.11.2`, `plotly==7.2.0`, `pydantic==2.14.4`, `python-multipart==0.0.34`, `httpx==0.29.0`, `tqdm==4.70.1`). |
| [backend/main.py](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/backend/main.py) | Added `CORS_ORIGINS` environment variable support while defaulting to include `http://localhost:3000` / `127.0.0.1:3000` alongside Vite dev ports `5173` and `4173`. |
| [backend/api/main.py](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/backend/api/main.py) | Compatibility ASGI module re-exporting `app` from `backend.main`. |
| [src/dashboard/data_service.py](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/src/dashboard/data_service.py) | Added `DATASET_DIR`, `OUTPUT_DIR`, and `UPLOAD_DIR` environment variable support plus `_rel_to_root` / `_resolve_stored_path` helpers so absolute Docker volume paths (`OUTPUT_DIR=/app/outputs`) store and reload cleanly without relative-path mismatches. |
| [frontend/Dockerfile](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/frontend/Dockerfile) | Multi-stage build: Stage 1 (`node:20-alpine`) runs `npm ci` + `npm run build`; Stage 2 (`nginx:1.27-alpine`) serves `/usr/share/nginx/html` on port `80` with `HEALTHCHECK`. |
| [frontend/nginx.conf](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/frontend/nginx.conf) | Listens on port `80`, allows `client_max_body_size 64m`, proxies `/api/` to `http://backend:8000` (`300s` timeouts), caches `/assets/`, and falls back to `/index.html` for React SPA routes. |
| [docker-compose.yml](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/docker-compose.yml) | Orchestrates `backend` (`${BACKEND_PORT:-8000}:8000`) and `frontend` (`${FRONTEND_PORT:-3000}:80`) on `cadvision-net` with `depends_on: backend: condition: service_healthy`, read-only mount `./AI_sample_CAD:/app/AI_sample_CAD:ro`, and persistent named volumes `inspection_uploads` & `inspection_runs`. |
| [.env.example](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/.env.example), [.dockerignore](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/.dockerignore), [frontend/.dockerignore](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/frontend/.dockerignore) | Environment template and build-context exclusions (`venv/`, `node_modules/`, `dist/`, `AI_sample_CAD/`, `outputs/dashboard/`). |
| [README.md](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/README.md) | Added Section `5A. Docker Containerized Setup & Usage (Windows PowerShell)`. |
| [tests/test_docker_config.py](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/tests/test_docker_config.py) | Unit tests for container artifacts, Nginx/Compose contracts, and environment overrides. |

---

## 2. Live Container Build, Health & 13-Point E2E Verification Results

Both containers built and started cleanly (`cadvision-backend` and `cadvision-frontend`, both reporting `healthy` in `docker compose ps`):

| # | Verification Check | Observed Result |
| :---: | :--- | :--- |
| 1 | Frontend SPA Root (`GET http://localhost:3000/`) | `200 OK` (`CADVISION AI`) |
| 2 | Backend Swagger Docs (`GET http://localhost:8001/docs`) | `200 OK` (Swagger UI served) |
| 3 | Nginx Proxy `/api/health` (`GET http://localhost:3000/api/health`) | `200 OK` (`status="ok"`, `opencv_version="5.1.0"`, `sample_group_count=2`) |
| 4 | Dataset Listing (`GET http://localhost:3000/api/datasets`) | `200 OK` (`['Main_sample', 'TestCase2']`) |
| 5 | Inspection Catalog (`GET http://localhost:3000/api/inspections`) | `200 OK` (baseline + prior dashboard runs loaded) |
| 6 | Live Upload & Inspection (`POST http://localhost:3000/api/inspections`) | `202 Accepted` → `completed` (`dashboard--run_20261208_203946_381822`) |
| 7 | Pipeline Classification Accuracy (`TestCase2/BG_00.png` upload) | `{'PRESENT': 6, 'ABSENT': 2, 'UNCERTAIN': 0, 'UNOBSERVABLE': 14, 'NOT_IN_MASK': 10}` |
| 8 | Component Explorer Data (`GET .../components`) | `200 OK` (`total_components=32`) |
| 9 | Visual Layers + ROI Crop (`physical`, `cad_reference`, `original_mask`, `aligned_overlay`, `annotated`, `alignment_diagnostic`, `components/30/roi/physical`) | All `7` image endpoints returned `200 OK` |
| 10 | Report Exports (`GET .../csv` & `GET .../pdf`) | `200 OK` (`CSV: 8,588 B`, `PDF: 863,950 B` with `%PDF` header) |
| 11 | Persistence Across Restart (`docker compose restart backend`) | `200 OK` for `dashboard--run_20261208_203946_381822` after restart |
| 12 | Non-Root Runtime User (`docker exec cadvision-backend id`) | `uid=100(appuser) gid=101(appgroup) groups=101(appgroup)` |
| 13 | Read-Only Dataset Protection (`touch /app/AI_sample_CAD/.ro_check`) | Blocked with `Read-only file system` |

> **Integration Bug Found & Fixed During Live Docker Testing:**
> When `OUTPUT_DIR=/app/outputs` (absolute) was combined with default `project_root=Path(".")` (relative), `run_single_dashboard_inspection` failed on `csv_path.relative_to(dirs["root"])`. Added `_rel_to_root()` and `_resolve_stored_path()` in [src/dashboard/data_service.py](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/src/dashboard/data_service.py), rebuilt `cad-real-inspection-system-backend:latest`, and verified the upload + inspection run passed end-to-end.

---

## 3. Automated Test Suites

- **Python Full Test Suite (`.\venv\Scripts\python.exe -m unittest discover -s tests -v`):** **22 / 22 PASSED** (`OK` in `127.670s`) — executed after the final code edit (`test_api`, `test_components`, `test_dashboard`, `test_docker_config`, `test_loader`, `test_pipeline`, `test_regression`).
- **Frontend Production Build (`npm run build` in `frontend/`):** **PASSED** (`tsc -b && vite build`, `9.95s`).
- **Frontend Unit Tests (`npm test` in `frontend/`):** **2/2 PASSED** (`vitest run`, `8.82s`).

---

## 4. Known Environment Notes

- **Host Port `8000` Occupied During Verification:** Host port `8000` was already bound by an unrelated existing Docker container (`yubi-marketmaker-backend`) and local `uvicorn` (`PID 27632`), so the live container stack was started with `BACKEND_PORT=8001` (`http://localhost:8001/docs`), while `cadvision-frontend` remained on `http://localhost:3000` (Nginx still proxies `/api/*` internally to `http://backend:8000` without touching host port `8000`). Stop the other port-8000 processes to bind `cadvision-backend` directly on `8000`.
- **Docker TLS Proxy Note:** Direct `auth.docker.io` TLS metadata fetches hit `x509: certificate signed by unknown authority` on this host (`DOCKER_BUILDKIT=0` succeeded cleanly after the base `python:3.11-slim` image was cached locally).
