"""Field staff (PIC/Pembina) performance & account management page."""

from __future__ import annotations

import streamlit as st

from src.db import create_field_staff, get_field_staff, get_kepling_df
from src.ui import page_header


def render() -> None:
    """Render PIC / Anak Lapangan monitoring table, chart, and registration form."""
    page_header(
        "Tim PIC / Anak Lapangan",
        "Pantau progres masing-masing PIC/Pembina di Medan Polonia, Medan Amplas, dan Medan Labuhan.",
    )

    all_kepling = get_kepling_df()
    kec_list = sorted(all_kepling["kecamatan"].dropna().unique().tolist()) if not all_kepling.empty else []
    selected_kec = st.selectbox(
        "Filter Wilayah Kecamatan",
        ["Semua (3 Kecamatan)"] + kec_list,
    )

    staff_df = get_field_staff(kecamatan=selected_kec)

    if staff_df.empty:
        st.info("Belum ada akun anak lapangan untuk filter tersebut.")
    else:
        staff_df["persen_dihubungi"] = (
            (staff_df["sudah_dihubungi"] / staff_df["jumlah_kepling"].replace(0, 1)) * 100
        ).round(1)
        st.dataframe(
            staff_df[
                [
                    "nama",
                    "username",
                    "wilayah_tugas",
                    "jumlah_kepling",
                    "sudah_dihubungi",
                    "persen_dihubungi",
                    "punya_kode_perisai",
                    "total_tk_aktif",
                    "total_akuisisi_sheet",
                    "total_kunjungan",
                ]
            ].rename(
                columns={
                    "nama": "Nama PIC / Anak Lapangan",
                    "username": "Username Login",
                    "wilayah_tugas": "Kecamatan",
                    "jumlah_kepling": "Kepling Pegangan",
                    "sudah_dihubungi": "Sudah Dihubungi",
                    "persen_dihubungi": "% Dihubungi",
                    "punya_kode_perisai": "Punya Kode PERISAI",
                    "total_tk_aktif": "Total TK Aktif",
                    "total_akuisisi_sheet": "Akuisisi Sheet",
                    "total_kunjungan": "Log App",
                }
            ),
            width="stretch",
            hide_index=True,
        )

        st.subheader("Perbandingan Kepling Dihubungi & TK Aktif per PIC")
        st.bar_chart(
            staff_df.set_index("nama")[["jumlah_kepling", "sudah_dihubungi", "punya_kode_perisai"]]
            .rename(
                columns={
                    "jumlah_kepling": "Total Kepling",
                    "sudah_dihubungi": "Sudah Dihubungi",
                    "punya_kode_perisai": "Punya Kode PERISAI",
                }
            )
        )

    st.divider()
    with st.expander("Tambah Akun Anak Lapangan Baru"):
        with st.form("create_staff_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            nama = c1.text_input("Nama Lengkap*")
            username = c2.text_input("Username Login*")
            c3, c4, c5 = st.columns(3)
            password = c3.text_input("Password*", type="password")
            no_hp = c4.text_input("No. HP")
            wilayah = c5.selectbox("Wilayah Tugas", ["Medan Polonia", "Medan Amplas", "Medan Labuhan"])

            if st.form_submit_button("Buat Akun", type="primary"):
                if not (nama.strip() and username.strip() and password):
                    st.error("Nama, username, dan password wajib diisi.")
                else:
                    try:
                        create_field_staff(nama, username, password, no_hp, wilayah)
                        st.success(f"Akun anak lapangan '{nama}' berhasil dibuat.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Gagal membuat akun (username mungkin sudah dipakai): {exc}")


render()
