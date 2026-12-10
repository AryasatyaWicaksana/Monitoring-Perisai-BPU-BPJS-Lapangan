"""Monthly BPU target vs realization tracking page."""

from __future__ import annotations

from datetime import date

import streamlit as st

from src.db import get_bpu_rekap_df, get_kepling_df, upsert_target_bpu
from src.ui import page_header


def render() -> None:
    """Render monthly BPU target tracking and arrears notes across the 3 Kecamatan."""
    page_header(
        "Rekap Kepesertaan BPU",
        "Monitoring target bulanan, TK Aktif dari master sheet, tambahan dari log aplikasi, dan BPU menunggak.",
    )

    all_kepling = get_kepling_df()
    kec_list = sorted(all_kepling["kecamatan"].dropna().unique().tolist()) if not all_kepling.empty else []

    today = date.today()
    month_options = [
        f"{today.year - (1 if today.month - i <= 0 else 0)}-{(today.month - i - 1) % 12 + 1:02d}"
        for i in range(6)
    ]

    f1, f2 = st.columns(2)
    bulan_dipilih = f1.selectbox("Periode (YYYY-MM)", month_options, index=0)
    selected_kec = f2.selectbox("Wilayah Kecamatan", ["Semua (3 Kecamatan)"] + kec_list)

    df = get_bpu_rekap_df(bulan_dipilih, kecamatan=selected_kec)

    if df.empty:
        st.info("Belum ada data Kepling.")
        return

    df["persen_capai"] = (
        (df["realisasi_bpu"] / df["target_bpu"].replace(0, 1)) * 100
    ).round(1)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Target BPU", f"{int(df['target_bpu'].sum())} TK")
    c2.metric("TK Aktif (Master Sheet)", f"{int(df['tk_aktif_master'].sum())} TK")
    c3.metric("Total Realisasi (Master + App)", f"{int(df['realisasi_bpu'].sum())} TK")
    c4.metric("Total BPU Menunggak", f"{int(df['bpu_menunggak'].sum())} TK")

    st.dataframe(
        df[
            [
                "kecamatan",
                "kelurahan",
                "lingkungan",
                "nama_kepling",
                "kode_perisai",
                "pic_nama",
                "target_bpu",
                "tk_aktif_master",
                "bpu_log_bulan",
                "realisasi_bpu",
                "persen_capai",
                "bpu_menunggak",
                "catatan_ark",
            ]
        ].rename(
            columns={
                "kecamatan": "Kecamatan",
                "kelurahan": "Kelurahan",
                "lingkungan": "Lingkungan",
                "nama_kepling": "Nama Kepling",
                "kode_perisai": "Kode PERISAI",
                "pic_nama": "PIC",
                "target_bpu": "Target",
                "tk_aktif_master": "TK Aktif Sheet",
                "bpu_log_bulan": "Tambahan App",
                "realisasi_bpu": "Total Realisasi",
                "persen_capai": "Capaian (%)",
                "bpu_menunggak": "Menunggak",
                "catatan_ark": "Catatan ARK",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    st.divider()
    with st.expander("Atur Target Bulanan & Update Jumlah Menunggak"):
        kepling_map = {
            f"{r['kecamatan']} | {r['kelurahan']} - {r['lingkungan']} ({r['nama_kepling']})": r
            for _, r in df.iterrows()
        }
        chosen = st.selectbox("Pilih Kepling", list(kepling_map.keys()))
        row = kepling_map[chosen]

        with st.form("update_target_form"):
            col_a, col_b = st.columns(2)
            target_val = col_a.number_input(
                "Target BPU Bulan Ini",
                min_value=1,
                step=1,
                value=int(row["target_bpu"]),
            )
            menunggak_val = col_b.number_input(
                "Jumlah BPU Menunggak / Lapsed",
                min_value=0,
                step=1,
                value=int(row["bpu_menunggak"]),
            )
            catatan = st.text_input("Catatan ARK", value=row["catatan_ark"] or "")

            if st.form_submit_button("Simpan Target", type="primary"):
                upsert_target_bpu(
                    kepling_id=int(row["kepling_id"]),
                    bulan_tahun=bulan_dipilih,
                    target_jumlah=int(target_val),
                    bpu_menunggak=int(menunggak_val),
                    catatan_ark=catatan,
                )
                st.success("Target dan catatan tunggakan berhasil diperbarui.")
                st.rerun()


render()
