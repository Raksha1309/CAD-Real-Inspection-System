"""CADVISION AI — Streamlit Dark Industrial Inspection Dashboard."""

from __future__ import annotations

import platform
import sys
from pathlib import Path

# Ensure project root is importable when invoked via `streamlit run src/dashboard/app.py`
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import numpy as np
import pandas as pd
import streamlit as st

from src.dashboard.components import (
    render_brand_header,
    render_kpi_card,
    render_status_badge,
    render_status_legend,
)
from src.dashboard.data_service import (
    InspectionEntry,
    extract_component_roi_visuals,
    filter_component_records,
    generate_pdf_report,
    get_dashboard_dirs,
    load_component_report_df,
    load_dataset_json_metadata,
    load_dataset_summary_safe,
    load_inspection_catalog,
    load_markdown_evaluation_report,
    load_rgb_image,
    run_single_dashboard_inspection,
    save_uploaded_image_safely,
)
from src.dashboard.styles import STATUS_COLORS, get_industrial_css
from src.dashboard.visualization import (
    build_cad_real_overlay,
    build_component_evidence_scatter,
    build_inspection_history_bar,
    build_status_distribution_donut,
    crop_zoom_region,
)
from src.data.loader import DatasetSummary, SampleGroupData

PAGES = [
    "OVERVIEW",
    "NEW INSPECTION",
    "VISUAL INSPECTION WORKSPACE",
    "COMPONENT EXPLORER",
    "REPORTS",
    "SYSTEM INFORMATION",
]


@st.cache_resource(show_spinner="Loading CAD-Real dataset into memory...")
def _cached_dataset(root_str: str) -> tuple[DatasetSummary | None, str | None]:
    return load_dataset_summary_safe(project_root=Path(root_str))


@st.cache_data(show_spinner=False)
def _cached_rgb(path_str: str, mtime_ns: int) -> np.ndarray:
    _ = mtime_ns
    return load_rgb_image(Path(path_str))


def _safe_load_rgb(path: Path | None) -> np.ndarray | None:
    if path is None or not path.is_file():
        return None
    return _cached_rgb(str(path), path.stat().st_mtime_ns)


def _select_active_entry(entries: list[InspectionEntry], key_prefix: str) -> InspectionEntry:
    labels = [
        f"{e.group_name} / {e.image_name}  [{e.evaluation_category}]"
        + (f" ({e.timestamp})" if e.source == "dashboard_run" else "")
        for e in entries
    ]
    default_idx = 0
    if "active_entry_id" in st.session_state:
        for i, e in enumerate(entries):
            if e.entry_id == st.session_state["active_entry_id"]:
                default_idx = i
                break

    chosen_idx = st.selectbox(
        "Active Inspection Record",
        options=list(range(len(entries))),
        index=default_idx,
        format_func=lambda i: labels[i],
        key=f"{key_prefix}_entry_select",
    )
    selected = entries[chosen_idx]
    st.session_state["active_entry_id"] = selected.entry_id
    return selected


def _render_overview_page(
    dataset: DatasetSummary | None,
    entries: list[InspectionEntry],
    ds_meta: dict | None,
) -> None:
    if not entries:
        st.warning("No inspection reports found. Run `python -m src.pipeline` or start a New Inspection.")
        return

    selected = _select_active_entry(entries, "overview")
    counts = selected.counts
    total_mapped = sum(counts.values())

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        render_kpi_card("Mapped Components", total_mapped, "#38BDF8", selected.group_name)
    with c2:
        render_kpi_card("PRESENT", counts.get("PRESENT", 0), STATUS_COLORS["PRESENT"], "Verified on physical image")
    with c3:
        render_kpi_card("ABSENT", counts.get("ABSENT", 0), STATUS_COLORS["ABSENT"], "Confirmed missing")
    with c4:
        render_kpi_card("UNCERTAIN", counts.get("UNCERTAIN", 0), STATUS_COLORS["UNCERTAIN"], "Requires operator review")
    with c5:
        render_kpi_card("UNOBSERVABLE", counts.get("UNOBSERVABLE", 0), STATUS_COLORS["UNOBSERVABLE"], "Boundary / edge only")
    with c6:
        render_kpi_card("NOT IN MASK", counts.get("NOT_IN_MASK", 0), STATUS_COLORS["NOT_IN_MASK"], "Zero mask pixels")

    st.markdown("<div style='height:0.9rem;'></div>", unsafe_allow_html=True)

    col_left, col_right = st.columns([1.05, 1.35])
    with col_left:
        fig_donut = build_status_distribution_donut(
            counts,
            title=f"Classification Breakdown — {selected.group_name} / {selected.image_name}",
        )
        st.plotly_chart(fig_donut, width="stretch")

    with col_right:
        fig_hist = build_inspection_history_bar(entries)
        st.plotly_chart(fig_hist, width="stretch")

    # Inspection History Table + Dataset Info
    col_tbl, col_ds = st.columns([1.4, 1.0])
    with col_tbl:
        st.markdown('<div class="section-heading">Inspection History & Available Runs</div>', unsafe_allow_html=True)
        hist_rows = [
            {
                "Source": "Dashboard Run" if e.source == "dashboard_run" else "Baseline Pipeline",
                "Group": e.group_name,
                "Image": e.image_name,
                "Category": e.evaluation_category,
                "Alignment": e.global_alignment_method,
                "PRESENT": e.counts.get("PRESENT", 0),
                "ABSENT": e.counts.get("ABSENT", 0),
                "UNCERTAIN": e.counts.get("UNCERTAIN", 0),
                "Timestamp": e.timestamp,
            }
            for e in entries
        ]
        st.dataframe(pd.DataFrame(hist_rows), width="stretch", hide_index=True)

    with col_ds:
        st.markdown('<div class="section-heading">Dataset & Sample Group Metadata</div>', unsafe_allow_html=True)
        if dataset is not None:
            for g in dataset.sample_groups:
                role_label = "Genuine Physical Defect Case" if g.is_genuine_physical_defect_case else "Baseline + Digitally Edited Variants"
                st.markdown(
                    f"""
                    <div class="panel-card" style="padding:0.8rem 1rem; margin-bottom:0.65rem;">
                        <div style="font-weight:600; color:#67E8F9;">{g.group_name}</div>
                        <div style="font-size:0.82rem; color:#94A3B8; margin-top:0.2rem;">
                            {role_label} · Resolution: <code>{g.bg_baseline.width}×{g.bg_baseline.height}</code> ·
                            Mapped IDs: <code>{len(g.mappings)}</code> ·
                            Test Variants: <code>{len(g.bg_test_variants)}</code>
                        </div>
                        <div style="font-size:0.78rem; color:#64748B; margin-top:0.25rem;">
                            JSON Root Key: <code>{g.validation.json_root_key}</code>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        elif ds_meta is not None:
            st.json(ds_meta)
        else:
            st.info("Dataset metadata unavailable.")


def _render_new_inspection_page(dataset: DatasetSummary | None, project_root: Path) -> None:
    if dataset is None:
        st.error("Dataset could not be loaded. Verify `AI_sample_CAD/` or `dataset/raw/AI_sample_CAD/`.")
        return

    st.markdown(
        """
        <div class="notice-box">
            <b>Pipeline Requirements Notice:</b> This inspection engine compares a physical assembly image against a
            matching CAD reference render (<code>FG_00.png</code>), Red-channel stencil mask (<code>Mask_00_00.bmp</code>),
            and component JSON mapping (<code>0000.json</code>) from an approximately matched camera viewpoint.
            Uploaded images are stored safely under <code>outputs/dashboard/uploads/</code> (never modifying
            <code>AI_sample_CAD/</code>). Arbitrary photos taken from unrelated angles or without a matching CAD
            reference cannot be safely verified and will conservatively route ambiguous regions to <b>UNCERTAIN</b>.
        </div>
        """,
        unsafe_allow_html=True,
    )

    groups_by_name: dict[str, SampleGroupData] = {g.group_name: g for g in dataset.sample_groups}
    col_cfg, col_prev = st.columns([1.05, 1.15])

    with col_cfg:
        group_name = st.selectbox("1. Select CAD Assembly Group", options=list(groups_by_name.keys()))
        group = groups_by_name[group_name]

        source_mode = st.radio(
            "2. Physical Image Source",
            options=["Existing Dataset Physical Image", "Upload Supported Physical Image"],
            horizontal=True,
        )

        selected_phys_path: Path | None = None
        selected_display_name: str = ""
        is_uploaded = False
        is_modified_variant = False
        upload_dims: tuple[int, int] | None = None

        if source_mode == "Existing Dataset Physical Image":
            available_assets = [group.bg_baseline, *group.bg_test_variants]
            chosen_idx = st.selectbox(
                "3. Select Existing Physical Image",
                options=list(range(len(available_assets))),
                format_func=lambda i: (
                    f"{available_assets[i].name} ({available_assets[i].width}×{available_assets[i].height})"
                    + (
                        " [Digitally Modified Variant]"
                        if available_assets[i].is_digitally_modified_variant
                        else " [Baseline BG_00]"
                    )
                ),
            )
            chosen_asset = available_assets[chosen_idx]
            selected_phys_path = chosen_asset.path
            selected_display_name = chosen_asset.name
            is_modified_variant = chosen_asset.is_digitally_modified_variant
            upload_dims = (chosen_asset.width, chosen_asset.height)
        else:
            uploaded = st.file_uploader(
                "3. Upload Physical Assembly Image (PNG, JPG, JPEG, BMP)",
                type=["png", "jpg", "jpeg", "bmp"],
            )
            if uploaded is not None:
                try:
                    saved_path, dims = save_uploaded_image_safely(
                        uploaded.getvalue(),
                        uploaded.name,
                        project_root=project_root,
                    )
                    selected_phys_path = saved_path
                    selected_display_name = uploaded.name
                    is_uploaded = True
                    upload_dims = dims
                    st.success(f"Validated upload saved safely to `{saved_path.relative_to(project_root)}` ({dims[0]}×{dims[1]}).")
                    cad_ar = group.fg_cad.width / group.fg_cad.height
                    up_ar = dims[0] / max(1, dims[1])
                    if abs(cad_ar - up_ar) > 0.15:
                        st.warning(
                            f"Aspect ratio mismatch: uploaded image is {dims[0]}×{dims[1]} "
                            f"(ratio {up_ar:.2f}) vs CAD {group.fg_cad.width}×{group.fg_cad.height} (ratio {cad_ar:.2f}). "
                            "Results may route to UNCERTAIN if viewpoint differs."
                        )
                except Exception as exc:
                    st.error(f"Invalid upload: {exc}")

        st.markdown(
            f"""
            <div class="panel-card" style="padding:0.75rem 1rem;">
                <div style="font-size:0.8rem; color:#94A3B8; margin-bottom:0.25rem;">ASSOCIATED CAD REFERENCE & MASK</div>
                <div style="font-size:0.84rem; color:#E2E8F0;">
                    CAD Render: <code>{group.fg_cad.name}</code> ({group.fg_cad.width}×{group.fg_cad.height})<br/>
                    Stencil Mask: <code>{group.mask.name}</code> (Red-channel, {len(group.mappings)} mapped components)<br/>
                    Mapping JSON: <code>0000.json</code> (key: <code>{group.validation.json_root_key}</code>)
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        start_clicked = st.button(
            "Start Inspection",
            type="primary",
            disabled=selected_phys_path is None,
            width="stretch",
        )

    with col_prev:
        st.markdown('<div class="section-heading">Input Preview</div>', unsafe_allow_html=True)
        p1, p2 = st.columns(2)
        with p1:
            if selected_phys_path is not None and selected_phys_path.is_file():
                st.image(
                    _safe_load_rgb(selected_phys_path),
                    caption=f"Physical: {selected_display_name}",
                    width="stretch",
                )
            else:
                st.info("Select or upload a physical image to preview.")
        with p2:
            st.image(
                group.fg_cad.array[:, :, :3],
                caption=f"CAD Reference: {group.group_name}/{group.fg_cad.name}",
                width="stretch",
            )

    if start_clicked and selected_phys_path is not None:
        progress_bar = st.progress(0)
        status_text = st.empty()

        def _on_progress(pct: int, msg: str) -> None:
            progress_bar.progress(pct)
            status_text.info(msg)

        try:
            entry = run_single_dashboard_inspection(
                group=group,
                physical_image_path=selected_phys_path,
                image_display_name=selected_display_name,
                is_uploaded_image=is_uploaded,
                is_digitally_modified_variant=is_modified_variant,
                project_root=project_root,
                progress_callback=_on_progress,
            )
            st.session_state["active_entry_id"] = entry.entry_id
            st.success(
                f"Inspection finished and saved under `outputs/dashboard/runs/`. "
                f"Summary: PRESENT={entry.counts['PRESENT']}, ABSENT={entry.counts['ABSENT']}, "
                f"UNCERTAIN={entry.counts['UNCERTAIN']}."
            )
            st.image(_safe_load_rgb(entry.annotated_image_path), caption="Annotated Result", width="stretch")
        except Exception as exc:
            st.error(f"Inspection failed: {exc}")


def _render_workspace_page(dataset: DatasetSummary | None, entries: list[InspectionEntry]) -> None:
    if not entries:
        st.warning("No inspection outputs available yet.")
        return

    entry = _select_active_entry(entries, "workspace")
    render_status_legend()

    group = (
        next((g for g in dataset.sample_groups if g.group_name == entry.group_name), None)
        if dataset is not None
        else None
    )

    phys_rgb = _safe_load_rgb(entry.physical_image_path)
    cad_rgb = group.fg_cad.array[:, :, :3] if group is not None else None
    ann_rgb = _safe_load_rgb(entry.annotated_image_path)
    diag_rgb = _safe_load_rgb(entry.alignment_diagnostic_path)

    # Alignment Metrics Banner
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_kpi_card("Alignment Method", entry.global_alignment_method, "#38BDF8")
    with m2:
        render_kpi_card("Edge Match (5 px)", f"{entry.edge_match_5px_after:.4f}", "#06B6D4")
    with m3:
        render_kpi_card("Chamfer Mean Dist", f"{entry.chamfer_dist_after_px:.2f} px", "#CBD5E1")
    with m4:
        render_kpi_card("ABSENT / UNCERTAIN", f"{entry.counts.get('ABSENT', 0)} / {entry.counts.get('UNCERTAIN', 0)}", "#F59E0B")

    st.markdown("<div style='height:0.7rem;'></div>", unsafe_allow_html=True)

    # Comparison & Zoom Controls
    ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([1.2, 1.0, 1.0, 1.2])
    with ctrl1:
        view_mode = st.selectbox(
            "Workspace Mode",
            options=[
                "Side-by-Side Comparison",
                "4-Panel Full Inspection Grid",
                "Single Focused View (Zoom)",
                "Alignment Diagnostic (Before vs After)",
            ],
        )
    with ctrl2:
        alpha_cad = st.slider("CAD Overlay Opacity", min_value=0.0, max_value=1.0, value=0.38, step=0.05)
    with ctrl3:
        show_edges = st.checkbox("Show Cyan CAD Edges", value=True)
    with ctrl4:
        zoom_preset = st.selectbox(
            "Region / Zoom Preset",
            options=[
                "Full Frame",
                "Assembly Center",
                "Top-Left Quadrant",
                "Top-Right Quadrant",
                "Bottom-Left Quadrant",
                "Bottom-Right Quadrant",
                "Custom Pan & Zoom",
            ],
        )

    zoom_factor, pan_x, pan_y = 1.0, 50.0, 50.0
    if zoom_preset == "Custom Pan & Zoom":
        z1, z2, z3 = st.columns(3)
        with z1:
            zoom_factor = st.slider("Zoom Factor", 1.0, 4.5, 2.0, 0.25)
        with z2:
            pan_x = st.slider("Center X (%)", 10.0, 90.0, 50.0, 2.0)
        with z3:
            pan_y = st.slider("Center Y (%)", 10.0, 90.0, 50.0, 2.0)

    overlay_rgb = (
        build_cad_real_overlay(phys_rgb, cad_rgb, alpha_cad=alpha_cad, show_cad_edges=show_edges)
        if (phys_rgb is not None and cad_rgb is not None)
        else None
    )

    def _prep(img: np.ndarray | None) -> np.ndarray | None:
        if img is None:
            return None
        return crop_zoom_region(img, zoom_preset, zoom_factor, pan_x, pan_y)

    if view_mode == "Side-by-Side Comparison":
        choices = {}
        if phys_rgb is not None:
            choices["Original Physical Image"] = phys_rgb
        if cad_rgb is not None:
            choices["CAD Reference Image (FG_00)"] = cad_rgb
        if overlay_rgb is not None:
            choices["CAD / Real Overlay"] = overlay_rgb
        if ann_rgb is not None:
            choices["Annotated Inspection Image"] = ann_rgb

        keys = list(choices.keys())
        s1, s2 = st.columns(2)
        with s1:
            left_choice = st.selectbox("Left View", keys, index=0)
            st.image(_prep(choices[left_choice]), caption=left_choice, width="stretch")
        with s2:
            right_idx = min(len(keys) - 1, 3 if len(keys) > 3 else len(keys) - 1)
            right_choice = st.selectbox("Right View", keys, index=right_idx)
            st.image(_prep(choices[right_choice]), caption=right_choice, width="stretch")

    elif view_mode == "4-Panel Full Inspection Grid":
        r1c1, r1c2 = st.columns(2)
        with r1c1:
            if phys_rgb is not None:
                st.image(_prep(phys_rgb), caption="1. Original Physical Image", width="stretch")
        with r1c2:
            if cad_rgb is not None:
                st.image(_prep(cad_rgb), caption="2. CAD Reference Image", width="stretch")
        r2c1, r2c2 = st.columns(2)
        with r2c1:
            if overlay_rgb is not None:
                st.image(_prep(overlay_rgb), caption="3. CAD / Real Overlay", width="stretch")
        with r2c2:
            if ann_rgb is not None:
                st.image(_prep(ann_rgb), caption="4. Annotated Inspection Image", width="stretch")

    elif view_mode == "Single Focused View (Zoom)":
        opts = {
            "Annotated Inspection Image": ann_rgb,
            "CAD / Real Overlay": overlay_rgb,
            "Original Physical Image": phys_rgb,
            "CAD Reference Image": cad_rgb,
        }
        valid_opts = {k: v for k, v in opts.items() if v is not None}
        pick = st.selectbox("Select Focused Layer", list(valid_opts.keys()))
        st.image(_prep(valid_opts[pick]), caption=f"{pick} ({zoom_preset})", width="stretch")

    else:
        if diag_rgb is not None:
            st.image(diag_rgb, caption="Before vs. After Global & Local ROI Alignment Diagnostic", width="stretch")
        else:
            st.info("Alignment diagnostic image not found for this record.")


def _render_component_explorer_page(dataset: DatasetSummary | None, entries: list[InspectionEntry]) -> None:
    if not entries:
        st.warning("No inspection reports available.")
        return

    entry = _select_active_entry(entries, "explorer")
    try:
        df = load_component_report_df(entry.report_csv_path)
    except Exception as exc:
        st.error(f"Could not load component report: {exc}")
        return

    f1, f2 = st.columns([1.4, 1.0])
    with f1:
        selected_statuses = st.multiselect(
            "Filter by Inspection Classification",
            options=["PRESENT", "ABSENT", "UNCERTAIN", "UNOBSERVABLE", "NOT_IN_MASK"],
            default=["PRESENT", "ABSENT", "UNCERTAIN", "UNOBSERVABLE", "NOT_IN_MASK"],
        )
    with f2:
        search_query = st.text_input("Search Component ID, Name, or Reason", value="")

    filtered = filter_component_records(df, statuses=selected_statuses, search_query=search_query)

    display_cols = [
        "stencil_value",
        "component_name",
        "status",
        "confidence",
        "mask_category",
        "pixel_area",
        "roi_intensity_std",
        "boundary_edge_recall",
        "empty_hole_score",
        "reason",
    ]
    display_df = filtered[display_cols].rename(
        columns={
            "stencil_value": "Component ID",
            "component_name": "Component Name",
            "status": "Classification",
            "confidence": "Confidence",
            "mask_category": "Mask Visibility",
            "pixel_area": "Mask Pixels",
            "roi_intensity_std": "ROI Intensity Std",
            "boundary_edge_recall": "Boundary Edge Recall",
            "empty_hole_score": "Empty Hole Score",
            "reason": "Inspection Explanation",
        }
    )

    st.caption(f"Showing {len(display_df)} of {len(df)} mapped components.")
    st.dataframe(display_df, width="stretch", hide_index=True, height=340)

    if filtered.empty:
        st.info("No components match the current filter.")
        return

    col_sel, col_chart = st.columns([1.15, 1.0])
    with col_sel:
        st.markdown('<div class="section-heading">Component Evidence Inspector</div>', unsafe_allow_html=True)
        comp_options = filtered.to_dict(orient="records")
        chosen_rec = st.selectbox(
            "Select Component to Inspect ROI & Evidence",
            options=comp_options,
            format_func=lambda r: f"[{int(r['stencil_value'])}] {r['component_name']} — {r['status']}",
        )

        st.markdown(
            f"""
            <div class="panel-card">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.5rem;">
                    <span style="font-weight:600; font-size:1.02rem; color:#F8FAFC;">
                        [{int(chosen_rec['stencil_value'])}] {chosen_rec['component_name']}
                    </span>
                    {render_status_badge(str(chosen_rec['status']))}
                </div>
                <div style="font-size:0.84rem; color:#CBD5E1; line-height:1.55;">
                    <b>Mask Visibility:</b> {chosen_rec['mask_category']}
                    (raw={int(chosen_rec['pixel_area'])} px, interior_3x3={int(chosen_rec['interior_pixels_3x3'])} px)<br/>
                    <b>Confidence:</b> <code>{chosen_rec['confidence']:.4f}</code> &nbsp;|&nbsp;
                    <b>Local Shift:</b> <code>({chosen_rec['local_dx']:+.1f}, {chosen_rec['local_dy']:+.1f}) px</code>
                    (accepted={chosen_rec['local_align_accepted']})<br/>
                    <b>Measured Cues:</b>
                    roi_std=<code>{chosen_rec['roi_intensity_std']:.2f}</code>,
                    core_std=<code>{chosen_rec['core_intensity_std']:.2f}</code>,
                    edge_density=<code>{chosen_rec['roi_edge_density']:.4f}</code>,
                    boundary_recall=<code>{chosen_rec['boundary_edge_recall']:.4f}</code>,
                    lab_delta=<code>{chosen_rec['lab_delta_vs_ring']:.2f}</code>,
                    empty_hole_score=<code>{chosen_rec['empty_hole_score']:.4f}</code><br/>
                    <b>Explanation:</b> {chosen_rec['reason']}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        group = (
            next((g for g in dataset.sample_groups if g.group_name == entry.group_name), None)
            if dataset is not None
            else None
        )
        if group is not None:
            cad_crop, mask_crop, phys_crop = extract_component_roi_visuals(
                group=group,
                physical_image_path=entry.physical_image_path,
                stencil_value=int(chosen_rec["stencil_value"]),
                local_dx=float(chosen_rec["local_dx"]),
                local_dy=float(chosen_rec["local_dy"]),
            )
            if cad_crop is not None:
                v1, v2, v3 = st.columns(3)
                with v1:
                    st.image(cad_crop, caption="CAD Reference ROI", width="stretch")
                with v2:
                    st.image(mask_crop, caption="Stencil Mask Overlay", width="stretch")
                with v3:
                    if phys_crop is not None:
                        st.image(phys_crop, caption="Physical Assembly ROI", width="stretch")
                    else:
                        st.info("Physical ROI unavailable.")
            else:
                st.info("Component has zero mask pixels in this CAD view (`NOT_IN_MASK`).")

    with col_chart:
        st.plotly_chart(build_component_evidence_scatter(df), width="stretch")


def _render_reports_page(entries: list[InspectionEntry], project_root: Path) -> None:
    if not entries:
        st.warning("No reports available.")
        return

    entry = _select_active_entry(entries, "reports")
    dirs = get_dashboard_dirs(project_root)

    try:
        report_df = load_component_report_df(entry.report_csv_path)
    except Exception as exc:
        st.error(f"Could not read report CSV: {exc}")
        return

    # Separate Physical Defect (ABSENT) from Uncertain observations clearly
    c_def, c_unc = st.columns(2)
    with c_def:
        st.markdown('<div class="section-heading">Confirmed Absence / Physical Defect Findings</div>', unsafe_allow_html=True)
        absent_df = report_df[report_df["status"] == "ABSENT"][
            ["stencil_value", "component_name", "confidence", "empty_hole_score", "reason"]
        ]
        if absent_df.empty:
            st.success("No ABSENT components flagged in this inspection.")
        else:
            st.dataframe(absent_df, width="stretch", hide_index=True)

    with c_unc:
        st.markdown('<div class="section-heading">Uncertain Observations (Operator Review)</div>', unsafe_allow_html=True)
        unc_df = report_df[report_df["status"] == "UNCERTAIN"][
            ["stencil_value", "component_name", "confidence", "boundary_edge_recall", "reason"]
        ]
        if unc_df.empty:
            st.info("No UNCERTAIN components flagged in this inspection.")
        else:
            st.dataframe(unc_df, width="stretch", hide_index=True)

    st.markdown('<div class="section-heading">Downloads & Export</div>', unsafe_allow_html=True)
    d1, d2, d3 = st.columns(3)
    with d1:
        if entry.report_csv_path.is_file():
            st.download_button(
                "Download Component CSV Report",
                data=entry.report_csv_path.read_bytes(),
                file_name=entry.report_csv_path.name,
                mime="text/csv",
                width="stretch",
            )
    with d2:
        if entry.annotated_image_path.is_file():
            st.download_button(
                "Download Annotated PNG Image",
                data=entry.annotated_image_path.read_bytes(),
                file_name=entry.annotated_image_path.name,
                mime="image/png",
                width="stretch",
            )
    with d3:
        if st.button("Generate PDF Inspection Report", width="stretch"):
            pdf_out = dirs["dashboard"] / "reports" / f"{entry.group_name}_{Path(entry.image_name).stem}_report.pdf"
            try:
                generated = generate_pdf_report(entry, report_df, pdf_out)
                st.session_state["last_pdf_path"] = str(generated)
                st.success(f"PDF generated: `{generated.relative_to(project_root)}`")
            except Exception as exc:
                st.error(f"PDF generation failed: {exc}")

        last_pdf = st.session_state.get("last_pdf_path")
        if last_pdf and Path(last_pdf).is_file():
            pdf_p = Path(last_pdf)
            st.download_button(
                "Download Generated PDF Report",
                data=pdf_p.read_bytes(),
                file_name=pdf_p.name,
                mime="application/pdf",
                width="stretch",
            )

    st.markdown('<div class="section-heading">Pipeline Evaluation Summary (Markdown Report)</div>', unsafe_allow_html=True)
    md_text = load_markdown_evaluation_report(project_root)
    if md_text:
        st.markdown(md_text)
    else:
        st.info("`outputs/reports/evaluation_summary.md` not found.")


def _render_system_info_page(dataset: DatasetSummary | None, project_root: Path) -> None:
    st.markdown(
        """
        <div class="warn-box">
            <b>Dataset Scope & Accuracy Disclaimer:</b> The current dataset contains only <b>two physical assembly groups</b>
            (<code>Main_sample</code> and <code>TestCase2</code>). <code>BG_00_TestImage*.png</code> are digitally edited
            variants of <code>Main_sample/BG_00.png</code> rather than independent physical captures. This sample size is
            <b>not sufficient to establish industrial-level or general cross-assembly detection accuracy</b>.
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="section-heading">Environment & Project Metadata</div>', unsafe_allow_html=True)
        env_rows = [
            {"Property": "Platform Name", "Value": "CADVISION AI — Industrial Component Inspection Platform"},
            {"Property": "Phase / Version", "Value": "Phase 2 (Milestones 1–4 Pipeline + Dashboard v1.0)"},
            {"Property": "Python Version", "Value": platform.python_version()},
            {"Property": "OS / Architecture", "Value": f"{platform.system()} {platform.release()} ({platform.machine()})"},
            {"Property": "Project Root", "Value": str(project_root.resolve())},
            {"Property": "Dataset Resolution", "Value": dataset.resolution_source if dataset else "Unavailable"},
        ]
        st.dataframe(pd.DataFrame(env_rows), width="stretch", hide_index=True)

    with c2:
        st.markdown('<div class="section-heading">Pipeline & Dashboard Modules</div>', unsafe_allow_html=True)
        mod_rows = [
            {"Module": "src/data/loader.py", "Role": "Milestone 1 — Auto-discovery, loading & validation"},
            {"Module": "src/data/components.py", "Role": "Milestone 2 — Red-channel extraction & visibility classification"},
            {"Module": "src/inspection/alignment.py", "Role": "Milestone 3 — Edge/Gradient/ECC + local ROI refinement"},
            {"Module": "src/inspection/presence.py", "Role": "Milestone 4 — 5-state presence inspection & cue scoring"},
            {"Module": "src/visualization/overlays.py", "Role": "Annotated overlays, diagnostics & CAD crop grids"},
            {"Module": "src/pipeline.py", "Role": "End-to-end CLI pipeline & separated evaluation"},
            {"Module": "src/dashboard/*", "Role": "CADVISION AI presentation layer (outputs/dashboard/)"},
        ]
        st.dataframe(pd.DataFrame(mod_rows), width="stretch", hide_index=True)

    st.markdown('<div class="section-heading">Inspection Methodology & Known Limitations</div>', unsafe_allow_html=True)
    st.markdown(
        """
- **Mask Stratification:** Red-channel `StencilValue` IDs (`1..32`) are preserved unmodified and categorized into `Valid mask region`, `Zero-pixel mapping` (`NOT_IN_MASK`), and `Boundary-only or potentially unobservable region` (`UNOBSERVABLE`).
- **Validated Alignment:** Global transforms (`edge_shift`, `ecc_euclidean`) are accepted only if they strictly improve edge proximity (`cad_edge_match_5px`) without degrading Chamfer distance; otherwise identity alignment is retained.
- **Conservative 5-State Logic:** Failed feature matching or ambiguous cues yield `UNCERTAIN` rather than `ABSENT`. Confirmed `ABSENT` requires positive evidence of either uniform bare parent paint or an empty recessed circular mounting hole.
- **Future Scope (Problem Statement 2):** 6-DoF PnP pose estimation, component translation/orientation residuals, and sub-pixel dimensional tolerance checks remain architectural designs in `docs/PROJECT_ANALYSIS.md`.
        """
    )


def main() -> None:
    st.set_page_config(
        page_title="CADVISION AI | Industrial Component Inspection",
        page_icon="⚙️",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(get_industrial_css(), unsafe_allow_html=True)

    project_root = Path.cwd()
    dataset, ds_err = _cached_dataset(str(project_root.resolve()))
    ds_meta = load_dataset_json_metadata(project_root)
    entries = load_inspection_catalog(project_root=project_root, dataset=dataset)

    with st.sidebar:
        st.markdown(
            """
            <div style="padding:0.4rem 0 0.8rem 0; border-bottom:1px solid #243044; margin-bottom:0.8rem;">
                <div style="font-size:1.15rem; font-weight:700; letter-spacing:0.08em; color:#F8FAFC;">CADVISION AI</div>
                <div style="font-size:0.74rem; color:#06B6D4; letter-spacing:0.04em;">INDUSTRIAL VISION SUITE</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        qp_page = st.query_params.get("page", "")
        default_page_idx = PAGES.index(qp_page) if qp_page in PAGES else 0
        active_page = st.radio(
            "NAVIGATION",
            options=PAGES,
            index=default_page_idx,
            label_visibility="collapsed",
        )
        st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)
        st.markdown(
            f"""
            <div class="panel-card" style="padding:0.75rem 0.85rem; font-size:0.78rem; color:#94A3B8;">
                <b style="color:#E2E8F0;">System Status</b><br/>
                Dataset: <code>{"ONLINE" if dataset else "MISSING"}</code><br/>
                Assemblies: <code>{len(dataset.sample_groups) if dataset else 0}</code><br/>
                Saved Reports: <code>{len(entries)}</code>
            </div>
            """,
            unsafe_allow_html=True,
        )

    pill = (
        f"DATASET ONLINE · {len(dataset.sample_groups)} GROUPS · {len(entries)} INSPECTIONS"
        if dataset is not None
        else "DATASET OFFLINE"
    )
    render_brand_header(active_page, pill)

    if ds_err:
        st.warning(f"Dataset loader notice: {ds_err}")

    if active_page == "OVERVIEW":
        _render_overview_page(dataset, entries, ds_meta)
    elif active_page == "NEW INSPECTION":
        _render_new_inspection_page(dataset, project_root)
    elif active_page == "VISUAL INSPECTION WORKSPACE":
        _render_workspace_page(dataset, entries)
    elif active_page == "COMPONENT EXPLORER":
        _render_component_explorer_page(dataset, entries)
    elif active_page == "REPORTS":
        _render_reports_page(entries, project_root)
    elif active_page == "SYSTEM INFORMATION":
        _render_system_info_page(dataset, project_root)


if __name__ == "__main__":
    main()
