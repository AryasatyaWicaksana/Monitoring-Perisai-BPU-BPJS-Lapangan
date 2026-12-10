"""Shared UI helpers for a colorful, lively, and responsive Streamlit interface."""

from __future__ import annotations

import base64
import html
from typing import Sequence

import streamlit as st


def inject_custom_css() -> None:
    """Inject vibrant theme CSS, colorful KPI accents, styled sidebar, and responsive breakpoints."""
    st.html(
        """
        <style>
        /* Main canvas background with subtle gradient */
        [data-testid="stAppViewContainer"] {
            background: linear-gradient(180deg, #EEF6F2 0%, #F8FAFC 45%, #F1F5F9 100%);
        }

        /* Top padding clears Streamlit fixed header + responsive container */
        [data-testid="stMainBlockContainer"],
        .block-container {
            padding-top: 4.5rem !important;
            padding-bottom: 2.5rem;
            max-width: 1320px;
        }

        /* Lively dark-emerald sidebar */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #064E3B 0%, #065F46 55%, #0F766E 100%);
            color: #ECFDF5;
        }
        section[data-testid="stSidebar"] * {
            color: #ECFDF5 !important;
        }
        section[data-testid="stSidebar"] a {
            border-radius: 8px;
            transition: background-color 0.15s ease;
        }
        section[data-testid="stSidebar"] a:hover {
            background-color: rgba(255, 255, 255, 0.12) !important;
        }
        section[data-testid="stSidebar"] button {
            background-color: rgba(255, 255, 255, 0.14) !important;
            border: 1px solid rgba(255, 255, 255, 0.28) !important;
            color: #FFFFFF !important;
        }
        section[data-testid="stSidebar"] button:hover {
            background-color: rgba(255, 255, 255, 0.24) !important;
        }

        /* Hero banner */
        .ark-hero {
            background: linear-gradient(135deg, #00875A 0%, #0D9488 55%, #0284C7 100%);
            color: #FFFFFF;
            padding: 1.35rem 1.6rem;
            border-radius: 16px;
            box-shadow: 0 10px 24px -10px rgba(0, 135, 90, 0.45);
            margin-bottom: 1.1rem;
        }
        .ark-hero h1 {
            margin: 0;
            font-size: 1.65rem;
            font-weight: 700;
            color: #FFFFFF;
            line-height: 1.25;
        }
        .ark-hero p {
            margin: 0.4rem 0 0;
            font-size: 0.94rem;
            color: rgba(255, 255, 255, 0.92);
        }
        .ark-badge-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
            margin-top: 0.75rem;
        }
        .ark-badge {
            display: inline-block;
            background: rgba(255, 255, 255, 0.18);
            border: 1px solid rgba(255, 255, 255, 0.3);
            color: #FFFFFF;
            font-size: 0.78rem;
            font-weight: 600;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
        }

        /* Colorful KPI grid */
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.9rem;
            margin: 0.5rem 0 1.2rem;
        }
        .kpi-card {
            background: #FFFFFF;
            border-radius: 14px;
            padding: 1rem 1.1rem;
            border: 1px solid #E2E8F0;
            border-top: 4px solid var(--accent, #00875A);
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }
        .kpi-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 8px 18px rgba(15, 23, 42, 0.08);
        }
        .kpi-label {
            font-size: 0.8rem;
            font-weight: 600;
            color: #475569;
            text-transform: uppercase;
            letter-spacing: 0.03em;
        }
        .kpi-value {
            font-size: 1.65rem;
            font-weight: 800;
            color: #0F172A;
            margin: 0.28rem 0;
            line-height: 1.15;
        }
        .kpi-sub {
            display: inline-block;
            font-size: 0.78rem;
            font-weight: 600;
            padding: 0.18rem 0.55rem;
            border-radius: 999px;
            background: var(--pill-bg, #ECFDF5);
            color: var(--pill-fg, #047857);
        }

        /* Native st.metric cards for secondary pages */
        div[data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #00875A;
            padding: 14px 16px;
            border-radius: 12px;
            box-shadow: 0 3px 10px rgba(15, 23, 42, 0.04);
        }

        /* Section cards */
        .section-title {
            font-size: 1.05rem;
            font-weight: 700;
            color: #0F172A;
            margin: 0.2rem 0 0.6rem;
            padding-left: 0.55rem;
            border-left: 4px solid #0D9488;
        }

        /* Client-side Blob download button */
        .ark-dl-btn {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 100%;
            min-height: 2.5rem;
            box-sizing: border-box;
            background: linear-gradient(135deg, #00875A, #0D9488);
            color: #FFFFFF !important;
            border: none;
            border-radius: 8px;
            padding: 0.5rem 1rem;
            font-size: 0.92rem;
            font-weight: 600;
            cursor: pointer;
            text-decoration: none;
            box-shadow: 0 3px 8px rgba(0, 135, 90, 0.25);
        }
        .ark-dl-btn:hover {
            filter: brightness(1.06);
        }

        /* Styled tabs */
        button[data-baseweb="tab"] {
            border-radius: 8px 8px 0 0 !important;
            font-weight: 600 !important;
        }
        button[data-baseweb="tab"][aria-selected="true"] {
            color: #00875A !important;
        }

        /* Responsive tablet (<= 1024px) */
        @media (max-width: 1024px) {
            .kpi-grid {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            div[data-testid="stHorizontalBlock"] {
                flex-wrap: wrap !important;
                gap: 0.75rem !important;
            }
            div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
                min-width: 260px !important;
                flex: 1 1 46% !important;
            }
        }

        /* Responsive mobile (<= 640px) */
        @media (max-width: 640px) {
            [data-testid="stMainBlockContainer"],
            .block-container {
                padding-left: 0.85rem;
                padding-right: 0.85rem;
                padding-top: 4rem !important;
            }
            .ark-hero {
                padding: 1rem 1.1rem;
                border-radius: 12px;
            }
            .ark-hero h1 {
                font-size: 1.28rem;
            }
            .kpi-grid {
                grid-template-columns: 1fr;
                gap: 0.7rem;
            }
            .kpi-value {
                font-size: 1.4rem;
            }
            div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
                min-width: 100% !important;
                flex: 1 1 100% !important;
            }
        }
        </style>
        """
    )


def page_header(
    title: str,
    subtitle: str,
    badges: Sequence[str] = (),
) -> None:
    """Render a vibrant gradient hero header with optional status badges."""
    safe_title = html.escape(title)
    safe_sub = html.escape(subtitle)
    badges_html = ""
    if badges:
        pills = "".join(f'<span class="ark-badge">{html.escape(b)}</span>' for b in badges)
        badges_html = f'<div class="ark-badge-row">{pills}</div>'

    st.html(
        f'<div class="ark-hero"><h1>{safe_title}</h1><p>{safe_sub}</p>{badges_html}</div>'
    )


def render_kpi_grid(cards: Sequence[dict[str, str]]) -> None:
    """Render a responsive 4-column colorful KPI card grid."""
    items_html: list[str] = []
    for card in cards:
        accent = card.get("accent", "#00875A")
        pill_bg = card.get("pill_bg", "#ECFDF5")
        pill_fg = card.get("pill_fg", "#047857")
        label = html.escape(card["label"])
        value = html.escape(card["value"])
        sub = html.escape(card.get("sub", ""))
        items_html.append(
            f'<div class="kpi-card" style="--accent: {accent}; --pill-bg: {pill_bg}; --pill-fg: {pill_fg};">'
            f'<div class="kpi-label">{label}</div>'
            f'<div class="kpi-value">{value}</div>'
            f'<span class="kpi-sub">{sub}</span>'
            f"</div>"
        )
    st.html(f'<div class="kpi-grid">{"".join(items_html)}</div>')


def section_heading(title: str) -> None:
    """Render a styled section heading with left teal accent bar."""
    st.html(f'<div class="section-title">{html.escape(title)}</div>')


def render_client_download_button(
    file_bytes: bytes,
    file_name: str,
    label: str,
    mime_type: str = "application/pdf",
    button_id: str = "dl_btn",
) -> None:
    """Download file via client-side Blob URL on explicit click to avoid IDM interception."""
    b64 = base64.b64encode(file_bytes).decode("ascii")
    safe_name = html.escape(file_name)
    safe_label = html.escape(label)
    safe_id = html.escape(button_id)
    safe_mime = html.escape(mime_type)
    st.html(
        f"""
        <button id="{safe_id}" class="ark-dl-btn" type="button">{safe_label}</button>
        <script>
        (function() {{
            const btn = document.getElementById("{safe_id}");
            if (!btn) return;
            btn.addEventListener("click", function() {{
                const byteChars = atob("{b64}");
                const byteNums = new Array(byteChars.length);
                for (let i = 0; i < byteChars.length; i++) {{
                    byteNums[i] = byteChars.charCodeAt(i);
                }}
                const blob = new Blob([new Uint8Array(byteNums)], {{ type: "{safe_mime}" }});
                const url = URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = "{safe_name}";
                document.body.appendChild(a);
                a.click();
                a.remove();
                setTimeout(() => URL.revokeObjectURL(url), 3000);
            }});
        }})();
        </script>
        """,
        unsafe_allow_javascript=True,
    )
