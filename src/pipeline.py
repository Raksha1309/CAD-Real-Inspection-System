"""End-to-end Milestones 1-4 pipeline and separated evaluation runner."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src.data.components import extract_components
from src.data.loader import discover_and_load_dataset
from src.inspection.alignment import align_cad_to_physical
from src.inspection.presence import ImageInspectionResult, PresenceStatus, inspect_component_presence
from src.visualization.overlays import (
    save_alignment_diagnostic,
    save_annotated_inspection_image,
    save_component_level_visualizations,
    save_original_mask_visualization,
)


def run_pipeline(
    workspace_root: Path | str | None = None,
    output_dir: Path | str = Path("outputs"),
) -> list[ImageInspectionResult]:
    """Execute Milestones 1-4 across all discovered sample groups and test images."""
    out_base = Path(output_dir)
    ann_dir = out_base / "annotated"
    rep_dir = out_base / "reports"
    ann_dir.mkdir(parents=True, exist_ok=True)
    rep_dir.mkdir(parents=True, exist_ok=True)

    # Milestone 1: Dataset Discovery, Loading & Validation
    dataset = discover_and_load_dataset(workspace_root=workspace_root)
    with open(rep_dir / "dataset_summary.json", "w", encoding="utf-8") as f:
        json.dump(dataset.to_dict(), f, indent=2)

    all_results: list[ImageInspectionResult] = []
    summary_rows: list[dict[str, object]] = []

    for group in dataset.sample_groups:
        # Milestone 2: Component Extraction & CAD Visualizations
        extraction = extract_components(group)
        save_original_mask_visualization(
            extraction,
            group.fg_cad.array,
            ann_dir / f"{group.group_name}_original_mask.png",
        )
        save_component_level_visualizations(
            extraction,
            group.fg_cad.array,
            ann_dir / f"{group.group_name}_cad_components_overview.png",
            ann_dir / f"{group.group_name}_cad_components_grid.png",
        )

        # Evaluate baseline and any digitally edited variants
        bg_assets = [group.bg_baseline, *group.bg_test_variants]
        for bg in bg_assets:
            stem = bg.path.stem

            # Milestone 3: Alignment & Visual Diagnostic
            alignment = align_cad_to_physical(
                group_name=group.group_name,
                bg_image_name=bg.name,
                bg_rgba=bg.array,
                fg_rgba=group.fg_cad.array,
                extraction=extraction,
            )
            save_alignment_diagnostic(
                bg.array,
                group.fg_cad.array,
                alignment,
                ann_dir / f"{group.group_name}_{stem}_alignment_diagnostic.png",
            )

            # Milestone 4: Component Presence Inspection & Reporting
            inspection = inspect_component_presence(
                group_name=group.group_name,
                image_name=bg.name,
                bg_rgba=bg.array,
                extraction=extraction,
                alignment=alignment,
                is_digitally_modified_variant=bg.is_digitally_modified_variant,
                is_genuine_physical_defect_case=group.is_genuine_physical_defect_case,
            )
            all_results.append(inspection)

            save_annotated_inspection_image(
                bg.array,
                inspection,
                ann_dir / f"{group.group_name}_{stem}_annotated.png",
            )

            df = inspection.to_dataframe()
            df.to_csv(rep_dir / f"{group.group_name}_{stem}_report.csv", index=False)

            counts = inspection.status_counts()
            absent_names = [
                f"[{r.stencil_value}] {r.component_name}"
                for r in inspection.records
                if r.status == PresenceStatus.ABSENT
            ]
            uncertain_names = [
                f"[{r.stencil_value}] {r.component_name}"
                for r in inspection.records
                if r.status == PresenceStatus.UNCERTAIN
            ]
            summary_rows.append(
                {
                    "group_name": group.group_name,
                    "image_name": bg.name,
                    "evaluation_category": (
                        "Genuine physical defect"
                        if group.is_genuine_physical_defect_case
                        else (
                            "Digitally modified test variant"
                            if bg.is_digitally_modified_variant
                            else "Baseline physical reference"
                        )
                    ),
                    "global_alignment_method": alignment.chosen_method,
                    "edge_match_5px_after": round(alignment.metrics_after_global.cad_edge_match_5px, 4),
                    "chamfer_dist_after_px": round(alignment.metrics_after_global.chamfer_mean_dist_px, 2),
                    **counts,
                    "absent_components": "; ".join(absent_names) if absent_names else "None",
                    "uncertain_components": "; ".join(uncertain_names) if uncertain_names else "None",
                }
            )

    eval_df = pd.DataFrame(summary_rows)
    eval_df.to_csv(rep_dir / "evaluation_summary.csv", index=False)
    _write_markdown_evaluation(rep_dir / "evaluation_summary.md", eval_df)
    return all_results


def _df_to_markdown(df: pd.DataFrame) -> str:
    """Format a DataFrame as a GitHub-flavored Markdown table without external dependencies."""
    cols = list(df.columns)
    header = "| " + " | ".join(str(c) for c in cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    rows = [
        "| " + " | ".join(str(val) for val in row) + " |"
        for row in df.itertuples(index=False, name=None)
    ]
    return "\n".join([header, sep, *rows])


def _write_markdown_evaluation(path: Path, eval_df: pd.DataFrame) -> None:
    """Write separated evaluation summary documenting Main sample vs TestCase2 and limitations."""
    lines = [
        "# CAD-Real Inspection System — Milestones 1–4 Evaluation Summary",
        "",
        "## 1. Separated Evaluation Results",
        "",
        "### A. Main Sample — Baseline & Digitally Modified Test Variants",
        "*(Note: `BG_00_TestImage*.png` are digitally edited variants of `BG_00.png` and are NOT independent genuine physical defect captures.)*",
        "",
    ]
    main_df = eval_df[eval_df["group_name"] == "Main_sample"]
    lines.append(_df_to_markdown(main_df))
    lines.extend(
        [
            "",
            "### B. TestCase2 — Genuine Physical Defect Sample",
            "",
        ]
    )
    tc2_df = eval_df[eval_df["group_name"] == "TestCase2"]
    lines.append(_df_to_markdown(tc2_df))
    lines.extend(
        [
            "",
            "## 2. Dataset Limitations & Scope Constraints",
            "- Only **two physical assembly viewpoints** (`Main_sample` and `TestCase2`) are present; general cross-assembly detection accuracy cannot be extrapolated statistically from $N=2$ sample groups.",
            "- `BG_00_TestImage.png`, `BG_00_TestImage2.png`, and `BG_00_TestImage3.png` share identical background pixels and lighting with `Main_sample/BG_00.png` and represent synthetic image edits rather than independent physical captures.",
            "- Pre-rendered CAD views (`FG_00.png` and `Mask_00_00.bmp`) already approximate the camera pose and share pixel dimensions with `BG_00.png`; large viewpoint/3D-pose deviations require calibrated 6-DoF PnP alignment (Problem Statement 2).",
            "- Several mapped CAD components (`3` in Main sample, `10` in TestCase2) have `0` pixels (`NOT_IN_MASK`), and `15` (Main sample) / `14` (TestCase2) have only 1-px boundary/anti-aliasing fragments (`UNOBSERVABLE`).",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CAD-Real Inspection System (Milestones 1-4)")
    parser.add_argument("--workspace-root", type=str, default=None, help="Optional workspace root")
    parser.add_argument("--output-dir", type=str, default="outputs", help="Output directory")
    args = parser.parse_args()
    results = run_pipeline(workspace_root=args.workspace_root, output_dir=args.output_dir)
    for res in results:
        print(
            f"[{res.group_name} / {res.image_name}] "
            f"(modified={res.is_digitally_modified_variant}, genuine_defect={res.is_genuine_physical_defect_case}) -> "
            f"{res.status_counts()}"
        )


if __name__ == "__main__":
    main()
