# CAD-Real Inspection System — Implementation Roadmap

## 1. Development Milestones

| Phase | Milestone | Key Deliverables | Exit Criteria |
| :--- | :--- | :--- | :--- |
| **M0** | **Dataset Analysis & Inventory** *(Current)* | `docs/DATASET_INVENTORY.csv`, `docs/PROJECT_ANALYSIS.md`, `docs/IMPLEMENTATION_ROADMAP.md` | All files verified; mask AA artifacts & TestImage diffs documented; user sign-off received. |
| **M1** | **Data Ingestion & Mask Sanitization (`src/data/`)** | Dataset loader supporting configurable root, robust `0000.json` parser, R-channel BMP reader, and morphological AA artifact filter | Cleanly separates `Inspectable`, `AA-Edge-Only`, and `Zero-Pixel` components across both Main sample and TestCase2 without hardcoding resolutions or keys. |
| **M2** | **Coarse-to-Fine Alignment Module (`src/inspection/alignment.py`)** | Scale-normalizing global edge/ECC aligner + per-component local ROI registration | Recovers synthetic shifts and aligns `TestCase2` bolts/holes within ≤3 px residual error on verified parts. |
| **M3** | **PS1 Presence Detection & 3-State Classifier (`src/inspection/presence.py`)** | Appearance-invariant feature extractor (gradient orientation, local contrast, hole/fastener detector) + `Present` / `Absent` / `Uncertain` decision engine | Correctly flags missing bolts (`BG_00_TestImage.png`, `TestCase2`), avoids false `Absent` on baseline `BG_00.png`, and routes tampered/ambiguous cases (`TestImage2/3`, dim interior parts) to `Uncertain` or calibrated status. |
| **M4** | **Visualization & Reporting (`src/visualization/`)** | Annotated overlays (Green=`Present`, Red=`Absent`, Amber=`Uncertain`) + CSV/JSON/Markdown component reports in `outputs/` | Reproducible CLI/pipeline producing annotated PNGs and 32-row audit reports for every test image. |
| **M5** | **Validation & Robustness Testing (`tests/`)** | Unit tests (mask parser, AA filter, JSON key fallback) + synthetic perturbation suite (brightness, shadow, shift, scale) | All unit tests pass; documented precision/recall/uncertain metrics on baseline and perturbed datasets. |
| **M6** | **PS2 Architectural Prototype (Future)** | Design doc + prototype geometry fitter (sub-pixel ellipse/hex/edge fit & pixel-to-mm calibration) | Verified architecture ready for camera-calibrated 2D/3D dimensional and pose tolerance checks. |

---

## 2. Proposed Algorithms (Python 3.11 + OpenCV / NumPy / SciPy / Scikit-image)

### 2.1 Mask Sanitization & Visibility Filtering
1. Read `Mask_00_00.bmp` and extract channel `0` (Red in RGB / channel `2` in OpenCV BGR).
2. For every entry `(Name, StencilValue)` in `0000.json`:
   - Compute `raw_area = sum(mask == sv)`.
   - Apply `3×3` morphological erosion (`cv2.erode`) to count `interior_area` and run `cv2.connectedComponentsWithStats`.
   - Retain only connected components with `interior_area > 0` and `cc_area >= min_cc_area` (excluding 1-px anti-aliasing ribbons).
   - Tag `raw_area == 0` as `NOT_VISIBLE_ZERO_MASK` and `raw_area > 0, interior_area == 0` as `NOT_VISIBLE_AA_ONLY`.

### 2.2 Cross-Domain Alignment (CAD → Physical)
1. **Resolution Normalization:** If `BG` and `FG`/`Mask` resolutions differ, resize CAD/Mask proportionally or estimate scale via foreground bounding-box / silhouette ratio.
2. **Global Coarse Alignment:** Compute Sobel gradient magnitudes on `FG` (masked by assembly silhouette) and `BG`. Run multi-scale `cv2.findTransformECC` (Euclidean/Affine) initialized at identity, accepting the warp only if correlation improves over identity (`cc_warped > cc_identity`).
3. **Local Per-Component Refinement:** Around each inspectable component's bounding box (expanded by ±30–40 px margin), perform normalized gradient cross-correlation (`cv2.matchTemplate` with `TM_CCOEFF_NORMED` on unit-normalized gradient vectors or blurred Canny edges) to find the optimal local displacement $(\delta x, \delta y)$ and peak sharpness.

### 2.3 Multi-Cue Component Presence Scoring
For each inspectable component $c$ with mask $M_c$ and dilated parent-ring mask $M_{\text{ring}}$ (pixels on the surrounding parent surface, e.g., `box` or `Side cover-1`, excluding other fasteners):
1. **Gradient Orientation Cosine Similarity ($S_{\text{grad}}$):**
   - Compare gradient direction field $(\nabla_x, \nabla_y)$ of `FG_00` inside $M_c$ against aligned `BG_00` inside $M_c$:
     $$S_{\text{grad}} = \frac{\sum_{p \in M_c} |\nabla I_{\text{FG}}(p) \cdot \nabla I_{\text{BG}}(p)|}{\sum_{p \in M_c} \|\nabla I_{\text{FG}}(p)\| \|\nabla I_{\text{BG}}(p)\| + \epsilon}$$
   - Orientation magnitude-absolute dot product handles polarity flips between dark CAD renders and bright metallic surfaces.
2. **Edge Chamfer / Recall Score ($S_{\text{edge}}$):**
   - Fraction of CAD component contour pixels (Canny/mask boundary) within $r$ pixels (e.g. $r = 4\text{ px}$) of a physical Canny edge in `BG_00`, computed via `cv2.distanceTransform`.
3. **Foreground-vs-Parent Appearance Contrast ($S_{\text{contrast}}$):**
   - Measure local intensity / Lab-color / LBP-texture divergence (e.g., Earth Mover's / histogram Bhattacharyya distance and interior variance ratio) between $M_c$ and surrounding parent surface $M_{\text{ring}}$.
   - Flat painted surface (`BG_00_TestImage.png` missing bolt) exhibits $S_{\text{contrast}} \approx 0$ and low $S_{\text{edge}}$.
4. **Empty-Hole Signature Detector ($S_{\text{hole}}$):**
   - For fastener/washer ROIs, evaluate whether the interior shows a smooth, darkened, circular recessed cavity (low interior edge density + high circular boundary gradient pointing inward, as in `TestCase2` missing top bolts). High $S_{\text{hole}}$ provides **positive evidence of absence** rather than mere match failure.
5. **Decision Logic (`Present` / `Absent` / `Uncertain`):**
   - **Quality / Visibility Gate:** If `interior_area < min_inspect_area` (e.g., tiny edge sliver) or severe shadow/edge-clipping occurs, route borderline cases to `Uncertain`.
   - **`Present`:** $S_{\text{edge}} \ge \tau_{\text{edge,high}}$ and $S_{\text{grad}} \ge \tau_{\text{grad,high}}$ and $S_{\text{contrast}} \ge \tau_{\text{c,min}}$ and $S_{\text{hole}} < \tau_{\text{hole}}$.
   - **`Absent`:** Strong parent alignment AND either ($S_{\text{hole}} \ge \tau_{\text{hole}}$) OR ($S_{\text{edge}} < \tau_{\text{edge,low}}$ AND $S_{\text{contrast}} < \tau_{\text{c,low}}$ — consistent with bare parent plate).
   - **`Uncertain`:** All intermediate, partially occluded, shifted (`TestImage2`), or surface-corrupted (`TestImage3`) cases where neither `Present` nor `Absent` criteria hold with high confidence.

---

## 3. Evaluation Methodology

### 3.1 Ground-Truth Definition on Current Samples
Because `BG_00_TestImage*.png` and `TestCase2/BG_00.png` have verifiable physical states:
- **Main sample `BG_00.png`:** All 14 inspectable components are physically **Present**.
- **Main sample `BG_00_TestImage.png`:** 12 inspectable components **Present**; `[24] hex nut...021` & `[10] large_washer_1` **Absent**.
- **Main sample `BG_00_TestImage2.png`:** Top-right fastener/washer altered/displaced → evaluated for **Uncertain** (or displacement warning) vs false `Absent`.
- **Main sample `BG_00_TestImage3.png`:** Top-left bolt head `[25]` surface-corrupted → evaluated for **Uncertain** (or degraded-present) without misclassifying as `Absent`.
- **TestCase2 `BG_00.png`:** 6 inspectable components **Present** (`Box`, `Side cover-1`, `Bolts_M8_3`, `Bolts_M8_4`, `Bolts_M10_1`, `Bolts_M10_5`); 2 inspectable components **Absent** (`Bolts_M8_1`, `Bolts_M8_2`).
- **Zero-mask & AA-only components (18 in Main sample, 24 in TestCase2):** Must strictly remain **`Not Visible in View`**, never counted as `Absent`.

### 3.2 Metrics
- **3-Class Component Confusion Matrix:** `Present`, `Absent`, `Uncertain` (plus `Not Visible` isolation check).
- **Presence Precision / Recall / F1** and **Absence Precision / Recall** (zero false `Absent` on `BG_00.png` is critical in industrial QA).
- **Abstention (`Uncertain`) Rate & Risk-Coverage Curve:** Verify that ambiguous/tampered inputs (`TestImage2/3`, low-contrast inner nuts) fall into `Uncertain` rather than wrong confident errors.
- **Synthetic Robustness Stress Tests:** Evaluate stability under controlled brightness/gamma shifts (±30%), Gaussian noise, synthetic occlusion (10–40%), spatial translation (±25 px), and resolution scaling (0.5×–1.5×).

---

## 4. Expected Outputs

1. **Annotated Inspection Images (`outputs/annotated/`):**
   - `<image_name>_annotated.png`: Real image overlaid with:
     - **Green** mask contours + labels for `Present` components.
     - **Red** mask contours + labels for confirmed `Absent` components.
     - **Yellow/Amber** dashed/solid contours + labels for `Uncertain` components.
     - Legend box + summary counts in corner.
   - `<image_name>_alignment_debug.png`: Diagnostic visualization showing CAD edges projected onto the real image before/after registration.
2. **Component-Wise Inspection Reports (`outputs/reports/`):**
   - `<image_name>_report.csv` and `<image_name>_report.json`: One row per JSON-mapped component (all 32 entries) with `StencilValue`, `ComponentName`, `VisibilityStatus` (`Inspectable` / `AA_Edge_Only` / `Zero_Mask`), `RawPixels`, `InteriorPixels`, `AlignmentOffset(dx, dy)`, `EdgeScore`, `GradScore`, `ContrastScore`, `HoleScore`, `Confidence`, and `FinalClassification` (`Present` / `Absent` / `Uncertain` / `Not Visible`).
   - `<image_name>_summary.md`: Human-readable inspection summary highlighting missing and uncertain parts for operator review.
