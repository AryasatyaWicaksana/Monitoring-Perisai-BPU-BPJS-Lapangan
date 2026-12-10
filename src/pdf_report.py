"""PDF report generator for ARK - PERISAI & BPU monitoring."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd
from fpdf import FPDF


def _safe_text(val: Any, max_len: int | None = None) -> str:
    """Convert any value to Latin-1-safe printable text for core PDF fonts."""
    text = "" if val is None or (isinstance(val, float) and pd.isna(val)) else str(val)
    text = " ".join(text.split())
    # Core Helvetica supports Latin-1; replace unsupported Unicode safely
    text = text.encode("latin-1", "replace").decode("latin-1")
    if max_len and len(text) > max_len:
        return text[: max_len - 3] + "..."
    return text


class _ArkReportPDF(FPDF):
    """Custom A4 PDF layout with branded header and page footer."""

    def __init__(self, wilayah_label: str, periode_label: str) -> None:
        super().__init__(orientation="L", unit="mm", format="A4")
        self.wilayah_label = wilayah_label
        self.periode_label = periode_label
        self.set_auto_page_break(auto=True, margin=14)

    def header(self) -> None:
        self.set_fill_color(0, 135, 90)
        self.rect(0, 0, 297, 22, style="F")
        self.set_xy(10, 4)
        self.set_font("Helvetica", "B", 13)
        self.set_text_color(255, 255, 255)
        self.cell(0, 6, "LAPORAN MONITORING PERISAI & KEPESERTAAN BPU", ln=True)
        self.set_x(10)
        self.set_font("Helvetica", "", 9)
        self.cell(
            0,
            5,
            _safe_text(
                f"KSA / ARK BPJS Ketenagakerjaan  |  Wilayah: {self.wilayah_label}  |  Periode: {self.periode_label}"
            ),
            ln=True,
        )
        self.set_text_color(15, 23, 42)
        self.ln(6)

    def footer(self) -> None:
        self.set_y(-11)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        printed_at = datetime.now().strftime("%d/%m/%Y %H:%M")
        self.cell(0, 6, f"Dicetak pada {printed_at}  |  Halaman {self.page_no()}/{{nb}}", align="R")


def _draw_section_title(pdf: _ArkReportPDF, title: str) -> None:
    """Draw a tinted section banner."""
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_fill_color(236, 253, 245)
    pdf.set_text_color(6, 78, 59)
    pdf.cell(0, 7, f"  {_safe_text(title)}", fill=True, ln=True)
    pdf.set_text_color(15, 23, 42)
    pdf.ln(2)


def _draw_table(
    pdf: _ArkReportPDF,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[int],
    alignments: list[str] | None = None,
) -> None:
    """Draw a styled table with repeating header on page breaks."""
    aligns = alignments or ["L"] * len(headers)

    def _render_header() -> None:
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.set_fill_color(13, 148, 136)
        pdf.set_text_color(255, 255, 255)
        for h, w, al in zip(headers, col_widths, aligns):
            pdf.cell(w, 7, _safe_text(h), border=1, align=al, fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(15, 23, 42)

    _render_header()
    for idx, row in enumerate(rows):
        if pdf.get_y() > 186:
            pdf.add_page()
            _render_header()
        fill = idx % 2 == 1
        pdf.set_fill_color(248, 250, 252) if fill else pdf.set_fill_color(255, 255, 255)
        for val, w, al in zip(row, col_widths, aligns):
            pdf.cell(w, 6, _safe_text(val), border=1, align=al, fill=fill)
        pdf.ln()
    pdf.ln(4)


def build_monitoring_pdf_bytes(
    kepling_df: pd.DataFrame,
    staff_df: pd.DataFrame,
    kunjungan_df: pd.DataFrame,
    wilayah_label: str = "Semua (3 Kecamatan)",
    periode_label: str = "-",
) -> bytes:
    """Generate a multi-section A4 landscape PDF report and return bytes."""
    pdf = _ArkReportPDF(wilayah_label=wilayah_label, periode_label=periode_label)
    pdf.alias_nb_pages()
    pdf.add_page()

    total_kepling = len(kepling_df)
    dihubungi = int((kepling_df["sudah_dihubungi"] == 1).sum()) if total_kepling else 0
    punya_kode = int((kepling_df["kode_perisai"] != "").sum()) if total_kepling else 0
    tk_aktif = int(kepling_df["tk_aktif"].sum()) if total_kepling else 0
    bpu_log = int(kepling_df["bpu_dari_log"].sum()) if total_kepling and "bpu_dari_log" in kepling_df else 0
    pct_hub = (dihubungi / total_kepling * 100) if total_kepling else 0.0
    pct_kode = (punya_kode / total_kepling * 100) if total_kepling else 0.0

    # KPI Summary boxes
    _draw_section_title(pdf, "1. Ringkasan Capaian Utama")
    kpi_items = [
        ("Total Lingkungan", f"{total_kepling} Kepling", (2, 132, 199)),
        ("Sudah Dihubungi", f"{dihubungi} ({pct_hub:.1f}%)", (0, 135, 90)),
        ("Punya Kode PERISAI", f"{punya_kode} ({pct_kode:.1f}%)", (217, 119, 6)),
        ("Total TK Aktif", f"{tk_aktif + bpu_log} TK", (13, 148, 136)),
    ]
    start_y = pdf.get_y()
    box_w = 66
    gap = 4.3
    for idx, (lbl, val, rgb) in enumerate(kpi_items):
        x = 10 + idx * (box_w + gap)
        pdf.set_fill_color(255, 255, 255)
        pdf.set_draw_color(203, 213, 225)
        pdf.rect(x, start_y, box_w, 16, style="DF")
        pdf.set_fill_color(*rgb)
        pdf.rect(x, start_y, box_w, 2.2, style="F")
        pdf.set_xy(x + 3, start_y + 3.5)
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(71, 85, 105)
        pdf.cell(box_w - 6, 4, lbl)
        pdf.set_xy(x + 3, start_y + 8.5)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(box_w - 6, 6, val)
    pdf.set_draw_color(148, 163, 184)
    pdf.set_y(start_y + 20)

    # Section 2: Rekap per Kecamatan
    _draw_section_title(pdf, "2. Rekap Progress per Kecamatan")
    if not kepling_df.empty:
        rekap_kec = (
            kepling_df.assign(
                punya_kode=kepling_df["kode_perisai"] != "",
                punya_hp=kepling_df["no_hp"] != "",
            )
            .groupby("kecamatan", as_index=False)
            .agg(
                total=("id", "count"),
                punya_hp=("punya_hp", "sum"),
                dihubungi=("sudah_dihubungi", "sum"),
                kode=("punya_kode", "sum"),
                tk=("tk_aktif", "sum"),
                akuisisi=("jumlah_akuisisi", "sum"),
            )
        )
        kec_rows = [
            [
                r["kecamatan"],
                str(r["total"]),
                str(r["punya_hp"]),
                str(r["dihubungi"]),
                f"{(r['dihubungi'] / r['total'] * 100) if r['total'] else 0:.1f}%",
                str(r["kode"]),
                str(r["tk"]),
                str(r["akuisisi"]),
            ]
            for _, r in rekap_kec.iterrows()
        ]
        _draw_table(
            pdf,
            ["Kecamatan", "Total Ling.", "Ada No HP", "Dihubungi", "% Dihubungi", "Kode PERISAI", "TK Aktif", "Akuisisi"],
            kec_rows,
            [58, 28, 28, 28, 30, 35, 35, 35],
            ["L", "R", "R", "R", "R", "R", "R", "R"],
        )

    # Section 3: Performa PIC / Anak Lapangan
    _draw_section_title(pdf, "3. Performa PIC / Anak Lapangan")
    if not staff_df.empty:
        pic_rows = [
            [
                _safe_text(r["nama"], 38),
                _safe_text(r["wilayah_tugas"], 34),
                str(int(r["jumlah_kepling"])),
                str(int(r["sudah_dihubungi"])),
                f"{(r['sudah_dihubungi'] / r['jumlah_kepling'] * 100) if r['jumlah_kepling'] else 0:.1f}%",
                str(int(r["punya_kode_perisai"])),
                str(int(r["total_tk_aktif"])),
                str(int(r["total_kunjungan"])),
            ]
            for _, r in staff_df.iterrows()
        ]
        _draw_table(
            pdf,
            ["Nama PIC", "Wilayah Kecamatan", "Pegangan", "Dihubungi", "% Hub", "Kode PERISAI", "TK Aktif", "Log App"],
            pic_rows,
            [72, 60, 24, 24, 22, 28, 25, 22],
            ["L", "L", "R", "R", "R", "R", "R", "R"],
        )

    # Section 4: Prioritas Follow-up (belum dihubungi)
    belum_df = kepling_df[kepling_df["sudah_dihubungi"] == 0] if not kepling_df.empty else kepling_df
    _draw_section_title(
        pdf,
        f"4. Daftar Kepling Belum Dihubungi (Menampilkan maks. 40 dari {len(belum_df)} data)",
    )
    if belum_df.empty:
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(0, 6, "Seluruh Kepling pada filter wilayah ini sudah dihubungi.", ln=True)
    else:
        follow_rows = [
            [
                _safe_text(r["kecamatan"], 18),
                _safe_text(r["kelurahan"], 22),
                _safe_text(r["lingkungan"], 16),
                _safe_text(r["nama_kepling"], 26),
                _safe_text(r["no_hp"] or "-", 16),
                _safe_text(r["pic_nama"], 26),
                _safe_text(r["notes"] or "-", 36),
            ]
            for _, r in belum_df.head(40).iterrows()
        ]
        _draw_table(
            pdf,
            ["Kecamatan", "Kelurahan", "Lingkungan", "Nama Kepling", "No. HP", "PIC", "Notes"],
            follow_rows,
            [33, 38, 28, 46, 30, 46, 56],
        )

    # Section 5: Log Kunjungan Aplikasi (if any)
    if not kunjungan_df.empty:
        _draw_section_title(pdf, f"5. Log Kunjungan / Follow-up Terbaru ({len(kunjungan_df)} data)")
        log_rows = [
            [
                _safe_text(r["tanggal"], 12),
                _safe_text(r["anak_lapangan"], 26),
                _safe_text(r["kecamatan"], 18),
                _safe_text(r["nama_kepling"], 24),
                _safe_text(r["jenis_aktivitas"], 24),
                str(int(r["jumlah_bpu_baru"])),
                _safe_text(r["kategori_kendala"], 28),
            ]
            for _, r in kunjungan_df.head(30).iterrows()
        ]
        _draw_table(
            pdf,
            ["Tanggal", "PIC", "Kecamatan", "Kepling", "Aktivitas", "BPU Baru", "Kendala"],
            log_rows,
            [24, 48, 34, 44, 48, 22, 57],
            ["L", "L", "L", "L", "L", "R", "L"],
        )

    return bytes(pdf.output())
