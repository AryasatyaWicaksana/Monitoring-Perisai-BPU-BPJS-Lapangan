"""Parser and sync utilities for the BPJS ARK master Google Sheet."""

from __future__ import annotations

import re
import urllib.request
from pathlib import Path
from typing import Any

import pandas as pd

DEFAULT_SPREADSHEET_ID = "19VA0pqnPwffn8lZnhLRCYLitEO4qjU3jMC4akGejl3o"
TARGET_KECAMATAN_SHEETS = ("MEDAN POLONIA", "MEDAN AMPLAS", "MEDAN LABUHAN")

BASE_DIR = Path(__file__).resolve().parent.parent
SEED_XLSX_PATH = BASE_DIR / "data" / "master_seed.xlsx"


def _clean_str(val: Any) -> str:
    """Convert cell values (including float IDs) to clean stripped strings."""
    if val is None or (isinstance(val, float) and pd.isna(val)) or pd.isna(val):
        return ""
    if isinstance(val, float):
        if val.is_integer():
            return str(int(val))
        return str(val).strip()
    text = str(val).strip()
    return "" if text.lower() in {"nan", "none", "nat"} else text


def _clean_phone(val: Any) -> str:
    """Normalize Indonesian phone numbers (prepend 0 if starting with 8)."""
    raw = _clean_str(val)
    if not raw:
        return ""
    if raw.isdigit() and raw.startswith("8") and len(raw) >= 9:
        return "0" + raw
    return raw


def _clean_nik(val: Any) -> str:
    """Normalize NIK values without scientific notation or trailing .0."""
    if val is None or (isinstance(val, float) and pd.isna(val)) or pd.isna(val):
        return ""
    if isinstance(val, (int, float)):
        return f"{int(val)}"
    raw = str(val).strip()
    if raw.lower() in {"nan", "none", ""}:
        return ""
    if re.fullmatch(r"\d+\.0+", raw):
        return raw.split(".", 1)[0]
    return raw


def _clean_int(val: Any) -> int | None:
    """Parse integer metric safely, returning None when absent or non-numeric."""
    if val is None or (isinstance(val, float) and pd.isna(val)) or pd.isna(val):
        return None
    if isinstance(val, (int, float)):
        return int(val)
    text = str(val).strip()
    if not text or text.lower() in {"nan", "none", "-"}:
        return None
    try:
        return int(float(text))
    except ValueError:
        return None


def _clean_bool(val: Any) -> int:
    """Parse boolean contact status into 1 (sudah) or 0 (belum)."""
    if val is None or pd.isna(val):
        return 0
    if isinstance(val, bool):
        return 1 if val else 0
    if isinstance(val, (int, float)):
        return 1 if val != 0 else 0
    text = str(val).strip().lower()
    if text in {"true", "1", "1.0", "ya", "yes", "sudah", "✓", "✔"}:
        return 1
    try:
        return 1 if float(text) != 0.0 else 0
    except ValueError:
        return 0


def _split_wilayah(kode_wilayah: str, fallback_kecamatan: str) -> tuple[str, str, str]:
    """Parse 'KECAMATAN-KELURAHAN-LINGKUNGAN' into (kecamatan, kelurahan, lingkungan)."""
    parts = [p.strip() for p in kode_wilayah.split("-") if p.strip()]
    if len(parts) >= 3:
        kecamatan = parts[0].title()
        lingkungan = f"Lingkungan {parts[-1]}" if not parts[-1].lower().startswith("lingkungan") else parts[-1]
        kelurahan = " - ".join(parts[1:-1]).title()
        return kecamatan, kelurahan, lingkungan
    if len(parts) == 2:
        return parts[0].title(), parts[1].title(), "-"
    return fallback_kecamatan.title(), "-", kode_wilayah or "-"


def _get_col(row: pd.Series, *candidates: str) -> Any:
    """Case-insensitive column lookup across slight header naming differences."""
    lower_map = {str(col).strip().lower(): col for col in row.index}
    for cand in candidates:
        key = cand.strip().lower()
        if key in lower_map:
            return row[lower_map[key]]
    return None


def _derive_status_perisai(kode_perisai: str, tk_aktif: int, jumlah_akuisisi: int, sudah_dihubungi: int) -> str:
    """Derive PERISAI status from code presence and acquisition/active TK metrics."""
    if not kode_perisai:
        return "Belum Jadi PERISAI"
    if tk_aktif > 0 or jumlah_akuisisi > 0 or sudah_dihubungi == 1:
        return "Terdaftar & Aktif"
    return "Terdaftar Pasif"


def download_google_sheet_xlsx(
    spreadsheet_id: str = DEFAULT_SPREADSHEET_ID,
    dest_path: Path | None = None,
) -> Path:
    """Download a public/shared Google Sheet as an .xlsx file."""
    target = dest_path or SEED_XLSX_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id.strip()}/export?format=xlsx"
    urllib.request.urlretrieve(url, target)
    return target


def extract_spreadsheet_id(url_or_id: str) -> str:
    """Extract spreadsheet ID from a Google Sheets URL or return raw ID."""
    text = url_or_id.strip()
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", text)
    return match.group(1) if match else text


def parse_master_workbook(xlsx_path: Path) -> list[dict[str, Any]]:
    """Parse all 3 Kecamatan sheets from the master workbook into normalized dicts."""
    xl = pd.ExcelFile(xlsx_path)
    records: list[dict[str, Any]] = []

    for sheet_name in TARGET_KECAMATAN_SHEETS:
        if sheet_name not in xl.sheet_names:
            continue
        df = pd.read_excel(xlsx_path, sheet_name=sheet_name)
        for _, row in df.iterrows():
            no_val = _clean_int(_get_col(row, "No"))
            if no_val is None:
                continue

            kode_wilayah = _clean_str(_get_col(row, "Kepala Lingkungan", "KEPALA LINGKUNGAN"))
            if not kode_wilayah:
                continue

            kecamatan, kelurahan, lingkungan = _split_wilayah(kode_wilayah, sheet_name)
            pic_nama = " ".join(_clean_str(_get_col(row, "PIC/Pembina")).split())
            nama_kepling = _clean_str(_get_col(row, "NAMA KEPLING"))
            no_hp = _clean_phone(_get_col(row, "NO HP"))
            nik = _clean_nik(_get_col(row, "NIK"))
            email = _clean_str(_get_col(row, "EMAIL"))
            norek = _clean_str(_get_col(row, "NOREK"))
            kode_perisai = _clean_str(_get_col(row, "KODE PERISAI")).upper()
            sudah_dihubungi = _clean_bool(
                _get_col(row, "Sudah dihubungi", "sudah dihubungi", "Sudah Dihubungi")
            )
            jumlah_akuisisi = _clean_int(_get_col(row, "JUMLAH AKUSISI", "JUMLAH AKUISISI")) or 0
            tk_aktif_awal = _clean_int(_get_col(row, "TK AKTIF")) or 0
            tk_aktif_terbaru = _clean_int(_get_col(row, "TK Aktif Terbaru"))
            tk_aktif_effective = tk_aktif_terbaru if tk_aktif_terbaru is not None else tk_aktif_awal
            notes = _clean_str(
                _get_col(row, "Notes yang sudah dihubungi", "Notes dalam menghubungi", "Notes")
            )

            status_perisai = _derive_status_perisai(
                kode_perisai=kode_perisai,
                tk_aktif=tk_aktif_effective,
                jumlah_akuisisi=jumlah_akuisisi,
                sudah_dihubungi=sudah_dihubungi,
            )

            records.append(
                {
                    "kode_wilayah_kepling": kode_wilayah,
                    "kecamatan": kecamatan,
                    "kelurahan": kelurahan,
                    "lingkungan": lingkungan,
                    "pic_nama": pic_nama,
                    "nama_kepling": nama_kepling or "(Belum Terdata)",
                    "no_hp": no_hp,
                    "nik": nik,
                    "email": email,
                    "norek": norek,
                    "kode_perisai": kode_perisai,
                    "status_perisai": status_perisai,
                    "sudah_dihubungi": sudah_dihubungi,
                    "jumlah_akuisisi": jumlah_akuisisi,
                    "tk_aktif": tk_aktif_effective,
                    "notes": notes,
                }
            )
    return records
