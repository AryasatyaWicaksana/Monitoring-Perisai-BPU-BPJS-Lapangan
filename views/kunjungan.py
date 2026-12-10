"""Field visit log & input form page."""

from __future__ import annotations

from datetime import date

import streamlit as st

from src.auth import get_current_user, is_admin
from src.db import (
    AKTIVITAS_OPTIONS,
    KENDALA_OPTIONS,
    add_kunjungan,
    get_kepling_df,
    get_kunjungan_df,
)
from src.ui import page_header


def render() -> None:
    """Render visit logging form and visit history table with filters."""
    user = get_current_user()
    if not user:
        return

    page_header(
        "Log Kunjungan & Follow-up",
        "Catat hasil kontak/kunjungan Kepling agar status dihubungi dan progres BPU selalu terbarui.",
    )

    admin_mode = is_admin()
    kepling_df = get_kepling_df() if admin_mode else get_kepling_df(pic_user_id=int(user["id"]))
    kunjungan_df = get_kunjungan_df() if admin_mode else get_kunjungan_df(user_id=int(user["id"]))

    tab_tambah, tab_log = st.tabs(["Input Follow-up / Kunjungan Baru", "Riwayat Log Kunjungan"])

    with tab_tambah:
        if kepling_df.empty:
            st.warning("Belum ada data Kepling tersedia untuk dicatat.")
        else:
            kec_choices = ["Semua"] + sorted(kepling_df["kecamatan"].dropna().unique().tolist())
            filter_kec = st.selectbox("Filter Kecamatan (memudahkan pilih Kepling)", kec_choices)
            k_sub = (
                kepling_df
                if filter_kec == "Semua"
                else kepling_df[kepling_df["kecamatan"] == filter_kec]
            )
            kepling_map = {
                f"{r['kecamatan']} | {r['kelurahan']} - {r['lingkungan']} ({r['nama_kepling']})": int(r["id"])
                for _, r in k_sub.iterrows()
            }
            with st.form("add_visit_form", clear_on_submit=True):
                selected = st.selectbox("Kepling yang Dihubungi / Dikunjungi", list(kepling_map.keys()))
                c1, c2 = st.columns(2)
                tgl = c1.date_input("Tanggal", value=date.today())
                aktivitas = c2.selectbox("Jenis Aktivitas", AKTIVITAS_OPTIONS)

                c3, c4 = st.columns(2)
                prospek = c3.number_input("Jumlah Prospek BPU", min_value=0, step=1, value=0)
                bpu_baru = c4.number_input("Jumlah BPU Berhasil Daftar", min_value=0, step=1, value=0)

                kendala = st.selectbox("Kategori Kendala / Hasil", KENDALA_OPTIONS)
                catatan = st.text_area("Catatan Lapangan")

                if st.form_submit_button("Simpan Kunjungan", type="primary", width="stretch"):
                    add_kunjungan(
                        kepling_id=kepling_map[selected],
                        user_id=int(user["id"]),
                        tanggal=tgl,
                        jenis_aktivitas=aktivitas,
                        jumlah_prospek=int(prospek),
                        jumlah_bpu_baru=int(bpu_baru),
                        kategori_kendala=kendala,
                        catatan=catatan,
                    )
                    st.success("Follow-up / kunjungan berhasil dicatat.")
                    st.rerun()

    with tab_log:
        if kunjungan_df.empty:
            st.info("Belum ada data kunjungan tercatat dari aplikasi.")
        else:
            f1, f2, f3 = st.columns(3)
            kec_opts = ["Semua"] + sorted(kunjungan_df["kecamatan"].unique().tolist())
            kec_f = f1.selectbox("Filter Kecamatan", kec_opts)
            kendala_opts = ["Semua"] + sorted(kunjungan_df["kategori_kendala"].unique().tolist())
            kendala_f = f2.selectbox("Filter Kendala", kendala_opts)
            staff_opts = ["Semua"] + sorted(kunjungan_df["anak_lapangan"].unique().tolist())
            staff_f = f3.selectbox("Filter PIC / Anak Lapangan", staff_opts)

            filtered = kunjungan_df.copy()
            if kec_f != "Semua":
                filtered = filtered[filtered["kecamatan"] == kec_f]
            if kendala_f != "Semua":
                filtered = filtered[filtered["kategori_kendala"] == kendala_f]
            if staff_f != "Semua":
                filtered = filtered[filtered["anak_lapangan"] == staff_f]

            st.dataframe(
                filtered[
                    [
                        "tanggal",
                        "anak_lapangan",
                        "kecamatan",
                        "kelurahan",
                        "lingkungan",
                        "nama_kepling",
                        "jenis_aktivitas",
                        "jumlah_prospek",
                        "jumlah_bpu_baru",
                        "kategori_kendala",
                        "catatan",
                    ]
                ].rename(
                    columns={
                        "tanggal": "Tanggal",
                        "anak_lapangan": "PIC / Anak Lapangan",
                        "kecamatan": "Kecamatan",
                        "kelurahan": "Kelurahan",
                        "lingkungan": "Lingkungan",
                        "nama_kepling": "Kepling",
                        "jenis_aktivitas": "Aktivitas",
                        "jumlah_prospek": "Prospek",
                        "jumlah_bpu_baru": "BPU Baru",
                        "kategori_kendala": "Kendala",
                        "catatan": "Catatan",
                    }
                ),
                width="stretch",
                hide_index=True,
            )


render()
