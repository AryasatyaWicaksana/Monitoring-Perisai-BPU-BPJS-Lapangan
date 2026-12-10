"""Admin ARK main monitoring dashboard with colorful Altair charts and PDF export."""

from __future__ import annotations

from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from src.db import (
    DEFAULT_SPREADSHEET_ID,
    get_field_staff,
    get_followup_priority_df,
    get_kepling_df,
    get_kunjungan_df,
    sync_from_google_sheet,
)
from src.pdf_report import build_monitoring_pdf_bytes
from src.ui import page_header, render_client_download_button, render_kpi_grid, section_heading


def _chart_kecamatan_progress(df: pd.DataFrame) -> alt.Chart:
    """Grouped bar chart comparing contacted, uncontacted, and PERISAI-coded Kepling per Kecamatan."""
    agg = (
        df.assign(
            Sudah_Dihubungi=(df["sudah_dihubungi"] == 1).astype(int),
            Belum_Dihubungi=(df["sudah_dihubungi"] == 0).astype(int),
            Punya_Kode_PERISAI=(df["kode_perisai"] != "").astype(int),
        )
        .groupby("kecamatan", as_index=False)[
            ["Sudah_Dihubungi", "Belum_Dihubungi", "Punya_Kode_PERISAI"]
        ]
        .sum()
        .rename(
            columns={
                "Sudah_Dihubungi": "Sudah Dihubungi",
                "Belum_Dihubungi": "Belum Dihubungi",
                "Punya_Kode_PERISAI": "Punya Kode PERISAI",
            }
        )
    )
    melted = agg.melt(id_vars="kecamatan", var_name="Kategori", value_name="Jumlah")
    color_scale = alt.Scale(
        domain=["Sudah Dihubungi", "Belum Dihubungi", "Punya Kode PERISAI"],
        range=["#00875A", "#F43F5E", "#0284C7"],
    )
    return (
        alt.Chart(melted)
        .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
        .encode(
            x=alt.X("kecamatan:N", title="Kecamatan", axis=alt.Axis(labelAngle=0)),
            xOffset="Kategori:N",
            y=alt.Y("Jumlah:Q", title="Jumlah Kepling"),
            color=alt.Color("Kategori:N", scale=color_scale, legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["kecamatan:N", "Kategori:N", "Jumlah:Q"],
        )
        .properties(height=300)
        .configure_view(strokeWidth=0)
    )


def _chart_status_donut(df: pd.DataFrame) -> alt.Chart:
    """Donut chart showing distribution of PERISAI registration status."""
    counts = (
        df["status_perisai"]
        .value_counts()
        .rename_axis("Status")
        .reset_index(name="Jumlah")
    )
    total = counts["Jumlah"].sum() or 1
    counts["Persen"] = (counts["Jumlah"] / total * 100).round(1)
    color_scale = alt.Scale(
        domain=["Terdaftar & Aktif", "Terdaftar Pasif", "Belum Jadi PERISAI"],
        range=["#00875A", "#F59E0B", "#E11D48"],
    )
    return (
        alt.Chart(counts)
        .mark_arc(innerRadius=58, outerRadius=105, cornerRadius=4)
        .encode(
            theta=alt.Theta("Jumlah:Q"),
            color=alt.Color("Status:N", scale=color_scale, legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["Status:N", "Jumlah:Q", alt.Tooltip("Persen:Q", title="Persentase (%)")],
        )
        .properties(height=300)
        .configure_view(strokeWidth=0)
    )


def _chart_top_kelurahan(df: pd.DataFrame) -> alt.Chart:
    """Horizontal bar chart of top 10 Kelurahan by active TK count."""
    top_kel = (
        df.groupby("kelurahan", as_index=False)["total_bpu_baru"]
        .sum()
        .sort_values("total_bpu_baru", ascending=False)
        .head(10)
    )
    bars = (
        alt.Chart(top_kel)
        .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6)
        .encode(
            y=alt.Y("kelurahan:N", sort="-x", title=None),
            x=alt.X("total_bpu_baru:Q", title="Total TK Aktif"),
            color=alt.Color(
                "total_bpu_baru:Q",
                scale=alt.Scale(scheme="tealblues"),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("kelurahan:N", title="Kelurahan"),
                alt.Tooltip("total_bpu_baru:Q", title="TK Aktif"),
            ],
        )
    )
    labels = bars.mark_text(align="left", dx=5, fontWeight="bold", color="#0F172A").encode(
        text="total_bpu_baru:Q"
    )
    return (
        (bars + labels)
        .properties(height=310)
        .configure_view(strokeWidth=0)
    )


def _chart_pic_performance(staff_df: pd.DataFrame) -> alt.Chart:
    """Horizontal stacked bar chart of contacted vs uncontacted Kepling per PIC."""
    if staff_df.empty:
        return alt.Chart(pd.DataFrame({"PIC": [], "Status": [], "Jumlah": []})).mark_bar()

    perf = staff_df.copy()
    perf["Belum Dihubungi"] = (perf["jumlah_kepling"] - perf["sudah_dihubungi"]).clip(lower=0)
    perf = perf.sort_values(["sudah_dihubungi", "jumlah_kepling"], ascending=[False, False]).head(12)
    melted = perf[["nama", "sudah_dihubungi", "Belum Dihubungi"]].rename(
        columns={"sudah_dihubungi": "Sudah Dihubungi"}
    ).melt(id_vars="nama", var_name="Status", value_name="Jumlah")

    color_scale = alt.Scale(
        domain=["Sudah Dihubungi", "Belum Dihubungi"],
        range=["#0D9488", "#CBD5E1"],
    )
    return (
        alt.Chart(melted)
        .mark_bar(cornerRadius=3)
        .encode(
            y=alt.Y("nama:N", sort=perf["nama"].tolist(), title=None),
            x=alt.X("Jumlah:Q", title="Jumlah Kepling Pegangan"),
            color=alt.Color("Status:N", scale=color_scale, legend=alt.Legend(orient="bottom", title=None)),
            tooltip=[
                alt.Tooltip("nama:N", title="PIC"),
                alt.Tooltip("Status:N", title="Status"),
                alt.Tooltip("Jumlah:Q", title="Jumlah"),
            ],
        )
        .properties(height=310)
        .configure_view(strokeWidth=0)
    )


def render() -> None:
    """Render the colorful, responsive ARK coordinator dashboard."""
    all_kepling = get_kepling_df()
    kec_list = sorted(all_kepling["kecamatan"].dropna().unique().tolist()) if not all_kepling.empty else []

    page_header(
        "Dashboard Monitoring ARK & PERISAI",
        "Pemantauan kinerja PIC lapangan & Kepala Lingkungan untuk kepesertaan BPU BPJS Ketenagakerjaan.",
        badges=["Medan Polonia", "Medan Amplas", "Medan Labuhan", f"{len(all_kepling)} Lingkungan"],
    )

    # Top control bar (Filter + PDF Download + Google Sheet Sync)
    ctrl1, ctrl2, ctrl3 = st.columns([2.2, 1.4, 1.4])
    with ctrl1:
        selected_kec = st.selectbox(
            "Filter Wilayah Kecamatan",
            ["Semua (3 Kecamatan)"] + kec_list,
        )

    kepling_df = (
        all_kepling
        if selected_kec == "Semua (3 Kecamatan)"
        else all_kepling[all_kepling["kecamatan"] == selected_kec]
    )
    staff_df = get_field_staff(kecamatan=selected_kec)
    kunjungan_df = get_kunjungan_df(kecamatan=selected_kec)
    followup_df = get_followup_priority_df(kecamatan=selected_kec)

    with ctrl2:
        st.write("")
        pdf_bytes = build_monitoring_pdf_bytes(
            kepling_df=kepling_df,
            staff_df=staff_df,
            kunjungan_df=kunjungan_df,
            wilayah_label=selected_kec,
            periode_label=date.today().strftime("%B %Y"),
        )
        render_client_download_button(
            file_bytes=pdf_bytes,
            file_name=f"laporan_ark_{selected_kec.lower().replace(' ', '_')}_{date.today().isoformat()}.pdf",
            label="Unduh Laporan PDF",
            mime_type="application/pdf",
            button_id="dash_pdf_dl_btn",
        )
    with ctrl3:
        st.write("")
        if st.button("Sinkronkan Google Sheet", type="primary", width="stretch"):
            try:
                with st.spinner("Mengambil data terbaru dari Google Sheet..."):
                    stats = sync_from_google_sheet(DEFAULT_SPREADSHEET_ID)
                st.success(
                    f"Sync berhasil: {stats['total']} baris "
                    f"({stats['updated']} diperbarui, {stats['inserted']} baru)."
                )
                st.rerun()
            except Exception as exc:
                st.error(f"Gagal sinkronisasi: {exc}")

    # Colorful 4-card KPI Grid
    total_kepling = len(kepling_df)
    dihubungi_count = int((kepling_df["sudah_dihubungi"] == 1).sum()) if total_kepling else 0
    punya_kode_count = int((kepling_df["kode_perisai"] != "").sum()) if total_kepling else 0
    aktif_count = int((kepling_df["status_perisai"] == "Terdaftar & Aktif").sum()) if total_kepling else 0
    total_tk_aktif = int(kepling_df["tk_aktif"].sum()) if total_kepling else 0
    bpu_log_count = int(kepling_df["bpu_dari_log"].sum()) if total_kepling else 0
    belum_count = total_kepling - dihubungi_count

    pct_contacted = (dihubungi_count / total_kepling * 100) if total_kepling else 0.0
    pct_perisai = (punya_kode_count / total_kepling * 100) if total_kepling else 0.0

    render_kpi_grid(
        [
            {
                "label": "Kepling Sudah Dihubungi",
                "value": f"{dihubungi_count} / {total_kepling}",
                "sub": f"{pct_contacted:.1f}% terhubung",
                "accent": "#00875A",
                "pill_bg": "#ECFDF5",
                "pill_fg": "#047857",
            },
            {
                "label": "Punya Kode PERISAI",
                "value": f"{punya_kode_count} / {total_kepling}",
                "sub": f"{aktif_count} aktif ({pct_perisai:.1f}%)",
                "accent": "#0284C7",
                "pill_bg": "#E0F2FE",
                "pill_fg": "#0369A1",
            },
            {
                "label": "Total TK Aktif (BPU)",
                "value": f"{total_tk_aktif + bpu_log_count} TK",
                "sub": f"+{bpu_log_count} dari log app" if bpu_log_count else "Data master sheet",
                "accent": "#D97706",
                "pill_bg": "#FEF3C7",
                "pill_fg": "#B45309",
            },
            {
                "label": "Belum Dihubungi",
                "value": f"{belum_count} kepling",
                "sub": f"{len(followup_df)} prioritas follow-up",
                "accent": "#E11D48",
                "pill_bg": "#FFE4E6",
                "pill_fg": "#BE123C",
            },
        ]
    )

    # Row 1 of Charts (2 charts)
    c_row1_left, c_row1_right = st.columns([1.35, 1])
    with c_row1_left:
        section_heading("1. Progress Kontak & Kode PERISAI per Kecamatan")
        if not kepling_df.empty:
            st.altair_chart(_chart_kecamatan_progress(kepling_df), width="stretch")
        else:
            st.info("Belum ada data Kepling.")

    with c_row1_right:
        section_heading("2. Proporsi Status Keaktifan PERISAI")
        if not kepling_df.empty:
            st.altair_chart(_chart_status_donut(kepling_df), width="stretch")
        else:
            st.info("Belum ada data Kepling.")

    # Row 2 of Charts (2 charts -> total 4 charts!)
    c_row2_left, c_row2_right = st.columns(2)
    with c_row2_left:
        section_heading("3. Top 10 Kelurahan Berdasarkan TK Aktif")
        if not kepling_df.empty:
            st.altair_chart(_chart_top_kelurahan(kepling_df), width="stretch")
        else:
            st.info("Belum ada data kelurahan.")

    with c_row2_right:
        section_heading("4. Progress Follow-up per PIC / Anak Lapangan")
        if not staff_df.empty:
            st.altair_chart(_chart_pic_performance(staff_df), width="stretch")
        else:
            st.info("Belum ada data PIC.")

    st.divider()

    # Rekap Kecamatan Table
    section_heading("Rekap Progress per Kecamatan")
    if not all_kepling.empty:
        rekap_source = all_kepling if selected_kec == "Semua (3 Kecamatan)" else kepling_df
        rekap_kec = (
            rekap_source.assign(
                terdata=rekap_source["nama_kepling"] != "(Belum Terdata)",
                punya_kode=rekap_source["kode_perisai"] != "",
                punya_hp=rekap_source["no_hp"] != "",
            )
            .groupby("kecamatan", as_index=False)
            .agg(
                Total_Lingkungan=("id", "count"),
                Nama_Terdata=("terdata", "sum"),
                Ada_No_HP=("punya_hp", "sum"),
                Sudah_Dihubungi=("sudah_dihubungi", "sum"),
                Punya_Kode_PERISAI=("punya_kode", "sum"),
                Total_TK_Aktif=("tk_aktif", "sum"),
                Akuisisi_Sheet=("jumlah_akuisisi", "sum"),
            )
        )
        rekap_kec["% Dihubungi"] = (
            (rekap_kec["Sudah_Dihubungi"] / rekap_kec["Total_Lingkungan"]) * 100
        ).round(1)
        st.dataframe(
            rekap_kec.rename(
                columns={
                    "kecamatan": "Kecamatan",
                    "Total_Lingkungan": "Total Lingkungan",
                    "Nama_Terdata": "Nama Kepling Terisi",
                    "Ada_No_HP": "Ada No. HP",
                    "Sudah_Dihubungi": "Sudah Dihubungi",
                    "Punya_Kode_PERISAI": "Punya Kode PERISAI",
                    "Total_TK_Aktif": "TK Aktif",
                    "Akuisisi_Sheet": "Akuisisi (Sheet)",
                }
            ),
            width="stretch",
            hide_index=True,
        )

    tab_prioritas, tab_notes, tab_log = st.tabs(
        [
            f"Prioritas Follow-up ({len(followup_df)})",
            "Catatan / Notes Lapangan",
            f"Log Kunjungan App ({len(kunjungan_df)})",
        ]
    )

    with tab_prioritas:
        if followup_df.empty:
            st.success("Semua Kepling sudah dihubungi dan memiliki kode PERISAI.")
        else:
            tampil = followup_df[
                [
                    "kecamatan",
                    "kelurahan",
                    "lingkungan",
                    "nama_kepling",
                    "no_hp",
                    "pic_nama",
                    "sudah_dihubungi",
                    "status_perisai",
                    "notes",
                ]
            ].copy()
            tampil["sudah_dihubungi"] = tampil["sudah_dihubungi"].map({1: "Sudah", 0: "Belum"})
            st.dataframe(
                tampil.rename(
                    columns={
                        "kecamatan": "Kecamatan",
                        "kelurahan": "Kelurahan",
                        "lingkungan": "Lingkungan",
                        "nama_kepling": "Nama Kepling",
                        "no_hp": "No. HP",
                        "pic_nama": "PIC / Anak Lapangan",
                        "sudah_dihubungi": "Sudah Dihubungi",
                        "status_perisai": "Status PERISAI",
                        "notes": "Notes",
                    }
                ),
                width="stretch",
                hide_index=True,
            )

    with tab_notes:
        notes_df = kepling_df[kepling_df["notes"] != ""] if not kepling_df.empty else kepling_df
        if notes_df.empty:
            st.info("Belum ada catatan lapangan.")
        else:
            st.dataframe(
                notes_df[
                    [
                        "kecamatan",
                        "kelurahan",
                        "lingkungan",
                        "nama_kepling",
                        "pic_nama",
                        "kode_perisai",
                        "tk_aktif",
                        "notes",
                    ]
                ].rename(
                    columns={
                        "kecamatan": "Kecamatan",
                        "kelurahan": "Kelurahan",
                        "lingkungan": "Lingkungan",
                        "nama_kepling": "Nama Kepling",
                        "pic_nama": "PIC / Anak Lapangan",
                        "kode_perisai": "Kode PERISAI",
                        "tk_aktif": "TK Aktif",
                        "notes": "Catatan Lapangan",
                    }
                ),
                width="stretch",
                hide_index=True,
            )

    with tab_log:
        if kunjungan_df.empty:
            st.info("Belum ada input log kunjungan baru dari aplikasi. Gunakan menu Log Kunjungan atau halaman Lapangan.")
        else:
            st.dataframe(
                kunjungan_df[
                    [
                        "tanggal",
                        "anak_lapangan",
                        "kecamatan",
                        "nama_kepling",
                        "jenis_aktivitas",
                        "jumlah_bpu_baru",
                        "kategori_kendala",
                        "catatan",
                    ]
                ],
                width="stretch",
                hide_index=True,
            )


render()
