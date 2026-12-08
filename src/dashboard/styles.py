"""Custom dark industrial CSS styling and semantic status colors for CADVISION AI."""

from __future__ import annotations

STATUS_COLORS: dict[str, str] = {
    "PRESENT": "#22C55E",
    "ABSENT": "#EF4444",
    "UNCERTAIN": "#F59E0B",
    "UNOBSERVABLE": "#64748B",
    "NOT_IN_MASK": "#475569",
}

STATUS_BG_COLORS: dict[str, str] = {
    "PRESENT": "rgba(34, 197, 94, 0.14)",
    "ABSENT": "rgba(239, 68, 68, 0.16)",
    "UNCERTAIN": "rgba(245, 158, 11, 0.16)",
    "UNOBSERVABLE": "rgba(100, 116, 139, 0.18)",
    "NOT_IN_MASK": "rgba(71, 85, 105, 0.18)",
}


def get_industrial_css() -> str:
    """Return custom CSS for the dark industrial CADVISION AI theme."""
    return """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap');

:root {
    --bg-primary: #0B0F17;
    --bg-surface: #131A26;
    --bg-surface-elevated: #192233;
    --border-subtle: #243044;
    --accent-blue: #3B82F6;
    --accent-cyan: #06B6D4;
    --text-primary: #F1F5F9;
    --text-secondary: #94A3B8;
    --status-present: #22C55E;
    --status-absent: #EF4444;
    --status-uncertain: #F59E0B;
    --status-muted: #64748B;
}

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--text-primary);
}

.stApp {
    background: radial-gradient(circle at top right, #111A2B 0%, #0B0F17 45%, #080B12 100%);
}

/* Hide default Streamlit footer and top deploy clutter while preserving sidebar toggle */
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
[data-testid="stDeployButton"] {display: none;}
header[data-testid="stHeader"] {
    background: rgba(11, 15, 23, 0.72);
    backdrop-filter: blur(8px);
}

/* Sidebar styling */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0E1420 0%, #0A0E17 100%);
    border-right: 1px solid var(--border-subtle);
}

section[data-testid="stSidebar"] .stRadio > div {
    gap: 0.35rem;
}

section[data-testid="stSidebar"] .stRadio label {
    background: rgba(19, 26, 38, 0.6);
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 0.55rem 0.85rem;
    transition: all 0.18s ease;
}

section[data-testid="stSidebar"] .stRadio label:hover {
    border-color: rgba(6, 182, 212, 0.45);
    background: rgba(25, 34, 51, 0.9);
}

/* Brand Header Banner */
.cadvision-topbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: linear-gradient(135deg, #131A26 0%, #162238 100%);
    border: 1px solid #263650;
    border-left: 4px solid #06B6D4;
    border-radius: 12px;
    padding: 1rem 1.4rem;
    margin-bottom: 1.2rem;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
}

.cadvision-brand-title {
    font-size: 1.45rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    color: #F8FAFC;
    margin: 0;
}

.cadvision-brand-sub {
    font-size: 0.84rem;
    color: #94A3B8;
    margin-top: 0.2rem;
}

.cadvision-pill {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.74rem;
    padding: 0.28rem 0.68rem;
    border-radius: 999px;
    background: rgba(6, 182, 212, 0.14);
    border: 1px solid rgba(6, 182, 212, 0.4);
    color: #67E8F9;
}

/* Graphite Cards & KPIs */
.kpi-card {
    background: var(--bg-surface);
    border: 1px solid var(--border-subtle);
    border-radius: 12px;
    padding: 0.95rem 1.05rem;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.28);
    height: 100%;
}

.kpi-label {
    font-size: 0.74rem;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--text-secondary);
    margin-bottom: 0.35rem;
}

.kpi-value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.7rem;
    font-weight: 700;
    line-height: 1.1;
}

.kpi-sub {
    font-size: 0.76rem;
    color: #64748B;
    margin-top: 0.35rem;
}

.panel-card {
    background: var(--bg-surface);
    border: 1px solid var(--border-subtle);
    border-radius: 12px;
    padding: 1.1rem 1.25rem;
    margin-bottom: 1rem;
}

.section-heading {
    font-size: 1.02rem;
    font-weight: 600;
    color: #E2E8F0;
    letter-spacing: 0.02em;
    margin-bottom: 0.6rem;
    border-bottom: 1px solid #1E293B;
    padding-bottom: 0.4rem;
}

/* Status Badges */
.status-badge {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.74rem;
    font-weight: 600;
    padding: 0.18rem 0.58rem;
    border-radius: 6px;
    letter-spacing: 0.04em;
}

.notice-box {
    background: rgba(59, 130, 246, 0.10);
    border: 1px solid rgba(59, 130, 246, 0.35);
    border-radius: 10px;
    padding: 0.85rem 1rem;
    font-size: 0.86rem;
    color: #CBD5E1;
    margin-bottom: 0.9rem;
}

.warn-box {
    background: rgba(245, 158, 11, 0.10);
    border: 1px solid rgba(245, 158, 11, 0.40);
    border-radius: 10px;
    padding: 0.85rem 1rem;
    font-size: 0.86rem;
    color: #FDE68A;
    margin-bottom: 0.9rem;
}

/* Buttons & Inputs */
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #2563EB 0%, #0891B2 100%);
    border: 1px solid #38BDF8;
    color: #FFFFFF;
    font-weight: 600;
    border-radius: 8px;
}

.stDownloadButton > button {
    background: #162238;
    border: 1px solid #2C4166;
    color: #E2E8F0;
    border-radius: 8px;
}

.stDownloadButton > button:hover {
    border-color: #06B6D4;
    color: #67E8F9;
}
</style>
"""
