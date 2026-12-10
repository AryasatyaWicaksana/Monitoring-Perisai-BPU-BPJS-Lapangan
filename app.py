"""Root entrypoint & role-based router for the BPJS ARK - PERISAI Monitoring app."""

from __future__ import annotations

import streamlit as st

from src.auth import (
    get_current_user,
    is_admin,
    render_login_page,
    render_sidebar_user,
)
from src.db import init_db
from src.ui import inject_custom_css

st.set_page_config(
    page_title="Monitoring PERISAI & BPU | ARK FITRIYANI HASIBUAN BPJS Ketenagakerjaan",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed" if not st.session_state.get("auth_user") else "expanded",
)

init_db()
inject_custom_css()

user = get_current_user()
if not user:
    render_login_page()
else:
    if is_admin():
        pages = {
            "Monitoring Utama": [
                st.Page("views/dashboard.py", title="Dashboard ARK", url_path="dashboard", default=True),
                st.Page("views/bpu.py", title="Rekap BPU", url_path="bpu"),
                st.Page("views/laporan.py", title="Export Laporan", url_path="laporan"),
            ],
            "Operasional Lapangan": [
                st.Page("views/kepling.py", title="Data Kepling PERISAI", url_path="kepling"),
                st.Page("views/tim_lapangan.py", title="Tim Anak Lapangan", url_path="tim-lapangan"),
                st.Page("views/kunjungan.py", title="Log Kunjungan", url_path="kunjungan"),
            ],
        }
    else:
        pages = {
            "Menu Lapangan": [
                st.Page("views/lapangan.py", title="Beranda Lapangan", url_path="lapangan", default=True),
                st.Page("views/kunjungan.py", title="Log Kunjungan", url_path="kunjungan"),
                st.Page("views/kepling.py", title="Kepling Peganganku", url_path="kepling"),
            ]
        }

    nav = st.navigation(pages)
    render_sidebar_user()
    nav.run()

