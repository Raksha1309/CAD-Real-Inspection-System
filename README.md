# CADVISION AI — CAD-Real Inspection System

## 1. Project Overview

**CADVISION AI** is a full-stack industrial component inspection platform built on top of the **CAD-Real Inspection System** computer vision pipeline. It inspects physical mechanical assemblies by comparing real-world camera photographs against synthetic 3D CAD reference renders, Red-channel stencil segmentation masks, and JSON component mappings.

The platform ships with:
- **Core CV Pipeline (`src/`)** — Milestones 1–4: dataset discovery/validation, stencil mask stratification, edge/gradient/ECC + local ROI alignment, and conservative 5-state presence detection (`PRESENT`, `ABSENT`, `UNCERTAIN`, `UNOBSERVABLE`, `NOT_IN_MASK`).
- **FastAPI Backend (`backend/`)** — REST API with Pydantic schemas, non-blocking background job execution, dynamic overlay/ROI image endpoints, CSV/PNG/PDF exports, and CORS support.
- **React + Vite + TypeScript Frontend (`frontend/`)** — Custom glassmorphism design system with full Light and Dark themes (`localStorage`-persisted), interactive Recharts visualizations, pan/zoom image comparison workspace, searchable Component Explorer, and Reports viewer.

---

## 2. Architecture

```text
┌─────────────────────────────────────────────────────────────────────────┐
│  React + Vite + TypeScript Frontend (frontend/src/)                     │
│  Pages: Overview · New Inspection · Visual Inspection ·                 │
│         Component Explorer · Reports · Settings (Light & Dark Themes)   │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ REST + JSON + Image Streams (/api/*)
┌───────────────────────────────▼─────────────────────────────────────────┐
│  FastAPI Backend Layer (backend/)                                       │
│  backend/main.py · backend/api/routes.py · backend/services/            │
│  Pydantic Schemas · ThreadPoolExecutor Async Jobs · CORS                │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ Invokes without duplicating logic
┌───────────────────────────────▼─────────────────────────────────────────┐
│  Existing CAD-Real Inspection Pipeline (src/)                           │
│  M1: src/data/loader.py        (AI_sample_CAD/ or dataset/raw/...)      │
│  M2: src/data/components.py    (Red-channel stencil stratification)     │
│  M3: src/inspection/alignment.py (Edge/Gradient/ECC + Local ROI)        │
│  M4: src/inspection/presence.py  (5-state detection & cue scoring)      │
│  Viz: src/visualization/overlays.py · src/dashboard/data_service.py     │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Technologies

- **Backend & CV:** Python `3.11`, FastAPI (`0.165.2`), Uvicorn, Pydantic v2, OpenCV (`5.1.0.95`), NumPy, SciPy, Pandas, Pillow, Scikit-image, Matplotlib.
- **Frontend:** React `18`, TypeScript `5.6`, Vite `5.4`, Custom CSS Variables (Glassmorphism Light & Dark themes), Framer Motion, Lucide React, Recharts.
- **Testing:** Python `unittest` (`TestClient` for FastAPI, `AppTest` for legacy Streamlit layer), Vitest + Testing Library (`jsdom`) for React frontend.

---

## 4. Setup Instructions (Windows PowerShell)

Run all commands from the **project root** (`CAD-Real-Inspection-System/`):

### Backend Setup
1. Activate or create the Python 3.11 virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
2. Install Python dependencies:
   ```powershell
   .\venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. Ensure the dataset resides at `AI_sample_CAD/` (preferred) or `dataset/raw/AI_sample_CAD/`. Original dataset files are read-only and never modified.

### Frontend Setup
```powershell
Push-Location frontend
npm install
Pop-Location
```

---

## 5. Exact Commands to Run the Complete Application

Open two PowerShell terminals at the project root (`CAD-Real-Inspection-System/`):

1. **Terminal 1 — Start the FastAPI Backend (`http://127.0.0.1:8000`):**
   ```powershell
   .\venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000
   ```
2. **Terminal 2 — Start the React + Vite Frontend (`http://127.0.0.1:5173`):**
   ```powershell
   Push-Location frontend
   npm run dev -- --host 127.0.0.1 --port 5173
   Pop-Location
   ```
   Open `http://127.0.0.1:5173` in your browser (Vite proxies `/api/*` automatically to `http://127.0.0.1:8000`).

### CLI & Legacy Commands
- **Run CLI pipeline (Milestones 1–4):** `.\venv\Scripts\python.exe -m src.pipeline`
- **Build production frontend bundle:** `Push-Location frontend; npm run build; Pop-Location`
- **Run all Python tests (pipeline, regression, dashboard, FastAPI):**
  ```powershell
  .\venv\Scripts\python.exe -m unittest discover -s tests -v
  ```
- **Run React frontend tests:**
  ```powershell
  Push-Location frontend; npm test; Pop-Location
  ```

---

## 5A. Docker Containerized Setup & Usage (Windows PowerShell)

Run the entire stack (**Nginx + React SPA** on `http://localhost:3000` and **FastAPI + OpenCV pipeline** on `http://localhost:8000`) without installing Python or Node.js locally.

### Architecture Summary
- **`frontend` (`cadvision-frontend`)**: Multi-stage Node 20 build + Nginx Alpine server on container port `80` (host `3000`), serving the SPA with fallback routing and reverse-proxying `/api/*` requests directly to `http://backend:8000` over the internal Docker bridge network (`cadvision-net`).
- **`backend` (`cadvision-backend`)**: Python `3.11-slim` + OpenCV runtime libraries running `uvicorn backend.main:app` as a non-root user (`appuser`) with a `/api/health` Docker health check.
- **Data & Persistence**:
  - `./AI_sample_CAD` is mounted **read-only** (`:ro`) at `/app/AI_sample_CAD` so original dataset files are never modified.
  - Persistent named Docker volumes (`inspection_uploads`, `inspection_runs`) preserve uploaded images and inspection runs across container restarts.

### Windows PowerShell Commands

1. **Ensure Docker Desktop (Linux containers / WSL2) is running**, and ensure no local Uvicorn/Vite server is occupying ports `8000` or `3000`.
2. *(Optional)* Copy `.env.example` to `.env` if you need custom host ports or dataset paths:
   ```powershell
   Copy-Item .env.example .env
   ```
3. **Build and start all containers:**
   ```powershell
   docker compose up --build -d
   ```
4. **Check container status & health:**
   ```powershell
   docker compose ps
   ```
5. **View live container logs:**
   ```powershell
   docker compose logs -f
   ```
6. **Open the application:**
   - Web Dashboard: `http://localhost:3000`
   - FastAPI Swagger Docs: `http://localhost:8000/docs`
   - Health Check: `http://localhost:8000/api/health`
7. **Stop containers (preserves persisted uploads & inspection runs):**
   ```powershell
   docker compose down
   ```
8. **Stop containers AND delete persisted volumes (`WARNING`: permanently deletes `inspection_uploads` and `inspection_runs` volume data):**
   ```powershell
   docker compose down -v
   ```

---

## 6. REST API Documentation

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Backend status, Python/OpenCV versions, dataset availability, limitations notice. |
| `GET` | `/api/datasets` | Lists `Main_sample` & `TestCase2` metadata, resolutions, mappings, and physical images. |
| `GET` | `/api/inspections` | Lists pre-computed pipeline outputs and dashboard-run inspections. |
| `POST` | `/api/inspections` | Starts a background inspection job (`multipart/form-data`: `group_name`, `existing_image_name` or `file`, `async_mode`). Uploads save strictly under `outputs/dashboard/uploads/`. |
| `GET` | `/api/jobs/{job_id}` | Polls live job status (`queued`, `running`, `completed`, `failed`), `progress_pct`, and `stage_message`. |
| `GET` | `/api/inspections/{inspection_id}` | Returns full inspection summary and image URLs. |
| `GET` | `/api/inspections/{inspection_id}/components` | Searchable, filterable (`status`), sortable (`sort_by`, `sort_dir`), paginated component list. |
| `GET` | `/api/inspections/{inspection_id}/components/{sv}/roi/{kind}` | Serves PNG crop (`cad`, `mask`, or `physical`) for a component `StencilValue`. |
| `GET` | `/api/inspections/{inspection_id}/images` | Lists image URLs for physical, CAD reference, overlay, annotated, and diagnostic layers. |
| `GET` | `/api/inspections/{inspection_id}/images/{kind}` | Serves PNG image (`opacity`, `edges`, `download` query parameters supported). |
| `GET` | `/api/reports/{inspection_id}` | Returns separated `absent_items` vs `uncertain_items`, Markdown report, and export links. |
| `GET` | `/api/reports/{inspection_id}/csv` | Downloads component-wise CSV inspection report. |
| `GET` | `/api/reports/{inspection_id}/pdf` | Generates and downloads a multi-page PDF inspection report. |

---

## 7. Screenshots (Dark & Light Themes)

Captured live against the running FastAPI + React full-stack app under `docs/screenshots/`:
- Dark Theme Overview: [docs/screenshots/fullstack_overview_dark.png](docs/screenshots/fullstack_overview_dark.png)
- Light Theme Overview: [docs/screenshots/fullstack_overview_light.png](docs/screenshots/fullstack_overview_light.png)
- Dark Theme Visual Inspection: [docs/screenshots/fullstack_visual_dark.png](docs/screenshots/fullstack_visual_dark.png)
- Light Theme Component Explorer: [docs/screenshots/fullstack_explorer_light.png](docs/screenshots/fullstack_explorer_light.png)
- Dark Theme Reports: [docs/screenshots/fullstack_reports_dark.png](docs/screenshots/fullstack_reports_dark.png)

---

## 8. Existing Inspection Evaluation Results

Results are separated by evaluation category (see [outputs/reports/evaluation_summary.md](outputs/reports/evaluation_summary.md)):

| Sample Group | Image | Evaluation Category | Global Alignment | PRESENT | ABSENT | UNCERTAIN | UNOBSERVABLE | NOT_IN_MASK | Key Findings |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Main_sample** | `BG_00.png` | Baseline physical reference | `identity` | 12 | 0 | 2 | 15 | 3 | Zero false `ABSENT`; top-left `[7]`, `[25]` conservatively `UNCERTAIN` due to local perspective shift. |
| **Main_sample** | `BG_00_TestImage.png` | Digitally modified test variant | `identity` | 10 | 2 | 2 | 15 | 3 | Correctly flags removed top-right `[10] large_washer_1` and `[24] bolt_021` as `ABSENT`. |
| **Main_sample** | `BG_00_TestImage2.png` | Digitally modified test variant | `identity` | 11 | 0 | 3 | 15 | 3 | Shifted/retouched `[10] large_washer_1` flagged `UNCERTAIN`; zero false `ABSENT`. |
| **Main_sample** | `BG_00_TestImage3.png` | Digitally modified test variant | `identity` | 12 | 0 | 2 | 15 | 3 | Corrupted top-left `[25]` remains `UNCERTAIN` (`core_edge_density=0.0006`); zero false `ABSENT`. |
| **TestCase2** | `BG_00.png` | Genuine physical defect | `ecc_euclidean` | 6 | 2 | 0 | 14 | 10 | Correctly detects both physically missing top M8 bolts (`[30] Bolts_M8_2`, `[31] Bolts_M8_1`) as `ABSENT`. |

---

## 9. Limitations & Future Scope

### Limitations
- **Small Dataset ($N=2$ assemblies):** Only two physical assembly viewpoints (`Main_sample` and `TestCase2`) exist; industrial-level or general cross-assembly accuracy cannot be claimed.
- **Digitally Edited Test Variants:** `BG_00_TestImage*.png` share background and lighting with `Main_sample/BG_00.png` and are not independent physical captures.
- **Pre-Rendered CAD Viewpoint Assumption:** Uploaded images must share an approximate viewpoint with a selected CAD reference (`FG_00.png` / `Mask_00_00.bmp`); arbitrary camera angles cannot be calibrated in 6-DoF by the current pipeline.

### Future Scope (Problem Statement 2)
Architectural design in [docs/PROJECT_ANALYSIS.md](docs/PROJECT_ANALYSIS.md) outlines:
1. Camera calibration & 6-DoF CAD-to-Real pose estimation (PnP + RANSAC).
2. Component translation/orientation residuals in physical units ($\text{mm}$, $\text{deg}$).
3. Sub-pixel geometric primitive fitting for dimensional and tolerance verification.
