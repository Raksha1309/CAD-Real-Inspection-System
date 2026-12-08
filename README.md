<div align="center">

# CADVISION AI — CAD-Real Inspection System

**Industrial Mechanical Assembly Inspection Platform**  
*Automated CAD-to-Real alignment, conservative 5-state component presence verification, and a containerized React + FastAPI inspection workspace.*

[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?style=for-the-badge&logo=react&logoColor=111111)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![OpenCV](https://img.shields.io/badge/OpenCV-5.1-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)](https://opencv.org/)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](docker-compose.yml)

<br />

<img src="docs/screenshots/fullstack_overview_dark.png" alt="CADVISION AI Overview Dashboard (Dark Theme)" width="92%" />

<p><em>CADVISION AI Overview — KPI telemetry, presence classification distribution, and inspection history (Dark Theme)</em></p>

</div>

---

## Highlights

| Pillar | What It Delivers |
| :--- | :--- |
| **Computer Vision Pipeline (`src/`)** | Read-only Red-channel stencil extraction, edge/gradient/ECC global alignment + local ROI refinement, and conservative 5-state classification (`PRESENT`, `ABSENT`, `UNCERTAIN`, `UNOBSERVABLE`, `NOT_IN_MASK`) with zero false `ABSENT` on shifted/corrupted parts. |
| **FastAPI Backend (`backend/`)** | Async inspection job orchestration (`ThreadPoolExecutor`), dynamic CAD/mask/overlay/ROI PNG streaming, CSV & multi-page PDF exports, and full environment-variable configurability (`DATASET_DIR`, `OUTPUT_DIR`, `UPLOAD_DIR`, `CORS_ORIGINS`, `PORT`). |
| **React + Vite Dashboard (`frontend/`)** | Six-page glassmorphism SPA (`Overview`, `New Inspection`, `Visual Inspection`, `Component Explorer`, `Reports`, `Settings`) with persistent Dark & Light themes, Recharts analytics, and interactive pan/zoom inspection layers. |
| **Zero-Setup Docker Stack** | Multi-stage React/Nginx frontend + non-root Python 3.11 OpenCV backend orchestrated via `docker-compose.yml`, read-only `:ro` dataset mount, Nginx runtime template proxy, and persistent named volumes. |

---

## Interface & Inspection Showcase

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/fullstack_overview_light.png" alt="Overview Light Theme" />
      <br /><sub><strong>Overview (Light Theme)</strong> — Glassmorphism metrics & comparison charts</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/fullstack_visual_dark.png" alt="Visual Inspection Workspace" />
      <br /><sub><strong>Visual Inspection</strong> — Multi-layer Physical / CAD / Mask / Annotated viewer</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/fullstack_explorer_light.png" alt="Component Explorer" />
      <br /><sub><strong>Component Explorer</strong> — Filter, sort & inspect 32 mapped parts with ROI crops</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/fullstack_reports_dark.png" alt="Inspection Reports" />
      <br /><sub><strong>Reports & Exports</strong> — Separated Absent vs Uncertain audit + CSV/PDF export</sub>
    </td>
  </tr>
</table>

<details>
<summary><strong>Sample Annotated Computer Vision Outputs (Click to expand)</strong></summary>

<br />

<table>
  <tr>
    <td width="50%" align="center">
      <img src="outputs/annotated/TestCase2_BG_00_annotated.png" alt="TestCase2 Annotated Inspection" />
      <br /><sub><strong>TestCase2 (Genuine Physical Defect)</strong> — Both missing M8 bolts (<code>[30]</code>, <code>[31]</code>) flagged in red as <code>ABSENT</code></sub>
    </td>
    <td width="50%" align="center">
      <img src="outputs/annotated/Main_sample_BG_00_TestImage_annotated.png" alt="Main Sample TestImage Annotated" />
      <br /><sub><strong>Main_sample TestImage</strong> — Removed <code>[10] large_washer_1</code> &amp; <code>[24] bolt_021</code> detected as <code>ABSENT</code></sub>
    </td>
  </tr>
</table>

</details>

---

## System Architecture

```mermaid
flowchart LR
    User([Browser Client]) -->|"http://localhost:3000"| Nginx["Nginx 1.27 Alpine<br/>SPA + /api/* Reverse Proxy"]
    Nginx -->|"http://backend:PORT/api/*"| API["FastAPI Backend<br/>backend.main:app"]
    API --> Jobs["ThreadPoolExecutor<br/>Async Job Queue"]
    Jobs --> Pipeline["CV Pipeline (src/)<br/>M1 Loader -> M2 Stencils -> M3 Alignment -> M4 Presence"]
    Pipeline -->|":ro Mount"| Dataset[("AI_sample_CAD/<br/>Read-Only Dataset")]
    Pipeline -->|"Persist"| Volumes[("Named Volumes / outputs/<br/>Uploads & Run Artifacts")]
```

---

## Quick Start

### Option 1 — Docker Compose (Recommended, Zero Local Dependencies)

Run the full containerized application (**Nginx + React UI** on `:3000`, **FastAPI + OpenCV** on `:8000`) from Windows PowerShell:

```powershell
# 1. Start Docker Desktop (Linux containers / WSL2)
# 2. (Optional) Customize ports, proxy timeouts, or paths
Copy-Item .env.example .env

# 3. Build and start containers in the background
docker compose up --build -d

# 4. Verify container health
docker compose ps
```

| Service / Resource | URL |
| :--- | :--- |
| **CADVISION AI Web App** | `http://localhost:3000` |
| **FastAPI Swagger Docs** | `http://localhost:8000/docs` |
| **Health Endpoint** | `http://localhost:8000/api/health` |

<details>
<summary><strong>Docker Management & Troubleshooting Commands</strong></summary>

```powershell
# Stream live logs
docker compose logs -f

# Stop stack while preserving uploaded images & inspection history volumes
docker compose down

# WARNING: Permanently deletes inspection_uploads and inspection_runs Docker volumes
docker compose down -v
```

> **Port `8000` Already Allocated?**  
> Set `BACKEND_PORT=8001` in `.env` (or `$env:BACKEND_PORT="8001"` in PowerShell) before `docker compose up --build -d`. The frontend at `http://localhost:3000` continues proxying `/api/*` internally over the Docker bridge network without changes.

</details>

---

### Option 2 — Local Development (Windows PowerShell)

<details>
<summary><strong>Manual Python 3.11 + Node.js 20 Setup & Commands</strong></summary>

#### 1. Backend Setup
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

#### 2. Frontend Setup
```powershell
Push-Location frontend
npm install
Pop-Location
```

#### 3. Run Both Servers (Two Terminals from Project Root)
```powershell
# Terminal 1 — FastAPI Backend (http://127.0.0.1:8000)
.\venv\Scripts\uvicorn.exe backend.main:app --reload --port 8000
```
```powershell
# Terminal 2 — React + Vite Frontend (http://127.0.0.1:5173)
Push-Location frontend
npm run dev -- --host 127.0.0.1 --port 5173
Pop-Location
```

#### 4. CLI Pipeline & Automated Tests
```powershell
# Run Milestones 1–4 CLI pipeline
.\venv\Scripts\python.exe -m src.pipeline

# Run all Python tests (unit, regression, dashboard, FastAPI, Docker config)
.\venv\Scripts\python.exe -m unittest discover -s tests -v

# Build production frontend & run Vitest suite
Push-Location frontend
npm run build
npm test
Pop-Location
```

</details>

---

## Dynamic Environment Configuration

All runtime URLs, ports, proxy limits, and storage directories are configurable via `.env` (see [.env.example](.env.example)):

| Variable | Default | Description |
| :--- | :--- | :--- |
| `FRONTEND_PORT` | `3000` | Host port exposed by Nginx SPA container |
| `BACKEND_PORT` | `8000` | Host port exposed by FastAPI container |
| `BACKEND_INTERNAL_PORT` | `8000` | Port Uvicorn binds inside the backend container |
| `BACKEND_INTERNAL_URL` | `http://backend:8000` | Upstream URL rendered into Nginx `/api/` proxy template |
| `NGINX_CLIENT_MAX_BODY_SIZE` | `64m` | Max upload payload size for high-res mechanical images |
| `NGINX_PROXY_TIMEOUT` | `300s` | Proxy send/read timeout for heavy CV & PDF operations |
| `DATASET_HOST_PATH` | `./AI_sample_CAD` | Host directory mounted read-only (`:ro`) into backend |
| `DATASET_DIR` / `OUTPUT_DIR` / `UPLOAD_DIR` | `/app/...` | Override paths inside backend container |
| `CORS_ORIGINS` | `http://localhost:3000,...` | Comma-separated allowed browser origins |

---

## Inspection Evaluation Results

Results are strictly separated by evaluation category (full breakdown in [outputs/reports/evaluation_summary.md](outputs/reports/evaluation_summary.md)):

| Sample Group | Image | Category | Alignment | `PRESENT` | `ABSENT` | `UNCERTAIN` | `UNOBSERVABLE` | `NOT_IN_MASK` | Key Findings |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Main_sample** | `BG_00.png` | Baseline physical | `identity` | **12** | **0** | 2 | 15 | 3 | Zero false `ABSENT`; top-left `[7]`, `[25]` conservatively `UNCERTAIN` due to local perspective shift. |
| **Main_sample** | `BG_00_TestImage.png` | Digital edit | `identity` | **10** | **2** | 2 | 15 | 3 | Flags removed `[10] large_washer_1` and `[24] bolt_021` as `ABSENT`. |
| **Main_sample** | `BG_00_TestImage2.png` | Digital edit | `identity` | **11** | **0** | 3 | 15 | 3 | Shifted `[10] large_washer_1` flagged `UNCERTAIN`; zero false `ABSENT`. |
| **Main_sample** | `BG_00_TestImage3.png` | Digital edit | `identity` | **12** | **0** | 2 | 15 | 3 | Corrupted `[25]` stays `UNCERTAIN` (`core_edge_density=0.0006`); zero false `ABSENT`. |
| **TestCase2** | `BG_00.png` | **Genuine physical defect** | `ecc_euclidean` | **6** | **2** | 0 | 14 | 10 | Correctly detects both physically missing M8 bolts (`[30] Bolts_M8_2`, `[31] Bolts_M8_1`) as `ABSENT`. |

---

<details>
<summary><strong>REST API Endpoints & Repository Structure</strong></summary>

### REST API Reference (`backend/api/routes.py`)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health, OpenCV/Python versions, dataset status, limitations notice |
| `GET` | `/api/datasets` | Sample groups (`Main_sample`, `TestCase2`), image resolutions & component mappings |
| `GET` | `/api/inspections` | Pre-computed baseline outputs and dashboard-executed runs |
| `POST` | `/api/inspections` | Run inspection on dataset asset or multipart upload (`outputs/dashboard/uploads/`) |
| `GET` | `/api/jobs/{job_id}` | Poll async job status, `progress_pct`, and stage message |
| `GET` | `/api/inspections/{id}` | Summary counts, alignment metrics, and image layer URLs |
| `GET` | `/api/inspections/{id}/components` | Filterable, sortable, paginated component inspection records |
| `GET` | `/api/inspections/{id}/components/{sv}/roi/{kind}` | PNG crop (`cad`, `mask`, or `physical`) for a `StencilValue` |
| `GET` | `/api/inspections/{id}/images/{kind}` | Stream or download `physical`, `cad_reference`, `original_mask`, `aligned_overlay`, `annotated`, or `alignment_diagnostic` |
| `GET` | `/api/reports/{id}` · `/csv` · `/pdf` | Audit JSON, component CSV download, and multi-page PDF export |

### Repository Layout

```text
CAD-Real-Inspection-System/
├── backend/                 # FastAPI app, schemas, async service & Dockerfile
├── frontend/                # React 18 + TypeScript + Vite SPA, Vitest & Nginx Dockerfile
├── src/                     # M1–M4 CV pipeline (loader, stencils, alignment, presence, viz)
├── tests/                   # Unit, pipeline, regression, FastAPI & Docker config tests
├── AI_sample_CAD/           # Read-only reference CAD, stencil masks & physical captures
├── outputs/                 # Annotated inspection PNGs, CSV/Markdown/JSON reports
├── docs/                    # Architecture, integration & Docker validation reports
├── docker-compose.yml       # Full-stack container orchestration
└── .env.example             # Parameterized environment template
```

</details>

---

## Limitations & Future Scope

### Current Limitations
- **Small Sample Size ($N=2$ physical assemblies):** Only `Main_sample` and `TestCase2` are available; industrial-scale or cross-assembly generalization cannot be claimed.
- **Digitally Edited Variants:** `BG_00_TestImage*.png` share lighting and background with `Main_sample/BG_00.png` rather than representing independent physical captures.
- **Viewpoint Assumption:** Uploaded assembly images must share an approximate viewpoint with a pre-rendered CAD reference (`FG_00.png` / `Mask_00_00.bmp`).

### Problem Statement 2 Roadmap ([docs/PROJECT_ANALYSIS.md](docs/PROJECT_ANALYSIS.md))
1. **6-DoF CAD-to-Real Pose Estimation** via camera calibration and PnP + RANSAC.
2. **Physical Translation & Orientation Residuals** reported in $\text{mm}$ and $\text{deg}$.
3. **Sub-Pixel Geometric Primitive Fitting** for dimensional and tolerance verification.

---

<div align="center">
  <sub>Verified across <a href="docs/INTEGRATION_TEST_REPORT.md">Integration Test Report</a> · <a href="docs/DOCKER_VALIDATION_REPORT.md">Docker Validation Report</a> · <a href="docs/FINAL_VALIDATION.md">Pipeline Final Validation</a></sub>
</div>
