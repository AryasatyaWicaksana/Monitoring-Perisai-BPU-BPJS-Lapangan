"""Mobile-friendly home page for field staff (PIC / Anak Lapangan)."""

from __future__ import annotations

from datetime import date

import streamlit as st

from src.auth import get_current_user
from src.db import (
    AKTIVITAS_OPTIONS,
    KENDALA_OPTIONS,
    add_kunjungan,
    get_kepling_df,
    get_kunjungan_df,
)
from src.ui import page_header, render_kpi_grid


def render() -> None:
    """Render the field staff workspace."""
    user = get_current_user()
    if not user:
        return

    page_header(
        f"Halo, {user['nama']}",
        "Pantau Kepling peganganmu dan catat hasil follow-up langsung dari lapangan.",
        badges=[user.get("wilayah_tugas") or "PIC Lapangan"],
    )

    kepling_df = get_kepling_df(pic_user_id=user["id"])
    kunjungan_df = get_kunjungan_df(user_id=user["id"])

    dihubungi = int((kepling_df["sudah_dihubungi"] == 1).sum()) if not kepling_df.empty else 0
    punya_kode = int((kepling_df["kode_perisai"] != "").sum()) if not kepling_df.empty else 0
    tk_aktif = int(kepling_df["tk_aktif"].sum()) if not kepling_df.empty else 0
    bpu_log = int(kunjungan_df["jumlah_bpu_baru"].sum()) if not kunjungan_df.empty else 0

    render_kpi_grid(
        [
            {
                "label": "Kepling Pegangan",
                "value": f"{len(kepling_df)} kepling",
                "sub": f"{dihubungi} sudah dihubungi",
                "accent": "#00875A",
                "pill_bg": "#ECFDF5",
                "pill_fg": "#047857",
            },
            {
                "label": "Punya Kode PERISAI",
                "value": f"{punya_kode} kepling",
                "sub": "Agen terdaftar",
                "accent": "#0284C7",
                "pill_bg": "#E0F2FE",
                "pill_fg": "#0369A1",
            },
            {
                "label": "Total TK Aktif",
                "value": f"{tk_aktif + bpu_log} TK",
                "sub": f"+{bpu_log} dari log app" if bpu_log else "Data master sheet",
                "accent": "#D97706",
                "pill_bg": "#FEF3C7",
                "pill_fg": "#B45309",
            },
            {
                "label": "Belum Dihubungi",
                "value": f"{len(kepling_df) - dihubungi} kepling",
                "sub": "Perlu follow-up",
                "accent": "#E11D48",
                "pill_bg": "#FFE4E6",
                "pill_fg": "#BE123C",
            },
        ]
    )

    st.divider()

    tab_lapor, tab_kepling, tab_riwayat = st.tabs(
        ["Catat Follow-up / Kunjungan", "Daftar Kepling Pegangan", "Riwayat Inputku"]
    )

    with tab_lapor:
        if kepling_df.empty:
            st.warning("Belum ada Kepling yang ditugaskan ke akunmu. Hubungi koordinator ARK.")
        else:
            kepling_map = {
                f"{row['kelurahan']} - {row['lingkungan']} | {row['nama_kepling']}": int(row["id"])
                for _, row in kepling_df.iterrows()
            }
            with st.form("quick_visit_form", clear_on_submit=True):
                selected_label = st.selectbox("Pilih Kepling", list(kepling_map.keys()))
                col_a, col_b = st.columns(2)
                tanggal = col_a.date_input("Tanggal", value=date.today())
                aktivitas = col_b.selectbox("Jenis Aktivitas", AKTIVITAS_OPTIONS)

                col_c, col_d = st.columns(2)
                prospek = col_c.number_input("Jumlah Prospek / Calon BPU", min_value=0, step=1, value=0)
                bpu_baru = col_d.number_input("Jumlah BPU Berhasil Daftar", min_value=0, step=1, value=0)

                kendala = st.selectbox("Kendala / Hasil Follow-up", KENDALA_OPTIONS)
                catatan = st.text_area("Catatan Singkat", placeholder="Contoh: Sudah ditelepon, minta dihubungi ulang besok.")
                submit = st.form_submit_button("Simpan Laporan", type="primary", width="stretch")

            if submit:
                add_kunjungan(
                    kepling_id=kepling_map[selected_label],
                    user_id=int(user["id"]),
                    tanggal=tanggal,
                    jenis_aktivitas=aktivitas,
                    jumlah_prospek=int(prospek),
                    jumlah_bpu_baru=int(bpu_baru),
                    kategori_kendala=kendala,
                    catatan=catatan,
                )
                st.success("Laporan berhasil disimpan dan status dihubungi otomatis terupdate!")
                st.rerun()

    with tab_kepling:
        if kepling_df.empty:
            st.info("Belum ada Kepling.")
        else:
            show_df = kepling_df[
                [
                    "kecamatan",
                    "kelurahan",
                    "lingkungan",
                    "nama_kepling",
                    "no_hp",
                    "sudah_dihubungi",
                    "kode_perisai",
                    "tk_aktif",
                    "notes",
                ]
            ].copy()
            show_df["sudah_dihubungi"] = show_df["sudah_dihubungi"].map({1: "Sudah", 0: "Belum"})
            st.dataframe(
                show_df.rename(
                    columns={
                        "kecamatan": "Kecamatan",
                        "kelurahan": "Kelurahan",
                        "lingkungan": "Lingkungan",
                        "nama_kepling": "Nama Kepling",
                        "no_hp": "No. HP",
                        "sudah_dihubungi": "Sudah Dihubungi",
                        "kode_perisai": "Kode PERISAI",
                        "tk_aktif": "TK Aktif",
                        "notes": "Notes",
                    }
                ),
                width="stretch",
                hide_index=True,
            )

    with tab_riwayat:
        if kunjungan_df.empty:
            st.info("Belum ada riwayat input.")
        else:
            st.dataframe(
                kunjungan_df[
                    [
                        "tanggal",
                        "nama_kepling",
                        "jenis_aktivitas",
                        "jumlah_prospek",
                        "jumlah_bpu_baru",
                        "kategori_kendala",
                        "catatan",
                    ]
                ],
                width="stretch",
                hide_index=True,
            )


render()
