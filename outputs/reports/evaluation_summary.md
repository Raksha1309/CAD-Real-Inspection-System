# CAD-Real Inspection System — Milestones 1–4 Evaluation Summary

## 1. Separated Evaluation Results

### A. Main Sample — Baseline & Digitally Modified Test Variants
*(Note: `BG_00_TestImage*.png` are digitally edited variants of `BG_00.png` and are NOT independent genuine physical defect captures.)*

| group_name | image_name | evaluation_category | global_alignment_method | edge_match_5px_after | chamfer_dist_after_px | PRESENT | ABSENT | UNCERTAIN | UNOBSERVABLE | NOT_IN_MASK | absent_components | uncertain_components |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Main_sample | BG_00.png | Baseline physical reference | identity | 0.318 | 12.71 | 12 | 0 | 2 | 15 | 3 | None | [7] large_washer_4; [25] hex nut style 1 gradeab_iso-7_BRep_1.017 |
| Main_sample | BG_00_TestImage.png | Digitally modified test variant | identity | 0.3022 | 13.55 | 10 | 2 | 2 | 15 | 3 | [10] large_washer_1; [24] hex nut style 1 gradeab_iso-7_BRep_1.021 | [7] large_washer_4; [25] hex nut style 1 gradeab_iso-7_BRep_1.017 |
| Main_sample | BG_00_TestImage2.png | Digitally modified test variant | identity | 0.3087 | 13.11 | 11 | 0 | 3 | 15 | 3 | None | [7] large_washer_4; [10] large_washer_1; [25] hex nut style 1 gradeab_iso-7_BRep_1.017 |
| Main_sample | BG_00_TestImage3.png | Digitally modified test variant | identity | 0.3139 | 13.12 | 12 | 0 | 2 | 15 | 3 | None | [7] large_washer_4; [25] hex nut style 1 gradeab_iso-7_BRep_1.017 |

### B. TestCase2 — Genuine Physical Defect Sample

| group_name | image_name | evaluation_category | global_alignment_method | edge_match_5px_after | chamfer_dist_after_px | PRESENT | ABSENT | UNCERTAIN | UNOBSERVABLE | NOT_IN_MASK | absent_components | uncertain_components |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TestCase2 | BG_00.png | Genuine physical defect | ecc_euclidean | 0.4646 | 9.98 | 6 | 2 | 0 | 14 | 10 | [30] Bolts_M8_2; [31] Bolts_M8_1 | None |

## 2. Dataset Limitations & Scope Constraints
- Only **two physical assembly viewpoints** (`Main_sample` and `TestCase2`) are present; general cross-assembly detection accuracy cannot be extrapolated statistically from $N=2$ sample groups.
- `BG_00_TestImage.png`, `BG_00_TestImage2.png`, and `BG_00_TestImage3.png` share identical background pixels and lighting with `Main_sample/BG_00.png` and represent synthetic image edits rather than independent physical captures.
- Pre-rendered CAD views (`FG_00.png` and `Mask_00_00.bmp`) already approximate the camera pose and share pixel dimensions with `BG_00.png`; large viewpoint/3D-pose deviations require calibrated 6-DoF PnP alignment (Problem Statement 2).
- Several mapped CAD components (`3` in Main sample, `10` in TestCase2) have `0` pixels (`NOT_IN_MASK`), and `15` (Main sample) / `14` (TestCase2) have only 1-px boundary/anti-aliasing fragments (`UNOBSERVABLE`).
