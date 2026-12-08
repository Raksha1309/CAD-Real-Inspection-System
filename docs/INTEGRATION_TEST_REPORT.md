# CADVISION AI — Full-Stack Integration & Functionality Audit Report

**Audit Date:** 2026-12-09  
**Scope:** End-to-end verification of React + Vite + TypeScript frontend (`frontend/`), FastAPI REST backend (`backend/`), and existing CAD-Real Inspection System pipeline (`src/`).  
**Pipeline & Dataset Integrity:** Zero changes made to `src/` inspection algorithms or `AI_sample_CAD/` original files (all 11 dataset files verified untouched at timestamps `07-Dec-26 2:47:01–2:47:02 AM`).

---

## 1. Executive Summary

| Audit Area | Checks Run | Passed | Failed | Notes |
| :--- | :---: | :---: | :---: | :--- |
| Live FastAPI + Vite Proxy Integration (`127.0.0.1:5173` → `127.0.0.1:8000`) | 21 | **21** | 0 | Verified direct + proxied `/api/*`, async & upload jobs, images, ROIs, CSV, PDF, and 400/404 handling. |
| Python Unit, Pipeline, Regression, Dashboard & API Tests | 19 | **19** | 0 | Executed via `.\venv\Scripts\python.exe -m unittest discover -s tests -v` (109.663s). |
| Frontend Vitest + Testing Library Suite | 2 | **2** | 0 | Executed via `npm test` in `frontend/` (5.54s). |
| Frontend TypeScript + Vite Production Build | 1 | **1** | 0 | Executed via `npm run build` (`tsc -b && vite build`, 6.17s). |
| Live Headless Edge Page & Theme Renders | 6 pages + Light/Dark | **All verified** | 0 | Visually inspected all 6 pages across Light and Dark themes. |

---

## 2. Checklist Verification (Items 1–12)

1. **Backend API starts successfully:** Verified FastAPI (`uvicorn backend.main:app --port 8000`) serving `/api/health` (`status: "ok"`, `HTTP 200`).
2. **Frontend connects to the correct backend URL:** Verified `frontend/vite.config.ts` proxies `/api/*` to `http://127.0.0.1:8000`; `GET http://127.0.0.1:5173/api/health` returned exact parity with direct backend `GET http://127.0.0.1:8000/api/health`.
3. **All six dashboard pages load:** Verified `Overview`, `New Inspection`, `Visual Inspection`, `Component Explorer`, `Reports`, and `Settings` in both Vitest navigation tests and live Microsoft Edge renders.
4. **Dataset listing uses actual project data:** `GET /api/datasets` returns `AI_sample_CAD` (`Main_sample` at `4032x3024` with 32 mappings & 4 physical images; `TestCase2` at `2902x2176` with 32 mappings & 1 physical image).
5. **Inspection execution invokes the existing Python pipeline:** Verified both async (`POST /api/inspections` + polling `GET /api/jobs/{job_id}`) and sync upload execution invoke `extract_components` → `align_cad_to_physical` → `inspect_component_presence` → `save_alignment_diagnostic` / `save_annotated_inspection_image`.
6. **Inspection results match existing pipeline outputs:** Live execution on `TestCase2/BG_00.png` produced `{'PRESENT': 6, 'ABSENT': 2, 'UNCERTAIN': 0, 'UNOBSERVABLE': 14, 'NOT_IN_MASK': 10}`, matching `outputs/reports/TestCase2_BG_00_report.csv` identically.
7. **Component Explorer uses actual component records:** `GET /api/inspections/{id}/components` returns all 32 mapped `ComponentInspectionRecord` rows with real measured cues (`confidence`, `roi_intensity_std`, `boundary_edge_recall`, `empty_hole_score`, `reason`) and ROI crop URLs.
8. **Original, CAD, overlay and annotated images load correctly:** Verified `HTTP 200` (`image/png` / `image/*`) for `physical_url` (`5,790,228 B`), `cad_reference_url` (`1,999,470 B`), `original_mask_url` (`256,875 B`), `aligned_overlay_url` (`4,993,140 B`), `annotated_url` (`4,443,512 B`), `alignment_diagnostic_url` (`1,677,676 B`), and `components/30/roi/physical` (`30,953 B`).
9. **CSV, Markdown and image downloads work:** Verified `GET /api/reports/{id}` returns `evaluation_summary.md` content and separated `absent_items` / `uncertain_items`; `/csv` (`8,205 B`), `/pdf` (`875,161 B`, valid `%PDF` header), and `annotated?download=1` all return `HTTP 200` with `Content-Disposition: attachment`.
10. **Light and dark themes work across every page and persist after refresh:** Verified `[data-theme="dark"]` / `[data-theme="light"]` CSS variable tokens, `localStorage` (`cadvision-theme`), and fixed an integration edge case in `frontend/src/context/ThemeContext.tsx` where a `?theme=` URL query parameter could override a user's manual toggle after refresh.
11. **Invalid uploads and missing files produce understandable errors:** Verified `.txt` extension upload returns `HTTP 400` (`Unsupported upload format '.txt'. Allowed: .bmp, .jpeg, .jpg, .png`), corrupt `.png` returns `HTTP 400` (`Uploaded file is not a valid image...`), and missing inspection ID returns `HTTP 404` (`Inspection '...' not found.`).
12. **No uploaded file overwrites the original dataset:** Verified live multipart upload (`audit_upload_test.png`) saved strictly under `outputs/dashboard/uploads/` and run outputs under `outputs/dashboard/runs/`, while `AI_sample_CAD/` remained unmodified.

---

## 3. Automated Test Suites Executed

### A. Python Full Suite (`.\venv\Scripts\python.exe -m unittest discover -s tests -v`) — **19/19 PASSED (`OK` in 109.663s)**
- `tests/test_loader.py` (4 tests) — Data path priority & metadata validation
- `tests/test_components.py` (2 tests) — Read-only Red-channel mask extraction & stratification
- `tests/test_pipeline.py` (1 test) — End-to-end M1–M4 ground-truth regression
- `tests/test_regression.py` (3 tests) — Output existence, cross-report consistency, failed-alignment safety
- `tests/test_dashboard.py` (6 tests) — Dashboard data service, filtering, PDF export, upload isolation, Streamlit 6-page `AppTest`
- `tests/test_api.py` (3 tests) — FastAPI `/api/health`, `/api/datasets`, `/api/inspections`, `/api/components`, `/api/images`, `/api/reports`, `POST /api/inspections`, invalid uploads, 404 handling

### B. Frontend Tests & Production Build (`Push-Location frontend; npm run build; npm test; Pop-Location`)
- `tsc -b && vite build`: **PASSED** (`dist/index.html`, `dist/assets/index-Dyfr9EjN.css`, `dist/assets/index-D9ZcAxXV.js`)
- `vitest run`: **2/2 PASSED** (`shows loading state, handles backend errors with retry, and navigates all 6 pages`, `persists light and dark theme across localStorage and pages`)

---

## 4. Visual Integration Evidence (Live UI & Pipeline Renders)

### A. Full-Stack UI Verification (Dark, Light & Mobile Themes)

<table>
  <tr>
    <td width="50%" align="center">
      <img src="screenshots/fullstack_overview_dark.png" alt="Overview Dashboard Dark Theme" />
      <br /><sub><strong>Overview (Dark Theme)</strong> — Live KPI telemetry, status chart &amp; history table</sub>
    </td>
    <td width="50%" align="center">
      <img src="screenshots/fullstack_overview_light.png" alt="Overview Dashboard Light Theme" />
      <br /><sub><strong>Overview (Light Theme)</strong> — Verified <code>data-theme="light"</code> &amp; persistence across refresh</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="screenshots/fullstack_visual_dark.png" alt="Visual Inspection Page" />
      <br /><sub><strong>Visual Inspection</strong> — Multi-layer Physical / CAD / Overlay / Annotated viewer</sub>
    </td>
    <td width="50%" align="center">
      <img src="screenshots/fullstack_explorer_light.png" alt="Component Explorer Light Theme" />
      <br /><sub><strong>Component Explorer (Light Theme)</strong> — 32 mapped parts, cue scores &amp; ROI crops</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="screenshots/fullstack_reports_dark.png" alt="Reports Page Dark Theme" />
      <br /><sub><strong>Reports &amp; Exports</strong> — Separated Absent vs Uncertain audit &amp; CSV/PDF downloads</sub>
    </td>
    <td width="50%" align="center">
      <img src="screenshots/fullstack_mobile_dark.png" alt="Mobile Responsive Layout" />
      <br /><sub><strong>Responsive Mobile Layout</strong> — Verified drawer navigation &amp; stacked telemetry cards</sub>
    </td>
  </tr>
</table>

### B. Backend Image & Diagnostic Outputs Served via `/api/inspections/{id}/images/{kind}`

<table>
  <tr>
    <td width="33%" align="center">
      <img src="../outputs/annotated/TestCase2_BG_00_annotated.png" alt="TestCase2 Annotated Inspection" />
      <br /><sub><strong>TestCase2 Annotated</strong> — <code>6 PRESENT</code>, <code>2 ABSENT</code> (<code>[30]</code>, <code>[31]</code>)</sub>
    </td>
    <td width="33%" align="center">
      <img src="../outputs/annotated/TestCase2_BG_00_alignment_diagnostic.png" alt="TestCase2 Alignment Diagnostic" />
      <br /><sub><strong>TestCase2 Alignment Diagnostic</strong> — ECC Euclidean edge alignment check</sub>
    </td>
    <td width="33%" align="center">
      <img src="../outputs/annotated/Main_sample_BG_00_TestImage_annotated.png" alt="Main Sample TestImage Annotated" />
      <br /><sub><strong>Main_sample TestImage</strong> — <code>10 PRESENT</code>, <code>2 ABSENT</code> (<code>[10]</code>, <code>[24]</code>)</sub>
    </td>
  </tr>
</table>

---

## 5. Integration Bug Found & Fixed

- **`ThemeContext.tsx` query-parameter refresh edge case:** Previously, if a user opened the app with `?theme=light` in the URL and then manually toggled to Dark Mode, pressing browser refresh kept `?theme=light` in the URL which took precedence over `localStorage`. Added `clearThemeQueryParam()` inside `setTheme` and `toggleTheme` using `window.history.replaceState` so manual theme changes always persist across refreshes.

---

## 6. Known Issues & Limitations

- **System HTTP Proxy Interference for Local Python Clients:** On Windows environments with system proxy variables set, Python `httpx.Client()` defaults (`trust_env=True`) can route `127.0.0.1` through the proxy and receive `400`. Local diagnostic scripts should pass `trust_env=False` (or bypass `127.0.0.1`/`localhost`). Browser requests via `http://127.0.0.1:5173` and FastAPI `TestClient` are unaffected.
- **Dataset Size ($N=2$ physical assemblies):** Only `Main_sample` and `TestCase2` are available (`BG_00_TestImage*.png` are digital edits); industrial-level accuracy cannot be claimed.
- **Viewpoint Assumption:** Uploaded images must roughly match a selected CAD reference (`FG_00.png` / `Mask_00_00.bmp`); arbitrary camera angles require Problem Statement 2 (6-DoF pose estimation).
- **Bundle Size Informational Note:** Vite reports `index-*.js` (`736.30 kB`) above its 500 kB default chunk threshold due to bundled Recharts and Framer Motion.
- **Deprecation Warning in Test Suite:** `fastapi.testclient` emits a `StarletteDeprecationWarning` regarding `httpx` vs `httpx2` during `tests/test_api.py`; all assertions pass cleanly.

---

## 7. Exact Commands to Launch the Complete Application

From the project root (`CAD-Real-Inspection-System/`):

- **Terminal 1 — Start FastAPI Backend (`http://127.0.0.1:8000`):**
  ```powershell
  .\venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000
  ```
- **Terminal 2 — Start React + Vite Frontend (`http://127.0.0.1:5173`):**
  ```powershell
  Push-Location frontend
  npm run dev -- --host 127.0.0.1 --port 5173
  Pop-Location
  ```
- Open **`http://127.0.0.1:5173`** in your browser.
