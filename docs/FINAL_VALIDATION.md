# CAD-Real Inspection System — Final Validation Report (Milestones 1–4)

> **Validation Scope:** Final hardening and regression verification prior to Problem Statement 2. Existing detection logic and dataset files were preserved unmodified.

---

## 1. Ground-Truth Regression Verification

All ground-truth expectations are enforced automatically in [test_pipeline.py](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/tests/test_pipeline.py) and [test_regression.py](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/tests/test_regression.py):

| Sample Group | Image | Expected & Verified Counts | Specific Component Checks |
| :--- | :--- | :--- | :--- |
| **Main_sample** | `BG_00.png` | `12 PRESENT`, `0 ABSENT`, `2 UNCERTAIN`, `15 UNOBSERVABLE`, `3 NOT_IN_MASK` | Zero false `ABSENT`; `[7]` & `[25]` routed to `UNCERTAIN`. |
| **Main_sample** | `BG_00_TestImage.png` | `10 PRESENT`, `2 ABSENT`, `2 UNCERTAIN`, `15 UNOBSERVABLE`, `3 NOT_IN_MASK` | Top-right `[10] large_washer_1` and `[24] hex nut...021` detected `ABSENT`. |
| **Main_sample** | `BG_00_TestImage2.png` | `11 PRESENT`, `0 ABSENT`, `3 UNCERTAIN`, `15 UNOBSERVABLE`, `3 NOT_IN_MASK` | Shifted/retouched `[10]` & `[24]` are NOT classified as `ABSENT` (`[10]` is `UNCERTAIN`). |
| **Main_sample** | `BG_00_TestImage3.png` | `12 PRESENT`, `0 ABSENT`, `2 UNCERTAIN`, `15 UNOBSERVABLE`, `3 NOT_IN_MASK` | Corrupted top-left `[25]` is NOT classified as `ABSENT` (`[25]` is `UNCERTAIN`). |
| **TestCase2** | `BG_00.png` | `6 PRESENT`, `2 ABSENT`, `0 UNCERTAIN`, `14 UNOBSERVABLE`, `10 NOT_IN_MASK` | Missing `[30] Bolts_M8_2` and `[31] Bolts_M8_1` detected `ABSENT`. |

---

## 2. Classification Consistency & Safety Audit

1. **Complete 32-Component Accounting:** Every sample group accounts for all `32` JSON-mapped `StencilValue` IDs (`1..32`) in its output CSV report.
2. **Unobservable & Zero-Mask Isolation:** `Zero-pixel mapping` components always map to `NOT_IN_MASK`, and `Boundary-only or potentially unobservable region` components always map to `UNOBSERVABLE` — never `ABSENT`.
3. **Failed Alignment Safety:** Verified via both real outputs and a dedicated synthetic failed-alignment test (`test_failed_alignment_never_becomes_absent`): when CAD masks fail to align or fall out-of-frame, all inspectable components become `UNCERTAIN` (`0 ABSENT`).

---

## 3. Output & Cross-Report Consistency Validation

Validated across [outputs/annotated/](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/outputs/annotated/) and [outputs/reports/](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/outputs/reports/):
- **16 annotated PNGs** verified present, non-empty, and matching source dimensions (`4032×3024` for `Main_sample`, `2902×2176` for `TestCase2`):
  - Green contour annotations present across all images (`PRESENT` regions).
  - Red fill + contour annotations present **only** on images with `ABSENT > 0` (`Main_sample_BG_00_TestImage_annotated.png`, `TestCase2_BG_00_annotated.png`).
  - Amber fill + contour annotations present on images with `UNCERTAIN > 0`.
- **8 report files** (`dataset_summary.json`, `evaluation_summary.csv`, `evaluation_summary.md`, and 5 per-image `*_report.csv` files) verified to agree on all `stencil_value` IDs, `component_name` strings, and status counts.

---

## 4. Technical Quality Audit

- **Hardcoded Absolute Paths:** None found in `src/` or `tests/` (`Select-String` verified; all paths resolve relative to `Path.cwd()` / `workspace_root`).
- **Original Dataset Integrity:** All 11 files under `AI_sample_CAD/` remain untouched (original timestamps `07-Dec-26 2:47:01–2:47:02 AM` preserved; mask extraction uses read-only NumPy copies).
- **Error Handling:** `loader.py` raises explicit `FileNotFoundError` / `ValueError` for missing/corrupted files and gracefully handles JSON root-key mismatches; `alignment.py` catches `cv2.error` on ECC non-convergence and enforces numerical sanity gates; `components.py` and `presence.py` guard empty/boundary ROIs.
- **Root-Directory Execution:** Verified `.\venv\Scripts\python.exe -m src.pipeline` and `.\venv\Scripts\python.exe -m unittest discover -s tests -v` execute directly from project root without `PYTHONPATH` overrides.
- **Documentation Preserved:** [PROJECT_ANALYSIS.md](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/docs/PROJECT_ANALYSIS.md), [DATASET_INVENTORY.csv](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/docs/DATASET_INVENTORY.csv), and [IMPLEMENTATION_ROADMAP.md](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/docs/IMPLEMENTATION_ROADMAP.md) remain intact.

---

## 5. Remaining Issues & Limitations

- **Sample Size ($N=2$ physical assemblies):** Accuracy metrics cannot be generalized to arbitrary industrial assemblies or unseen lighting/viewpoint conditions from only `Main_sample` and `TestCase2`.
- **Synthetic Test Variants:** `BG_00_TestImage*.png` are digital edits of `Main_sample/BG_00.png` rather than independent physical captures.
- **Local Perspective Offset (`Main_sample` top-left):** `[7] large_washer_4` and `[25] hex nut...017` stay `UNCERTAIN` on `BG_00.png` due to a ~25–35 px local CAD-to-Real perspective discrepancy (`[25]` also remains `UNCERTAIN` on `BG_00_TestImage3.png`).
- **Shifted Bolt Overlap (`BG_00_TestImage2.png`):** `[10] large_washer_1` is flagged `UNCERTAIN`, whereas `[24]` still overlaps sufficient metallic texture from the shifted bolt to remain `PRESENT` (no false `ABSENT`).
- **Problem Statement 2 Deferred:** 6-DoF pose estimation, orientation residuals, and dimensional tolerance verification are documented architecturally in [PROJECT_ANALYSIS.md](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/docs/PROJECT_ANALYSIS.md) and scheduled for the next phase.

---

## 6. Final Project Folder Tree

```text
CAD-Real-Inspection-System/
├── AI_sample_CAD/
│   ├── TestCase2/
│   │   ├── 0000.json
│   │   ├── BG_00.png
│   │   ├── FG_00.png
│   │   └── Mask_00_00.bmp
│   ├── 0000.json
│   ├── BG_00.png
│   ├── BG_00_TestImage.png
│   ├── BG_00_TestImage2.png
│   ├── BG_00_TestImage3.png
│   ├── FG_00.png
│   └── Mask_00_00.bmp
├── dataset/
│   ├── processed/
│   └── raw/
├── docs/
│   ├── DATASET_INVENTORY.csv
│   ├── FINAL_VALIDATION.md
│   ├── IMPLEMENTATION_ROADMAP.md
│   └── PROJECT_ANALYSIS.md
├── outputs/
│   ├── annotated/
│   │   ├── Main_sample_BG_00_alignment_diagnostic.png
│   │   ├── Main_sample_BG_00_annotated.png
│   │   ├── Main_sample_BG_00_TestImage2_alignment_diagnostic.png
│   │   ├── Main_sample_BG_00_TestImage2_annotated.png
│   │   ├── Main_sample_BG_00_TestImage3_alignment_diagnostic.png
│   │   ├── Main_sample_BG_00_TestImage3_annotated.png
│   │   ├── Main_sample_BG_00_TestImage_alignment_diagnostic.png
│   │   ├── Main_sample_BG_00_TestImage_annotated.png
│   │   ├── Main_sample_cad_components_grid.png
│   │   ├── Main_sample_cad_components_overview.png
│   │   ├── Main_sample_original_mask.png
│   │   ├── TestCase2_BG_00_alignment_diagnostic.png
│   │   ├── TestCase2_BG_00_annotated.png
│   │   ├── TestCase2_cad_components_grid.png
│   │   ├── TestCase2_cad_components_overview.png
│   │   └── TestCase2_original_mask.png
│   └── reports/
│       ├── dataset_summary.json
│       ├── evaluation_summary.csv
│       ├── evaluation_summary.md
│       ├── Main_sample_BG_00_report.csv
│       ├── Main_sample_BG_00_TestImage2_report.csv
│       ├── Main_sample_BG_00_TestImage3_report.csv
│       ├── Main_sample_BG_00_TestImage_report.csv
│       └── TestCase2_BG_00_report.csv
├── src/
│   ├── data/
│   │   ├── __init__.py
│   │   ├── components.py
│   │   └── loader.py
│   ├── inspection/
│   │   ├── __init__.py
│   │   ├── alignment.py
│   │   └── presence.py
│   ├── visualization/
│   │   ├── __init__.py
│   │   └── overlays.py
│   ├── __init__.py
│   └── pipeline.py
├── tests/
│   ├── test_components.py
│   ├── test_loader.py
│   ├── test_pipeline.py
│   └── test_regression.py
├── README.md
└── requirements.txt
```
