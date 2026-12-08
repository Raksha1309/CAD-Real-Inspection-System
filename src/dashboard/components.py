"""Reusable Streamlit UI components for CADVISION AI."""

from __future__ import annotations

import html
import streamlit as st

from src.dashboard.styles import STATUS_BG_COLORS, STATUS_COLORS


def render_brand_header(active_page: str, dataset_status_pill: str) -> None:
    """Render the industrial CADVISION AI top banner."""
    st.markdown(
        f"""
        <div class="cadvision-topbar">
            <div>
                <div class="cadvision-brand-title">CADVISION AI</div>
                <div class="cadvision-brand-sub">
                    Industrial Component Inspection Platform &nbsp;·&nbsp; {html.escape(active_page)}
                </div>
            </div>
            <div>
                <span class="cadvision-pill">{html.escape(dataset_status_pill)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str | int, accent_color: str = "#F1F5F9", subtitle: str = "") -> None:
    """Render a styled dark graphite KPI card."""
    sub_html = f'<div class="kpi-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{html.escape(label)}</div>
            <div class="kpi-value" style="color: {accent_color};">{html.escape(str(value))}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status_badge(status: str) -> str:
    """Return HTML span for a semantic inspection status badge."""
    fg = STATUS_COLORS.get(status, "#CBD5E1")
    bg = STATUS_BG_COLORS.get(status, "rgba(148, 163, 184, 0.16)")
    return (
        f'<span class="status-badge" style="color:{fg}; background:{bg}; '
        f'border:1px solid {fg};">{html.escape(status)}</span>'
    )


def render_status_legend() -> None:
    """Render compact horizontal status color legend."""
    badges = " ".join(
        render_status_badge(st_name)
        for st_name in ["PRESENT", "ABSENT", "UNCERTAIN", "UNOBSERVABLE", "NOT_IN_MASK"]
    )
    st.markdown(
        f'<div class="panel-card" style="padding:0.65rem 1rem;">'
        f'<span style="color:#94A3B8; font-size:0.8rem; margin-right:0.75rem;">STATUS LEGEND:</span>'
        f'{badges}</div>',
        unsafe_allow_html=True,
    )
