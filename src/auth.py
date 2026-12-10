"""Session-based authentication helpers and login UI."""

from __future__ import annotations

from typing import Any

import streamlit as st

from src.db import authenticate


def get_current_user() -> dict[str, Any] | None:
    """Return the authenticated user dict from session state, if any."""
    return st.session_state.get("auth_user")


def is_admin() -> bool:
    """Return True if the current user has the admin_ark role."""
    user = get_current_user()
    return bool(user and user.get("role") == "admin_ark")


def logout_user() -> None:
    """Clear authentication state and rerun."""
    st.session_state.pop("auth_user", None)
    st.rerun()


def render_sidebar_user() -> None:
    """Display active user info and logout button in the sidebar."""
    user = get_current_user()
    if not user:
        return

    role_label = "Koordinator ARK" if user["role"] == "admin_ark" else "Anak Lapangan"
    with st.sidebar:
        st.divider()
        st.markdown(f"**{user['nama']}**")
        st.caption(f"Peran: {role_label}")
        if user.get("wilayah_tugas"):
            st.caption(f"Wilayah: {user['wilayah_tugas']}")
        if st.button("Keluar", width="stretch", key="btn_logout"):
            logout_user()


def render_login_page() -> None:
    """Render centered login form with sidebar hidden."""
    st.html(
        """
        <style>
        section[data-testid="stSidebar"],
        [data-testid="stSidebarCollapsedControl"],
        [data-testid="collapsedControl"] {
            display: none !important;
        }
        </style>
        """
    )
    _, col, _ = st.columns([1, 1.4, 1])
    with col:
        st.markdown("## Monitoring PERISAI & BPU")
        st.caption("KSA / ARK BPJS Ketenagakerjaan — Koordinasi Anak Lapangan & Kepling")

        with st.form("login_form", clear_on_submit=False):
            username = st.text_input("Username", placeholder="Masukkan username")
            password = st.text_input("Password", type="password", placeholder="Masukkan password")
            submitted = st.form_submit_button("Masuk", type="primary", width="stretch")

        if submitted:
            user = authenticate(username, password)
            if user:
                st.session_state["auth_user"] = user
                st.rerun()
            else:
                st.error("Username atau password salah.")
