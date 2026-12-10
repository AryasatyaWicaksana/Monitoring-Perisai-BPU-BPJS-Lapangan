"""PDF, Excel, and CSV export center for ARK reporting."""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from src.db import (
    df_to_excel_bytes,
    get_bpu_rekap_df,
    get_field_staff,
    get_kepling_df,
    get_kunjungan_df,
)
from src.pdf_report import build_monitoring_pdf_bytes
from src.ui import page_header, render_client_download_button, section_heading


def render() -> None:
    """Render report preview and PDF / Excel / CSV download buttons."""
    page_header(
        "Pusat Laporan & Export",
        "Unduh laporan resmi dalam format PDF, Excel (.xlsx), atau CSV untuk wilayah 3 kecamatan.",
        badges=["PDF Siap Cetak", "Excel Multi-Sheet", "CSV"],
    )

    all_kepling = get_kepling_df()
    kec_list = sorted(all_kepling["kecamatan"].dropna().unique().tolist()) if not all_kepling.empty else []

    c1, c2, c3 = st.columns(3)
    selected_kec = c1.selectbox("Filter Wilayah Kecamatan", ["Semua (3 Kecamatan)"] + kec_list)
    tgl_mulai = c2.date_input("Dari Tanggal (Log Kunjungan)", value=date.today() - timedelta(days=30))
    tgl_akhir = c3.date_input("Sampai Tanggal", value=date.today())

    bulan_ini = tgl_akhir.strftime("%Y-%m")
    kepling_df = get_kepling_df(kecamatan=selected_kec)
    staff_df = get_field_staff(kecamatan=selected_kec)
    bpu_df = get_bpu_rekap_df(bulan_ini, kecamatan=selected_kec)
    kunjungan_df = get_kunjungan_df(kecamatan=selected_kec)

    if not kunjungan_df.empty:
        kunjungan_filtered = kunjungan_df[
            (kunjungan_df["tanggal"] >= tgl_mulai.isoformat())
            & (kunjungan_df["tanggal"] <= tgl_akhir.isoformat())
        ]
    else:
        kunjungan_filtered = kunjungan_df

    rekap_kec = (
        kepling_df.assign(
            punya_kode=kepling_df["kode_perisai"] != "",
            nama_terdata=kepling_df["nama_kepling"] != "(Belum Terdata)",
        )
        .groupby("kecamatan", as_index=False)
        .agg(
            Total_Lingkungan=("id", "count"),
            Nama_Terdata=("nama_terdata", "sum"),
            Sudah_Dihubungi=("sudah_dihubungi", "sum"),
            Punya_Kode_PERISAI=("punya_kode", "sum"),
            TK_Aktif=("tk_aktif", "sum"),
        )
        if not kepling_df.empty
        else kepling_df
    )

    st.info(
        f"Siap ekspor (**{selected_kec}**): **{len(kepling_df)} Kepling**, "
        f"**{len(staff_df)} PIC/Anak Lapangan**, **{len(kunjungan_filtered)} Log Kunjungan**."
    )

    col_dl1, col_dl2, col_dl3 = st.columns(3)
    with col_dl1:
        if st.button("Siapkan Laporan PDF", type="primary", width="stretch"):
            st.session_state["report_pdf_ready"] = {
                "key": f"{selected_kec}|{tgl_mulai}|{tgl_akhir}",
                "bytes": build_monitoring_pdf_bytes(
                    kepling_df=kepling_df,
                    staff_df=staff_df,
                    kunjungan_df=kunjungan_filtered,
                    wilayah_label=selected_kec,
                    periode_label=f"{tgl_mulai.strftime('%d/%m/%Y')} - {tgl_akhir.strftime('%d/%m/%Y')}",
                ),
            }
    with col_dl2:
        if st.button("Siapkan Laporan Excel (.xlsx)", width="stretch"):
            st.session_state["report_xlsx_ready"] = {
                "key": f"{selected_kec}|{tgl_mulai}|{tgl_akhir}",
                "bytes": df_to_excel_bytes(
                    {
                        "Rekap Kecamatan": rekap_kec,
                        "Master Kepling": kepling_df,
                        "Performa PIC": staff_df,
                        "Rekap BPU Bulanan": bpu_df,
                        "Log Kunjungan": kunjungan_filtered,
                    }
                ),
            }
    with col_dl3:
        if st.button("Siapkan Master Kepling (.csv)", width="stretch"):
            st.session_state["report_csv_ready"] = {
                "key": f"{selected_kec}|{tgl_mulai}|{tgl_akhir}",
                "bytes": kepling_df.to_csv(index=False).encode("utf-8"),
            }

    current_key = f"{selected_kec}|{tgl_mulai}|{tgl_akhir}"
    dl_cols = st.columns(3)
    pdf_state = st.session_state.get("report_pdf_ready")
    if pdf_state and pdf_state.get("key") == current_key:
        with dl_cols[0]:
            render_client_download_button(
                file_bytes=pdf_state["bytes"],
                file_name=f"laporan_ark_perisai_{bulan_ini}.pdf",
                label="Unduh File PDF (.pdf)",
                mime_type="application/pdf",
                button_id="laporan_pdf_dl_btn",
            )

    xlsx_state = st.session_state.get("report_xlsx_ready")
    if xlsx_state and xlsx_state.get("key") == current_key:
        with dl_cols[1]:
            render_client_download_button(
                file_bytes=xlsx_state["bytes"],
                file_name=f"laporan_ark_perisai_{bulan_ini}.xlsx",
                label="Unduh File Excel (.xlsx)",
                mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                button_id="laporan_xlsx_dl_btn",
            )

    csv_state = st.session_state.get("report_csv_ready")
    if csv_state and csv_state.get("key") == current_key:
        with dl_cols[2]:
            render_client_download_button(
                file_bytes=csv_state["bytes"],
                file_name=f"master_kepling_{bulan_ini}.csv",
                label="Unduh File CSV (.csv)",
                mime_type="text/csv",
                button_id="laporan_csv_dl_btn",
            )

    st.divider()
    section_heading("Pratinjau Rekap per Kecamatan")
    st.dataframe(rekap_kec, width="stretch", hide_index=True)

    section_heading("Pratinjau Performa PIC / Anak Lapangan")
    st.dataframe(staff_df, width="stretch", hide_index=True)


render()
