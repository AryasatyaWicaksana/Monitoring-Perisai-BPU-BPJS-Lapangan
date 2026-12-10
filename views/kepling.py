"""Master Data Kepling (PERISAI) management page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.auth import get_current_user, is_admin
from src.db import (
    DEFAULT_SPREADSHEET_ID,
    STATUS_PERISAI_OPTIONS,
    get_field_staff,
    get_kepling_df,
    import_kepling_dataframe,
    sync_from_google_sheet,
    upsert_kepling,
)
from src.ui import page_header


def render() -> None:
    """Render Kepling master table, filters, edit form, and Google Sheet / CSV sync."""
    user = get_current_user()
    if not user:
        return

    page_header(
        "Data Kepling (PERISAI)",
        "Master data Kepala Lingkungan per Kecamatan, status dihubungi, kode PERISAI, dan PIC pembina.",
    )

    admin_mode = is_admin()
    df = get_kepling_df() if admin_mode else get_kepling_df(pic_user_id=int(user["id"]))

    # Filter bar
    f1, f2, f3, f4 = st.columns([2, 1.3, 1.3, 1.4])
    search = f1.text_input("Cari Nama / Lingkungan / Kode PERISAI", placeholder="Ketik kata kunci...")
    kec_opts = ["Semua"] + sorted(df["kecamatan"].dropna().unique().tolist()) if not df.empty else ["Semua"]
    kec_filter = f2.selectbox("Kecamatan", kec_opts)

    kel_source = df if kec_filter == "Semua" else df[df["kecamatan"] == kec_filter]
    kel_opts = ["Semua"] + sorted(kel_source["kelurahan"].dropna().unique().tolist()) if not kel_source.empty else ["Semua"]
    kel_filter = f3.selectbox("Kelurahan", kel_opts)
    hub_filter = f4.selectbox("Status Dihubungi", ["Semua", "Sudah", "Belum"])

    filtered = df.copy()
    if not filtered.empty:
        if search:
            q = search.lower()
            filtered = filtered[
                filtered["nama_kepling"].str.lower().str.contains(q, na=False)
                | filtered["lingkungan"].str.lower().str.contains(q, na=False)
                | filtered["kode_perisai"].str.lower().str.contains(q, na=False)
                | filtered["pic_nama"].str.lower().str.contains(q, na=False)
            ]
        if kec_filter != "Semua":
            filtered = filtered[filtered["kecamatan"] == kec_filter]
        if kel_filter != "Semua":
            filtered = filtered[filtered["kelurahan"] == kel_filter]
        if hub_filter == "Sudah":
            filtered = filtered[filtered["sudah_dihubungi"] == 1]
        elif hub_filter == "Belum":
            filtered = filtered[filtered["sudah_dihubungi"] == 0]

    st.caption(f"Menampilkan **{len(filtered)}** dari {len(df)} data Kepling.")
    if not filtered.empty:
        display_df = filtered[
            [
                "kecamatan",
                "kelurahan",
                "lingkungan",
                "nama_kepling",
                "no_hp",
                "sudah_dihubungi",
                "kode_perisai",
                "status_perisai",
                "tk_aktif",
                "pic_nama",
                "notes",
            ]
        ].copy()
        display_df["sudah_dihubungi"] = display_df["sudah_dihubungi"].map({1: "Sudah", 0: "Belum"})
        st.dataframe(
            display_df.rename(
                columns={
                    "kecamatan": "Kecamatan",
                    "kelurahan": "Kelurahan",
                    "lingkungan": "Lingkungan",
                    "nama_kepling": "Nama Kepling",
                    "no_hp": "No. HP",
                    "sudah_dihubungi": "Sudah Dihubungi",
                    "kode_perisai": "Kode PERISAI",
                    "status_perisai": "Status PERISAI",
                    "tk_aktif": "TK Aktif",
                    "pic_nama": "PIC / Pembina",
                    "notes": "Notes",
                }
            ),
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("Tidak ada data yang sesuai filter.")

    if not admin_mode:
        return

    st.divider()
    staff_df = get_field_staff()
    pic_options = {"-- Belum Ditentukan --": None}
    for _, r in staff_df.iterrows():
        pic_options[f"{r['nama']} ({r['wilayah_tugas']})"] = int(r["id"])

    tab_edit, tab_add, tab_sync = st.tabs(
        ["Edit / Update Status Kepling", "Tambah Kepling Baru", "Sinkronkan Google Sheet / CSV"]
    )

    with tab_edit:
        if df.empty:
            st.info("Belum ada data Kepling.")
        else:
            kepling_lookup = {
                f"{r['kecamatan']} | {r['kelurahan']} - {r['lingkungan']} ({r['nama_kepling']})": r
                for _, r in df.iterrows()
            }
            selected_k = st.selectbox("Pilih Kepling", list(kepling_lookup.keys()))
            row = kepling_lookup[selected_k]
            current_pic_id = None if pd.isna(row["pic_user_id"]) else int(row["pic_user_id"])
            pic_keys = list(pic_options.keys())
            default_pic_idx = next(
                (i for i, k in enumerate(pic_keys) if pic_options[k] == current_pic_id),
                0,
            )

            with st.form("edit_kepling_form"):
                c1, c2, c3 = st.columns(3)
                e_nama = c1.text_input("Nama Kepling*", value=row["nama_kepling"])
                e_hp = c2.text_input("No. HP / WhatsApp", value=row["no_hp"] or "")
                e_nik = c3.text_input("NIK", value=row["nik"] or "")

                c4, c5, c6 = st.columns(3)
                e_ling = c4.text_input("Lingkungan*", value=row["lingkungan"])
                e_kel = c5.text_input("Kelurahan*", value=row["kelurahan"])
                e_kec = c6.text_input("Kecamatan*", value=row["kecamatan"])

                c7, c8, c9, c10 = st.columns(4)
                e_status = c7.selectbox(
                    "Status PERISAI",
                    STATUS_PERISAI_OPTIONS,
                    index=STATUS_PERISAI_OPTIONS.index(row["status_perisai"]),
                )
                e_kode = c8.text_input("Kode PERISAI", value=row["kode_perisai"] or "")
                e_hub = c9.checkbox("Sudah Dihubungi", value=bool(row["sudah_dihubungi"]))
                e_tk = c10.number_input("TK Aktif", min_value=0, step=1, value=int(row["tk_aktif"]))

                e_pic = st.selectbox("PIC / Anak Lapangan", pic_keys, index=default_pic_idx)
                e_notes = st.text_area("Notes / Catatan Lapangan", value=row["notes"] or "")

                if st.form_submit_button("Simpan Perubahan", type="primary"):
                    upsert_kepling(
                        nama_kepling=e_nama,
                        no_hp=e_hp,
                        lingkungan=e_ling,
                        kelurahan=e_kel,
                        kecamatan=e_kec,
                        status_perisai=e_status,
                        kode_perisai=e_kode,
                        pic_user_id=pic_options[e_pic],
                        kepling_id=int(row["id"]),
                        nik=e_nik,
                        email=row["email"] or "",
                        norek=row["norek"] or "",
                        sudah_dihubungi=1 if e_hub else 0,
                        jumlah_akuisisi=int(row["jumlah_akuisisi"]),
                        tk_aktif=int(e_tk),
                        notes=e_notes,
                    )
                    st.success("Data Kepling berhasil diperbarui.")
                    st.rerun()

    with tab_add:
        with st.form("add_kepling_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            nama = c1.text_input("Nama Kepling*")
            no_hp = c2.text_input("No. HP / WhatsApp")
            c3, c4, c5 = st.columns(3)
            lingkungan = c3.text_input("Lingkungan*", placeholder="contoh: Lingkungan I")
            kelurahan = c4.text_input("Kelurahan*")
            kecamatan = c5.selectbox("Kecamatan*", ["Medan Polonia", "Medan Amplas", "Medan Labuhan"])
            c6, c7, c8 = st.columns(3)
            status = c6.selectbox("Status PERISAI", STATUS_PERISAI_OPTIONS)
            kode = c7.text_input("Kode PERISAI (opsional)")
            pic_label = c8.selectbox("PIC / Anak Lapangan", list(pic_options.keys()))

            if st.form_submit_button("Simpan Kepling", type="primary"):
                if not (nama.strip() and lingkungan.strip() and kelurahan.strip()):
                    st.error("Nama Kepling, Lingkungan, dan Kelurahan wajib diisi.")
                else:
                    upsert_kepling(
                        nama_kepling=nama,
                        no_hp=no_hp,
                        lingkungan=lingkungan,
                        kelurahan=kelurahan,
                        kecamatan=kecamatan,
                        status_perisai=status,
                        kode_perisai=kode,
                        pic_user_id=pic_options[pic_label],
                    )
                    st.success(f"Data Kepling '{nama}' berhasil ditambahkan.")
                    st.rerun()

    with tab_sync:
        st.subheader("Sync Langsung dari Google Sheet Master")
        sheet_input = st.text_input(
            "URL atau ID Google Sheet",
            value=f"https://docs.google.com/spreadsheets/d/{DEFAULT_SPREADSHEET_ID}/edit",
        )
        if st.button("Tarik & Sinkronkan Sekarang", type="primary"):
            try:
                with st.spinner("Mengunduh & memproses 3 sheet kecamatan..."):
                    stats = sync_from_google_sheet(sheet_input)
                st.success(
                    f"Berhasil sinkronisasi {stats['total']} data "
                    f"({stats['updated']} diperbarui, {stats['inserted']} baru, "
                    f"{stats['new_pics']} PIC baru)."
                )
                st.rerun()
            except Exception as exc:
                st.error(f"Gagal sinkronisasi: {exc}")

        st.divider()
        st.subheader("Atau Upload CSV / Excel Manual")
        uploaded = st.file_uploader("Pilih file CSV / Excel", type=["csv", "xlsx"])
        if uploaded is not None and st.button("Proses Import Manual"):
            try:
                up_df = (
                    pd.read_csv(uploaded)
                    if uploaded.name.lower().endswith(".csv")
                    else pd.read_excel(uploaded)
                )
                count = import_kepling_dataframe(up_df)
                st.success(f"Berhasil mengimpor {count} data Kepling.")
                st.rerun()
            except Exception as exc:
                st.error(f"Gagal import: {exc}")


render()
