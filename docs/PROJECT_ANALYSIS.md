# CAD-Real Inspection System — Dataset & Project Analysis

> **Scope:** Exploratory dataset analysis only (no detection algorithm implementation or model training performed; original dataset unmodified).  
> **Runtime Environment Verified:** Python `3.11.0` (`venv/`) with `opencv-python==5.1.0.95`, `numpy==2.4.6`, `pandas==3.1.2`, `matplotlib==3.11.2`, `pillow==13.0.0`, `scikit-image==0.26.0`, `scipy==1.17.1`.

---

## 1. Dataset Structure & Path Verification

### 1.1 Workspace Location Discrepancy
The project specification references `dataset/raw/AI_sample_CAD/`. Upon inspection of the workspace:
- `dataset/raw/` exists and is **currently empty** (`Test-Path dataset/raw/AI_sample_CAD` → `False`).
- The actual dataset directory resides at the workspace root: **`AI_sample_CAD/`** (`Test-Path AI_sample_CAD` → `True`), with `AI_sample_CAD/TestCase2/` inside it.
- Both `dataset/processed/`, `outputs/annotated/`, `outputs/reports/`, `src/`, `tests/`, and `docs/` were empty prior to creating these documentation deliverables.

> **Recommendation:** Future data loaders should accept a configurable dataset root (defaulting or symlinking/copying to `dataset/raw/AI_sample_CAD/` only if explicitly approved, keeping `AI_sample_CAD/` unmodified).

### 1.2 File Inventory & Role Relationships
All 11 expected files across both sample groups are present and readable (full tabular metadata in [DATASET_INVENTORY.csv](file:///c:/Users/RAKSHA/OneDrive/Desktop/CAD-Real-Inspection-System/docs/DATASET_INVENTORY.csv)):

| Sample Group | File | Role in Pipeline |
| :--- | :--- | :--- |
| **Main sample** | `BG_00.png` | Baseline real-world physical assembly photograph (front/top-angled view, resting on a book over a patterned cloth). All 5 front fasteners + washers are physically present. |
| **Main sample** | `BG_00_TestImage.png` | Edited physical test variant: top-right bolt & washer (`StencilValue` 24 & 10) digitally painted out to simulate **missing components**. |
| **Main sample** | `BG_00_TestImage2.png` | Edited physical test variant: top-right bolt & washer altered/re-positioned with surrounding grey retouching (also contains 304 pixels with `alpha < 255`). |
| **Main sample** | `BG_00_TestImage3.png` | Edited physical test variant: top-left bolt head (`StencilValue` 25) surface texture overwritten with a grey scribbled pattern to simulate **surface defect / occlusion**. |
| **Main sample** | `FG_00.png` | Synthetic 3D CAD reference render on a pure black `(0, 0, 0)` background, rendered from the approximate camera pose of `BG_00.png`. |
| **Main sample** | `Mask_00_00.bmp` | CAD component segmentation mask rendered from the **same camera pose** as `FG_00.png`, encoding `StencilValue` IDs in the **Red (R) channel** (`G=0`, `B=0`). |
| **Main sample** | `0000.json` | Maps 32 CAD component names to integer `StencilValue` IDs (`1..32`) under root key `"Mask_00_00.bmp"`. |
| **TestCase2** | `BG_00.png` | Real-world physical assembly photograph (side-elevation view resting on a patterned cushion). **Genuine missing-component case:** the top two M8 bolts on the side cover are physically absent (empty circular through-holes), while the bottom two M8 bolts and two left-edge M10 bolts are present. |
| **TestCase2** | `FG_00.png` | Synthetic 3D CAD reference render (teal box, magenta side cover, yellow/gold bolts) on a pure black `(0, 0, 0)` background. All 4 side-cover bolts are present in CAD. |
| **TestCase2** | `Mask_00_00.bmp` | CAD component segmentation mask matching `TestCase2/FG_00.png`, encoding `StencilValue` IDs in the **R channel** (`G=0`, `B=0`). |
| **TestCase2** | `0000.json` | Maps 32 CAD component names to integer `StencilValue` IDs (`1..32`) under root key **`"0000_00.bmp"`** (note filename mismatch vs `Mask_00_00.bmp`). |

### 1.3 Naming Convention Clarification
In a standard AR / synthetic compositing workflow, `BG_00` denotes the **real background camera frame** and `FG_00` denotes the **virtual CAD foreground render**. Consequently:
- **`BG_00*.png`** = Real-world / physical inspection images (not blank backgrounds).
- **`FG_00.png`** = CAD reference appearance render (not a real foreground crop).
- **`Mask_00_00.bmp`** = CAD ground-truth stencil segmentation corresponding to `FG_00.png`.

### 1.4 Dataset Visual Comparison (Physical vs. CAD Reference vs. Stencil Mask)

<table>
  <tr>
    <th align="center">Sample Group</th>
    <th align="center">Physical Capture (<code>BG_00.png</code>)</th>
    <th align="center">CAD Reference (<code>FG_00.png</code>)</th>
    <th align="center">Stencil Mask (<code>R-Channel</code>)</th>
  </tr>
  <tr>
    <td align="center"><strong>Main_sample</strong><br /><code>4032 &times; 3024</code></td>
    <td align="center"><img src="../AI_sample_CAD/BG_00.png" alt="Main sample physical capture" /></td>
    <td align="center"><img src="../AI_sample_CAD/FG_00.png" alt="Main sample CAD render" /></td>
    <td align="center"><img src="../outputs/annotated/Main_sample_original_mask.png" alt="Main sample original stencil mask" /></td>
  </tr>
  <tr>
    <td align="center"><strong>TestCase2</strong><br /><code>2902 &times; 2176</code></td>
    <td align="center"><img src="../AI_sample_CAD/TestCase2/BG_00.png" alt="TestCase2 physical defect capture" /></td>
    <td align="center"><img src="../AI_sample_CAD/TestCase2/FG_00.png" alt="TestCase2 CAD render" /></td>
    <td align="center"><img src="../outputs/annotated/TestCase2_original_mask.png" alt="TestCase2 original stencil mask" /></td>
  </tr>
</table>

---

## 2. Image Technical Analysis

### 2.1 Dimensions, Formats, Channels, and Data Types
- **Main sample (6 images):**
  - All PNGs (`BG_00.png`, `BG_00_TestImage.png`, `BG_00_TestImage2.png`, `BG_00_TestImage3.png`, `FG_00.png`) are **`4032 × 3024` pixels** (4:3 aspect ratio, 12,192,768 px), `uint8`, `RGBA` (4 channels).
  - Alpha channel is `255` (fully opaque) across 100% of pixels in `BG_00.png`, `BG_00_TestImage.png`, `BG_00_TestImage3.png`, and **`FG_00.png`** (meaning `FG_00.png` uses `(0, 0, 0, 255)` black background rather than alpha transparency).
  - **`BG_00_TestImage2.png`** has `304` pixels (`< 0.003%`) with `alpha < 255` (`min=0`) around the edited top-right fastener region—an artifact of raster compositing.
  - `Mask_00_00.bmp` is `4032 × 3024`, stored on disk as **32-bpp uncompressed BMP** (`48,771,126` bytes = `4032 × 3024 × 4 + 54`-byte DIB header), decoded by both Pillow (`mode=RGB`) and OpenCV (`IMREAD_UNCHANGED`) as `(3024, 4032, 3)` `uint8`.
- **TestCase2 (3 images):**
  - `BG_00.png` and `FG_00.png` are **`2902 × 2176` pixels** (~4:3 aspect ratio, 6,314,752 px), `uint8`, `RGBA` with `alpha = 255` everywhere.
  - `Mask_00_00.bmp` is `2902 × 2176`, stored on disk as **32-bpp uncompressed BMP** (`25,259,062` bytes = `2902 × 2176 × 4 + 54`-byte header), decoded as `(2176, 2902, 3)` `uint8`.
- **Cross-Sample Resolution Difference:** Main sample (`4032 × 3024`) and TestCase2 (`2902 × 2176`) have different resolutions; future real-world captures may not match CAD render resolutions at all and must never hardcode dimensions.

### 2.2 Pixel-Level Diff Verification of Main Sample Test Images
Comparing `BG_00_TestImage*.png` directly against `BG_00.png` (`|ΔRGB| > 10` per pixel):
- **`BG_00_TestImage.png`:** `97,576` changed pixels (`0.800%`, `bbox=(2552, 858, 2976, 1157)`). Overlaps **`[24] hex nut style 1 gradeab_iso-7_BRep_1.021`** (`95.9%` of its mask pixels altered) and **`[10] large_washer_1`** (`93.0%` altered), plus surrounding `box` pixels (`1.3%`). Confirms **complete removal of top-right bolt + washer**.
- **`BG_00_TestImage2.png`:** `142,426` changed pixels (`1.168%`, `bbox=(2551, 792, 3023, 1235)`). Overlaps **`[24]`** (`81.9%`) and **`[10]`** (`89.4%`), where the top-right bolt/washer was shifted/re-pasted upward-right with a grey halo.
- **`BG_00_TestImage3.png`:** `36,254` changed pixels (`0.297%`, `bbox=(1401, 948, 1646, 1164)`). Overlaps **`[25] hex nut style 1 gradeab_iso-7_BRep_1.017`** (`88.0%`) and **`[7] large_washer_4`** (`20.0%`), confirming **surface corruption on the top-left bolt head**.

---

## 3. JSON Mapping Analysis

Both `0000.json` files define **32 component entries** (`NodeId: 0`, unique `StencilValue` `1..32`):

1. **Root Key Inconsistency:**
   - Main sample `0000.json` uses key `"Mask_00_00.bmp"` (matches filename).
   - `TestCase2/0000.json` uses key **`"0000_00.bmp"`**, which does **not** match `Mask_00_00.bmp`. Loaders must gracefully resolve the mapping list (e.g., match mask filename or fall back to the single/first array entry) rather than failing on key mismatch.
2. **Schema & Naming Differences Across Views:**
   - Main sample uses lowercase/underscore names (`side_cover`, `box`, `slanted_plate`, `large_washer_1..5`, `M10_nuts_1..5`, `M8_nuts_1..6`) plus CAD-exported BRep names (`hex nut style 1 gradeab_iso-7_BRep_1.001..028`) for bolt heads/fasteners.
   - `TestCase2` uses capitalized/mixed names (`Side cover 2`, `Side cover-1`, `Large_washer-1..5`, `Small_Washer_1..2`, `Nuts_M10_1..5`, `Bolts_M10_1..5`, `Nuts_M8_1..6`, `Bolts_M8_1..6`, `Box`) with **reassigned `StencilValue` IDs** (e.g., `box` is `2` in Main sample, `Box` is `32` in TestCase2).
   - **Implication:** `StencilValue` IDs are **scene-specific**, not globally fixed class IDs. Component semantic class (bolt vs washer vs plate vs box) must be parsed from `Name` (normalized) or treated generically via CAD-to-Real matching.

---

## 4. Segmentation Mask Analysis

### 4.1 Channel Encoding
- In both `Mask_00_00.bmp` files:
  - **Red (R) channel** holds all stencil values (`0` = background, `1..32` = component IDs).
  - **Green (G) and Blue (B) channels** are identically `0` across 100% of pixels (`12,192,768` px in Main sample; `6,314,752` px in TestCase2).
  - Zero unmapped non-zero pixel values exist in either mask (`unmapped = []`).

### 4.2 Mapped Components with Zero Mask Pixels (Completely Unseen in View)
- **Main sample (3 of 32 mapped components have 0 mask pixels):**
  - `[29] hex nut style 1 gradeab_iso-7_BRep_1.001`
  - `[30] hex nut style 1 gradeab_iso-7_BRep_1.002`
  - `[31] hex nut style 1 gradeab_iso-7_BRep_1.027`
- **TestCase2 (10 of 32 mapped components have 0 mask pixels):**
  - `[1] Side cover 2`, `[3] Large_washer-2`, `[6] Large_washer-5`, `[10] Nuts_M10_5`, `[12] Nuts_M10_3`, `[13] Nuts_M10_2`, `[18] Bolts_M10_2`, `[20] Nuts_M8_6`, `[26] Bolts_M8_6`, `[27] Bolts_M8_5`.

These components are completely occluded by the box/plates or outside the camera frustum in the CAD render. **They must NOT be discarded from the report and must NOT be classified as `Absent`**—they represent *unobservable / zero-mask-region* components (distinct from physically missing parts).

### 4.3 Critical Finding: Anti-Aliasing / Edge-Interpolation Artifacts in Stencil Masks
Morphological `3×3` erosion and connected-component analysis revealed a critical pitfall in both `Mask_00_00.bmp` files:
- Many hidden/rear components (`side_cover`, `slanted_plate`, `small_washer_*`, `M10_nuts_*`, `M8_nuts_1/2/4/5/6` in Main sample; `Large_washer-*`, `Small_Washer_*`, `Nuts_M10_*`, `Bolts_M10_3/4`, `Nuts_M8_*` in TestCase2) appear with non-zero pixel counts (`18` to `4,333` px) scattered as **1-pixel-wide boundary slivers** along edges between major foreground objects (e.g., `(32 + 0) / 2 = 16` → `Bolts_M10_4`; `(32 + 2) / 2 = 17` → `Bolts_M10_3`; `(2 + 0) / 2 = 1` → `side_cover`).
- After a single `3×3` binary erosion, **15 of 29 non-zero labels in Main sample** and **14 of 22 non-zero labels in TestCase2** drop to **`0` interior pixels** (`max_cc <= 40` px, except one 1×181 edge line).
- **Only genuinely visible components survive `3×3` erosion:**
  - **Main sample (14 genuinely visible components):** `[2] box` (2,672,169 px), `[6..10] large_washer_5..1` (12,775–25,535 px), `[16] M8_nuts_3` (6,916 px, inner-right nut), `[22..26] hex nut ...017..021` (20,102–31,493 px, 5 front bolt heads), `[27] hex nut ...003` (3,107 px, left-edge bolt head), `[32] hex nut ...028` (5,565 px, inner-right bolt shaft).
  - **TestCase2 (8 genuinely visible components):** `[32] Box` (1,683,406 px), `[2] Side cover-1` (543,870 px), `[28..31] Bolts_M8_4..1` (11,617–12,333 px; note `[30] Bolts_M8_2` top-left & `[31] Bolts_M8_1` top-right are **physically missing in `BG_00.png`**), `[15] Bolts_M10_5` (4,292 px, lower-left edge), `[19] Bolts_M10_1` (4,752 px, upper-left edge).

> **Design Rule:** Mask sanitization via morphological erosion / minimum interior-area & minimum connected-component thickness filtering is **mandatory** before inspection. Otherwise, the detector would attempt to inspect 1-pixel anti-aliasing artifacts spread across the entire box perimeter as if they were real parts.

<table>
  <tr>
    <td width="50%" align="center">
      <img src="../outputs/annotated/Main_sample_cad_components_overview.png" alt="Main sample CAD components overview" />
      <br /><sub><strong>Main_sample Component Stratification</strong> — Inspectable vs. boundary-only / unobservable stencils</sub>
    </td>
    <td width="50%" align="center">
      <img src="../outputs/annotated/TestCase2_cad_components_overview.png" alt="TestCase2 CAD components overview" />
      <br /><sub><strong>TestCase2 Component Stratification</strong> — 8 inspectable vs. 14 boundary-only / 10 zero-pixel stencils</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="../outputs/annotated/Main_sample_cad_components_grid.png" alt="Main sample component crop grid" />
      <br /><sub><strong>Main_sample Component ROI Grid</strong> — Individual CAD component regions</sub>
    </td>
    <td width="50%" align="center">
      <img src="../outputs/annotated/TestCase2_cad_components_grid.png" alt="TestCase2 component crop grid" />
      <br /><sub><strong>TestCase2 Component ROI Grid</strong> — Individual CAD component regions</sub>
    </td>
  </tr>
</table>

---

## 5. Visual Inspection & Alignment Feasibility

### 5.1 Pre-Registration Between `FG_00.png` and `Mask_00_00.bmp`
- `FG_00.png` non-black silhouette vs `Mask_00_00.bmp` non-zero mask yields **IoU = `0.9781`** (Main sample) and **IoU = `0.9985`** (TestCase2), confirming `FG_00.png` and `Mask_00_00.bmp` are pixel-aligned CAD renders.

### 5.2 Alignment Between CAD (`FG_00`/`Mask_00_00`) and Physical Image (`BG_00`)
- **Current Samples:** `BG_00.png` and `FG_00.png` already share the same image dimensions and an approximately matched camera viewpoint:
  - In **Main sample**, projecting `FG_00.png` Canny edges onto `BG_00.png` shows boundary alignment within ~2–10 px across the front face and bolts (`42.6%` of masked BG edges fall within 5 px of FG edges).
  - In **TestCase2**, `FG_00.png` aligns broadly with `BG_00.png` (`33.9%` within 5 px; ECC Euclidean on gradient magnitude recovers `cc=0.3633`, `dx=+2.56 px`, `dy=+16.23 px`, `rot=-0.44°`), with ~10–25 px residual perspective/vertical offset near the top edge and around the 4 side-cover bolt/hole locations, plus physical weld/edge irregularities on the left edge of the box.
- **Why Naive Global Intensity/Keypoint Matching Fails:**
  - Direct SIFT matching between `FG_00` and `BG_00` produced only `12` good Lowe-ratio matches (`4` RANSAC inliers) on Main sample and `10` matches (`5` inliers) on TestCase2, yielding degenerate homographies.
  - Causes: severe cross-domain appearance gap (dark-blue/magenta/yellow CAD shading vs grey metallic paint), busy patterned backgrounds (`BG_00` cloth/cushion/room) generating >90% of SIFT keypoints (`35,114` vs `418` in FG), and missing bolts altering local features.
- **Alignment Feasibility Conclusion:**
  - **Yes, they can be aligned**, provided alignment uses **geometry/edge/silhouette cues + local ROI refinement** rather than raw intensity SIFT:
    1. **Global Coarse Registration (when viewpoints/resolutions differ):** Rescale/pad to common scale; segment or suppress background clutter around the assembly silhouette; register CAD silhouette/edge contours to physical edge maps via Distance Transform (Chamfer matching) + Hough/box-corner & circular-hole RANSAC (or learned cross-domain matchers if needed later).
    2. **Local Per-Component ROI Refinement:** Even when globally aligned, residual 5–25 px perspective distortion occurs. Searching a local neighborhood (±25–40 px) around each component's projected CAD mask (using normalized gradient cross-correlation, edge Chamfer score, and circular/hexagonal shape cues) prevents false `Absent` verdicts caused by slight misalignment (such as `BG_00_TestImage2.png` or `TestCase2` bolts).

<table>
  <tr>
    <td width="50%" align="center">
      <img src="../outputs/annotated/Main_sample_BG_00_alignment_diagnostic.png" alt="Main sample alignment diagnostic" />
      <br /><sub><strong>Main_sample Alignment Diagnostic</strong> — Identity projection &amp; CAD edge overlay check</sub>
    </td>
    <td width="50%" align="center">
      <img src="../outputs/annotated/TestCase2_BG_00_alignment_diagnostic.png" alt="TestCase2 alignment diagnostic" />
      <br /><sub><strong>TestCase2 Alignment Diagnostic</strong> — ECC Euclidean alignment (<code>dx=+2.56 px</code>, <code>dy=+16.23 px</code>)</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="../outputs/annotated/Main_sample_BG_00_TestImage_annotated.png" alt="Main sample TestImage annotated output" />
      <br /><sub><strong>Main_sample TestImage Output</strong> — Removed <code>[10]</code> &amp; <code>[24]</code> marked <code>ABSENT</code> (Red)</sub>
    </td>
    <td width="50%" align="center">
      <img src="../outputs/annotated/TestCase2_BG_00_annotated.png" alt="TestCase2 annotated output" />
      <br /><sub><strong>TestCase2 Output</strong> — Physically missing M8 bolts (<code>[30]</code>, <code>[31]</code>) marked <code>ABSENT</code> (Red)</sub>
    </td>
  </tr>
</table>

---

## 6. Identified Challenges

1. **Cross-Domain Appearance Gap:** `FG_00.png` uses synthetic dark-blue/magenta/gold colors with diffuse shading; `BG_00.png` is painted grey metal with brushed/stamped bolt heads. Direct RGB/color matching will fail.
2. **Lighting, Specular Reflections & Shadows:** Metallic bolt heads and washers exhibit strong specular highlights and cast drop shadows; interior walls of the box in Main sample (`M8_nuts_3`, `hex nut...028`) sit in deep shadow.
3. **Cluttered Backgrounds:** Patterned bedsheet (Main sample) and floral cushion/room objects (TestCase2) create strong edges visible *through* box slots and along outer box boundaries.
4. **Perspective, Scale & Dimension Mismatches:** Even pre-aligned pairs show 5–25 px local shift; future inputs may have completely different resolutions, focal lengths, or camera viewpoints.
5. **Occlusion & Partial Visibility:** Left-edge bolts (`hex nut...003`, `Bolts_M10_1/5`) and interior fasteners are only partially visible in profile; small fasteners sit partly occluded behind washers or edges.
6. **Stencil Mask Anti-Aliasing Artifacts:** 15/29 (Main) and 14/22 (TestCase2) non-zero mask labels are pure 1-px edge interpolation noise (`0` pixels after `3×3` erosion).
7. **Fabrication & Surface Imperfections:** Rough left-edge weld/paint texture in `TestCase2/BG_00.png` and tampered/corrupted bolt surface in `BG_00_TestImage3.png`.
8. **Ambiguity Between Absence and Matching Failure:** A missing bolt leaves an empty circular hole (`TestCase2`) or flat painted metal (`BG_00_TestImage.png`), whereas a shadowed, occluded, or slightly shifted bolt (`BG_00_TestImage2.png`, `BG_00_TestImage3.png`) must **not** be falsely declared `Absent`.

---

## 7. Proposed Technical Approach

### 7.1 Problem Statement 1 — Component Presence Detection
A **geometry-first, multi-cue verification pipeline** with strict 3-state classification (`Present`, `Absent`, `Uncertain`, plus separate reporting for `Not Visible in CAD View`):

1. **Mask Sanitization & Visibility Stratification:**
   - Load `0000.json` (robust key resolution) and `Mask_00_00.bmp` R-channel.
   - Classify each of the 32 JSON entries before touching the real image:
     - `raw_px == 0` → **`Not Visible (Zero Mask Pixels)`** (retain in report; do not mark `Absent`).
     - `raw_px > 0` but `eroded(3×3) == 0` (or `max_cc_area < min_area_thresh`) → **`Not Visible (Edge/AA Artifact Only)`** (retain in report; distinguish from physical absence).
     - `eroded(3×3) > 0` → **`Inspectable Component`** (14 in Main sample; 8 in TestCase2).
2. **Coarse-to-Fine CAD-to-Real Alignment:**
   - Global coarse alignment (identity check + optional scale/homography via edge Chamfer / ECC on gradient magnitude within assembly ROI).
   - Per-component local alignment search (±30 px translation + small rotation) anchored to parent/neighbor rigid bodies (e.g., `box` / `Side cover-1` local frame).
3. **Multi-Cue Component Verification (Appearance-Invariant):**
   - Instead of raw RGB correlation, compute an evidence vector per inspectable ROI:
     - **Structural Edge / Gradient Alignment:** Cosine similarity of gradient orientations (HOG / Sobel orientation alignment) between `FG_00` component contour and `BG_00` at the aligned ROI.
     - **Local Texture / Contrast vs Parent Surface:** Compare interior ROI intensity variance, radial symmetry / hex-head edge strength, and shadow ring against the surrounding parent surface (`box` or `Side cover-1`).
     - **Hole vs Fastener Discrimination:** Detect empty circular dark/through-hole signatures (high circularity + flat/uniform interior matching background/interior depth, as in `TestCase2` top holes) vs 3D protruding fastener signatures (radial highlight/shadow, stamped head texture, concentric washer ring).
     - **Visibility / Quality Gate:** Check ROI size (`px_area`), occlusion/shadow brightness, and boundary clipping.
4. **Conservative 3-State Decision Logic:**
   - **`Present` (Green):** High structural edge alignment + strong foreground-vs-parent contrast/fastener signature above upper threshold.
   - **`Absent` (Red):** High parent-surface registration confidence AND clear absence evidence (either matches flat parent paint as in `BG_00_TestImage.png`, or detects an empty mounting hole as in `TestCase2`), with low fastener likelihood.
   - **`Uncertain` (Yellow/Amber):** Any ambiguous case—e.g., low registration confidence, heavy shadow/partial profile visibility (`M8_nuts_3`, edge bolts), conflicting cues (e.g., shifted fastener in `BG_00_TestImage2.png` or corrupted head texture in `BG_00_TestImage3.png`), or borderline scores. **Never infer `Absent` solely from a failed match.**
5. **Annotated Visualization & Reporting:**
   - Generate overlay image highlighting `Present` (Green), `Absent` (Red), and `Uncertain` (Yellow/Amber) contours/bounding boxes with component labels.
   - Generate component-wise CSV/JSON/Markdown report covering all 32 JSON entries, explicitly separating `Present`, `Absent`, `Uncertain`, and `Not Visible in View (Zero/AA-Only Mask)`.

### 7.2 Problem Statement 2 — Future Architecture for Position, Orientation & Dimension Verification
To extend from presence detection to **metrological & geometric inspection** (without assuming identical viewpoints/dimensions):

1. **Camera Calibration & 6-DoF Pose Estimation (CAD-to-Real):**
   - Calibrate physical camera intrinsics $K$ (and lens distortion coefficients).
   - Estimate 6-DoF pose $(R, t) \in SE(3)$ of the primary rigid chassis (`Box`) via PnP + RANSAC over detected 2D–3D CAD keypoints/edges (or edge-based iterative pose refinement), decoupling viewpoint differences from assembly defects.
2. **2D/3D Component Localization & Pose Residual:**
   - Project each 3D CAD component's nominal 2D silhouette/axis from $(R, t)$ into the calibrated image.
   - Refine each component's actual 2D pose (centroid $(\Delta x, \Delta y)$ and in-plane orientation $\Delta \theta$ via oriented edge template matching / ellipse-hex fitting).
   - Lift planar mounting-face offsets to physical units ($\text{mm}$, $\text{deg}$) using the known plane homography / CAD scale reference.
3. **Dimension & Geometric Deviation Verification:**
   - Fit geometric primitives (circles/ellipses for washers & holes, hexagons for bolt heads/nuts, line segments/rectangles for plates & slots) on sub-pixel Canny/Steger edges.
   - Compute radial/width/diameter deviations ($\Delta d$, $\Delta w$), concentricity error (bolt-to-washer center offset), and edge-to-CAD Hausdorff / Chamfer distance maps to flag mis-sized fasteners, loose/cocked bolts, or shifted plates.

