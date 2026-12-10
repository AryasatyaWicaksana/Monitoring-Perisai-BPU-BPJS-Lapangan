"""SQLite database layer, schema initialization, Google Sheet sync, and queries."""

from __future__ import annotations

import hashlib
import hmac
import io
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

from src.gsheet_sync import (
    DEFAULT_SPREADSHEET_ID,
    SEED_XLSX_PATH,
    download_google_sheet_xlsx,
    extract_spreadsheet_id,
    parse_master_workbook,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "bpjs_perisai.db"

STATUS_PERISAI_OPTIONS = [
    "Terdaftar & Aktif",
    "Terdaftar Pasif",
    "Belum Jadi PERISAI",
]

AKTIVITAS_OPTIONS = [
    "Telepon / WhatsApp Follow-up",
    "Kunjungan Lapangan",
    "Pendampingan Aktivasi PERISAI",
    "Pendampingan Daftar BPU",
    "Reminder Iuran / Tunggakan",
]

KENDALA_OPTIONS = [
    "Tidak Ada Kendala",
    "Telepon / WA Belum Direspon",
    "Nomor Tidak Aktif / Tidak Terdaftar WA",
    "Kendala Aplikasi / Aktivasi PERISAI",
    "Warga Ragu / Respons Rendah",
    "Kendala NIK / Data KTP",
    "Kepling Menolak / Sibuk",
    "Iuran Menunggak / Lapsed",
]


def _hash_password(password: str, salt: str | None = None) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256."""
    actual_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        actual_salt.encode("utf-8"),
        100_000,
    ).hex()
    return f"{actual_salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored salt$digest string."""
    if "$" not in stored_hash:
        return False
    salt, expected = stored_hash.split("$", 1)
    candidate = _hash_password(password, salt).split("$", 1)[1]
    return hmac.compare_digest(candidate, expected)


def _make_username(full_name: str, existing_usernames: set[str]) -> str:
    """Generate a unique lowercase login username from a PIC full name."""
    tokens = re.findall(r"[a-zA-Z0-9]+", full_name.lower())
    base = tokens[0] if tokens else "petugas"
    candidate = base
    suffix = 2
    while candidate in existing_usernames:
        candidate = f"{base}{suffix}"
        suffix += 1
    existing_usernames.add(candidate)
    return candidate


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with foreign keys and Row factory enabled."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _create_schema(conn: sqlite3.Connection) -> None:
    """Create normalized application tables."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT NOT NULL,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('admin_ark', 'anak_lapangan')),
            no_hp TEXT DEFAULT '',
            wilayah_tugas TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS kepling (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kode_wilayah_kepling TEXT NOT NULL UNIQUE,
            nama_kepling TEXT NOT NULL,
            nik TEXT DEFAULT '',
            no_hp TEXT DEFAULT '',
            email TEXT DEFAULT '',
            norek TEXT DEFAULT '',
            lingkungan TEXT NOT NULL,
            kelurahan TEXT NOT NULL,
            kecamatan TEXT NOT NULL,
            status_perisai TEXT NOT NULL,
            kode_perisai TEXT DEFAULT '',
            sudah_dihubungi INTEGER NOT NULL DEFAULT 0,
            jumlah_akuisisi INTEGER NOT NULL DEFAULT 0,
            tk_aktif INTEGER NOT NULL DEFAULT 0,
            notes TEXT DEFAULT '',
            pic_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            terakhir_dikunjungi TEXT DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS kunjungan (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kepling_id INTEGER NOT NULL REFERENCES kepling(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            tanggal TEXT NOT NULL,
            jenis_aktivitas TEXT NOT NULL,
            jumlah_prospek INTEGER NOT NULL DEFAULT 0,
            jumlah_bpu_baru INTEGER NOT NULL DEFAULT 0,
            kategori_kendala TEXT NOT NULL DEFAULT 'Tidak Ada Kendala',
            catatan TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS target_bpu (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kepling_id INTEGER NOT NULL REFERENCES kepling(id) ON DELETE CASCADE,
            bulan_tahun TEXT NOT NULL,
            target_jumlah INTEGER NOT NULL DEFAULT 10,
            bpu_menunggak INTEGER NOT NULL DEFAULT 0,
            catatan_ark TEXT DEFAULT '',
            UNIQUE (kepling_id, bulan_tahun)
        );
        """
    )


def init_db() -> None:
    """Initialize database schema and seed from master_seed.xlsx if needed."""
    with get_conn() as conn:
        cols = [
            row["name"]
            for row in conn.execute("PRAGMA table_info(kepling)").fetchall()
        ]
        # Rebuild if migrating from the initial placeholder schema without master columns
        if cols and "kode_wilayah_kepling" not in cols:
            conn.executescript(
                """
                DROP TABLE IF EXISTS target_bpu;
                DROP TABLE IF EXISTS kunjungan;
                DROP TABLE IF EXISTS kepling;
                DROP TABLE IF EXISTS users;
                """
            )

        _create_schema(conn)

        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if user_count == 0:
            conn.execute(
                """
                INSERT INTO users (nama, username, password_hash, role, no_hp, wilayah_tugas)
                VALUES (?, ?, ?, 'admin_ark', '', 'Medan Polonia, Medan Amplas, Medan Labuhan')
                """,
                ("Koordinator ARK (Magang)", "admin", _hash_password("admin123")),
            )

    kepling_count = 0
    with get_conn() as conn:
        kepling_count = conn.execute("SELECT COUNT(*) FROM kepling").fetchone()[0]

    if kepling_count == 0 and SEED_XLSX_PATH.exists():
        records = parse_master_workbook(SEED_XLSX_PATH)
        sync_master_records(records)


def sync_master_records(records: list[dict[str, Any]]) -> dict[str, int]:
    """Upsert parsed master records into users and kepling tables without wiping visit logs."""
    if not records:
        return {"total": 0, "inserted": 0, "updated": 0, "new_pics": 0}

    # Collect kecamatan coverage per PIC
    pic_wilayah: dict[str, set[str]] = {}
    for rec in records:
        pic_name = rec.get("pic_nama", "").strip()
        if pic_name:
            pic_wilayah.setdefault(pic_name, set()).add(rec["kecamatan"])

    inserted = 0
    updated = 0
    new_pics = 0

    with get_conn() as conn:
        existing_users = conn.execute("SELECT id, nama, username FROM users").fetchall()
        user_by_name = {row["nama"].strip().lower(): int(row["id"]) for row in existing_users}
        existing_usernames = {row["username"].strip().lower() for row in existing_users}

        for pic_name, kec_set in sorted(pic_wilayah.items()):
            wilayah_str = ", ".join(sorted(kec_set))
            key = pic_name.lower()
            if key not in user_by_name:
                username = _make_username(pic_name, existing_usernames)
                cur = conn.execute(
                    """
                    INSERT INTO users (nama, username, password_hash, role, wilayah_tugas)
                    VALUES (?, ?, ?, 'anak_lapangan', ?)
                    """,
                    (pic_name, username, _hash_password("lapangan123"), wilayah_str),
                )
                user_by_name[key] = int(cur.lastrowid)
                new_pics += 1
            else:
                conn.execute(
                    "UPDATE users SET wilayah_tugas = ? WHERE id = ?",
                    (wilayah_str, user_by_name[key]),
                )

        existing_kepling = {
            row["kode_wilayah_kepling"]: int(row["id"])
            for row in conn.execute("SELECT id, kode_wilayah_kepling FROM kepling").fetchall()
        }

        for rec in records:
            pic_id = user_by_name.get(rec["pic_nama"].strip().lower())
            kode_wilayah = rec["kode_wilayah_kepling"]
            params = (
                rec["nama_kepling"],
                rec["nik"],
                rec["no_hp"],
                rec["email"],
                rec["norek"],
                rec["lingkungan"],
                rec["kelurahan"],
                rec["kecamatan"],
                rec["status_perisai"],
                rec["kode_perisai"],
                rec["sudah_dihubungi"],
                rec["jumlah_akuisisi"],
                rec["tk_aktif"],
                rec["notes"],
                pic_id,
            )
            if kode_wilayah in existing_kepling:
                conn.execute(
                    """
                    UPDATE kepling
                    SET nama_kepling = ?, nik = ?, no_hp = ?, email = ?, norek = ?,
                        lingkungan = ?, kelurahan = ?, kecamatan = ?, status_perisai = ?,
                        kode_perisai = ?, sudah_dihubungi = ?, jumlah_akuisisi = ?,
                        tk_aktif = ?, notes = ?, pic_user_id = ?
                    WHERE id = ?
                    """,
                    (*params, existing_kepling[kode_wilayah]),
                )
                updated += 1
            else:
                conn.execute(
                    """
                    INSERT INTO kepling (
                        kode_wilayah_kepling, nama_kepling, nik, no_hp, email, norek,
                        lingkungan, kelurahan, kecamatan, status_perisai, kode_perisai,
                        sudah_dihubungi, jumlah_akuisisi, tk_aktif, notes, pic_user_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (kode_wilayah, *params),
                )
                inserted += 1

    return {
        "total": len(records),
        "inserted": inserted,
        "updated": updated,
        "new_pics": new_pics,
    }


def sync_from_google_sheet(url_or_id: str = DEFAULT_SPREADSHEET_ID) -> dict[str, int]:
    """Download latest Google Sheet workbook and sync all 3 Kecamatan sheets."""
    sheet_id = extract_spreadsheet_id(url_or_id)
    xlsx_path = download_google_sheet_xlsx(sheet_id, SEED_XLSX_PATH)
    records = parse_master_workbook(xlsx_path)
    return sync_master_records(records)


def authenticate(username: str, password: str) -> dict[str, Any] | None:
    """Return user dict if credentials match, otherwise None."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE LOWER(username) = LOWER(?)",
            (username.strip(),),
        ).fetchone()
    if not row or not verify_password(password, row["password_hash"]):
        return None
    user = dict(row)
    user.pop("password_hash", None)
    return user


def get_field_staff(kecamatan: str | None = None) -> pd.DataFrame:
    """Return all field staff (anak_lapangan) along with Kepling & TK metrics."""
    where_kec = ""
    params: tuple[Any, ...] = ()
    if kecamatan and kecamatan != "Semua (3 Kecamatan)":
        where_kec = "AND k.kecamatan = ?"
        params = (kecamatan,)

    with get_conn() as conn:
        df = pd.read_sql_query(
            f"""
            SELECT
                u.id,
                u.nama,
                u.username,
                u.no_hp,
                u.wilayah_tugas,
                COUNT(DISTINCT k.id) AS jumlah_kepling,
                COALESCE(SUM(DISTINCT_CHECK.sudah_dihubungi), 0) AS sudah_dihubungi,
                COALESCE(SUM(CASE WHEN k.kode_perisai != '' THEN 1 ELSE 0 END), 0) AS punya_kode_perisai,
                COALESCE(SUM(k.tk_aktif), 0) AS total_tk_aktif,
                COALESCE(SUM(k.jumlah_akuisisi), 0) AS total_akuisisi_sheet,
                COALESCE(V.total_kunjungan, 0) AS total_kunjungan,
                COALESCE(V.bpu_dari_log, 0) AS bpu_dari_log,
                V.kunjungan_terakhir
            FROM users u
            LEFT JOIN kepling k ON k.pic_user_id = u.id {where_kec}
            LEFT JOIN (
                SELECT id, sudah_dihubungi FROM kepling
            ) AS DISTINCT_CHECK ON DISTINCT_CHECK.id = k.id
            LEFT JOIN (
                SELECT
                    user_id,
                    COUNT(*) AS total_kunjungan,
                    COALESCE(SUM(jumlah_bpu_baru), 0) AS bpu_dari_log,
                    MAX(tanggal) AS kunjungan_terakhir
                FROM kunjungan
                GROUP BY user_id
            ) V ON V.user_id = u.id
            WHERE u.role = 'anak_lapangan'
            GROUP BY u.id
            HAVING jumlah_kepling > 0 OR ? = ''
            ORDER BY total_tk_aktif DESC, sudah_dihubungi DESC, u.nama ASC
            """,
            conn,
            params=(*params, "" if not where_kec else kecamatan),
        )
    return df


def create_field_staff(nama: str, username: str, password: str, no_hp: str, wilayah: str) -> None:
    """Register a new field staff account."""
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO users (nama, username, password_hash, role, no_hp, wilayah_tugas)
            VALUES (?, ?, ?, 'anak_lapangan', ?, ?)
            """,
            (nama.strip(), username.strip().lower(), _hash_password(password), no_hp.strip(), wilayah.strip()),
        )


def get_kepling_df(
    pic_user_id: int | None = None,
    kecamatan: str | None = None,
) -> pd.DataFrame:
    """Return Kepling master list joined with PIC name and logged BPU visits."""
    conditions: list[str] = []
    params: list[Any] = []
    if pic_user_id is not None:
        conditions.append("k.pic_user_id = ?")
        params.append(pic_user_id)
    if kecamatan and kecamatan != "Semua (3 Kecamatan)":
        conditions.append("k.kecamatan = ?")
        params.append(kecamatan)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    query = f"""
        SELECT
            k.id,
            k.kode_wilayah_kepling,
            k.nama_kepling,
            k.nik,
            k.no_hp,
            k.email,
            k.norek,
            k.lingkungan,
            k.kelurahan,
            k.kecamatan,
            k.status_perisai,
            k.kode_perisai,
            k.sudah_dihubungi,
            k.jumlah_akuisisi,
            k.tk_aktif,
            k.notes,
            k.pic_user_id,
            COALESCE(u.nama, 'Belum Ditentukan') AS pic_nama,
            k.terakhir_dikunjungi,
            COALESCE(SUM(v.jumlah_bpu_baru), 0) AS bpu_dari_log,
            (k.tk_aktif + COALESCE(SUM(v.jumlah_bpu_baru), 0)) AS total_bpu_baru,
            COUNT(v.id) AS total_kunjungan
        FROM kepling k
        LEFT JOIN users u ON u.id = k.pic_user_id
        LEFT JOIN kunjungan v ON v.kepling_id = k.id
        {where_clause}
        GROUP BY k.id
        ORDER BY k.kecamatan ASC, k.kelurahan ASC, k.id ASC
    """
    with get_conn() as conn:
        return pd.read_sql_query(query, conn, params=tuple(params))


def upsert_kepling(
    nama_kepling: str,
    no_hp: str,
    lingkungan: str,
    kelurahan: str,
    kecamatan: str,
    status_perisai: str,
    kode_perisai: str,
    pic_user_id: int | None,
    kepling_id: int | None = None,
    nik: str = "",
    email: str = "",
    norek: str = "",
    sudah_dihubungi: int = 0,
    jumlah_akuisisi: int = 0,
    tk_aktif: int = 0,
    notes: str = "",
) -> None:
    """Insert or update a Kepling record."""
    kode_wilayah = f"{kecamatan.upper()}-{kelurahan.upper()}-{lingkungan.upper()}".strip("-")
    with get_conn() as conn:
        if kepling_id is None:
            conn.execute(
                """
                INSERT INTO kepling (
                    kode_wilayah_kepling, nama_kepling, nik, no_hp, email, norek,
                    lingkungan, kelurahan, kecamatan, status_perisai, kode_perisai,
                    sudah_dihubungi, jumlah_akuisisi, tk_aktif, notes, pic_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    kode_wilayah,
                    nama_kepling.strip(),
                    nik.strip(),
                    no_hp.strip(),
                    email.strip(),
                    norek.strip(),
                    lingkungan.strip(),
                    kelurahan.strip(),
                    kecamatan.strip(),
                    status_perisai,
                    kode_perisai.strip().upper(),
                    sudah_dihubungi,
                    jumlah_akuisisi,
                    tk_aktif,
                    notes.strip(),
                    pic_user_id,
                ),
            )
        else:
            conn.execute(
                """
                UPDATE kepling
                SET nama_kepling = ?, nik = ?, no_hp = ?, email = ?, norek = ?,
                    lingkungan = ?, kelurahan = ?, kecamatan = ?, status_perisai = ?,
                    kode_perisai = ?, sudah_dihubungi = ?, jumlah_akuisisi = ?,
                    tk_aktif = ?, notes = ?, pic_user_id = ?
                WHERE id = ?
                """,
                (
                    nama_kepling.strip(),
                    nik.strip(),
                    no_hp.strip(),
                    email.strip(),
                    norek.strip(),
                    lingkungan.strip(),
                    kelurahan.strip(),
                    kecamatan.strip(),
                    status_perisai,
                    kode_perisai.strip().upper(),
                    sudah_dihubungi,
                    jumlah_akuisisi,
                    tk_aktif,
                    notes.strip(),
                    pic_user_id,
                    kepling_id,
                ),
            )


def import_kepling_dataframe(df: pd.DataFrame) -> int:
    """Bulk import Kepling records from an uploaded CSV/Excel DataFrame."""
    required_cols = {"nama_kepling", "lingkungan", "kelurahan", "kecamatan"}
    normalized = {col.strip().lower(): col for col in df.columns}
    if not required_cols.issubset(normalized.keys()):
        missing = ", ".join(sorted(required_cols - set(normalized.keys())))
        raise ValueError(f"Kolom wajib belum lengkap: {missing}")

    with get_conn() as conn:
        users = conn.execute("SELECT id, nama FROM users WHERE role = 'anak_lapangan'").fetchall()
        pic_lookup = {row["nama"].strip().lower(): row["id"] for row in users}

        inserted = 0
        for _, row in df.iterrows():
            nama = str(row[normalized["nama_kepling"]]).strip()
            if not nama or nama.lower() == "nan":
                continue
            ling = str(row[normalized["lingkungan"]]).strip()
            kel = str(row[normalized["kelurahan"]]).strip()
            kec = str(row[normalized["kecamatan"]]).strip()
            status = (
                str(row[normalized["status_perisai"]]).strip()
                if "status_perisai" in normalized
                else "Belum Jadi PERISAI"
            )
            if status not in STATUS_PERISAI_OPTIONS:
                status = "Belum Jadi PERISAI"
            pic_name = (
                str(row[normalized["pic_nama"]]).strip().lower()
                if "pic_nama" in normalized
                else ""
            )
            kode_wilayah = f"{kec.upper()}-{kel.upper()}-{ling.upper()}"
            conn.execute(
                """
                INSERT INTO kepling (
                    kode_wilayah_kepling, nama_kepling, no_hp, lingkungan, kelurahan,
                    kecamatan, status_perisai, kode_perisai, pic_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(kode_wilayah_kepling) DO UPDATE SET
                    nama_kepling = excluded.nama_kepling,
                    no_hp = excluded.no_hp,
                    status_perisai = excluded.status_perisai,
                    kode_perisai = excluded.kode_perisai,
                    pic_user_id = excluded.pic_user_id
                """,
                (
                    kode_wilayah,
                    nama,
                    str(row[normalized["no_hp"]]).strip() if "no_hp" in normalized else "",
                    ling,
                    kel,
                    kec,
                    status,
                    str(row[normalized["kode_perisai"]]).strip() if "kode_perisai" in normalized else "",
                    pic_lookup.get(pic_name),
                ),
            )
            inserted += 1
        return inserted


def add_kunjungan(
    kepling_id: int,
    user_id: int,
    tanggal: date,
    jenis_aktivitas: str,
    jumlah_prospek: int,
    jumlah_bpu_baru: int,
    kategori_kendala: str,
    catatan: str,
) -> None:
    """Record a field visit and update the Kepling's contact & last-visited status."""
    tgl_str = tanggal.isoformat()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO kunjungan (
                kepling_id, user_id, tanggal, jenis_aktivitas,
                jumlah_prospek, jumlah_bpu_baru, kategori_kendala, catatan
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                kepling_id,
                user_id,
                tgl_str,
                jenis_aktivitas,
                jumlah_prospek,
                jumlah_bpu_baru,
                kategori_kendala,
                catatan.strip(),
            ),
        )
        conn.execute(
            """
            UPDATE kepling
            SET sudah_dihubungi = 1,
                terakhir_dikunjungi = CASE
                    WHEN terakhir_dikunjungi IS NULL OR terakhir_dikunjungi < ? THEN ?
                    ELSE terakhir_dikunjungi
                END,
                notes = CASE WHEN ? != '' THEN ? ELSE notes END
            WHERE id = ?
            """,
            (tgl_str, tgl_str, catatan.strip(), catatan.strip(), kepling_id),
        )


def get_kunjungan_df(user_id: int | None = None, kecamatan: str | None = None) -> pd.DataFrame:
    """Return visit logs joined with Kepling and field staff details."""
    conditions: list[str] = []
    params: list[Any] = []
    if user_id is not None:
        conditions.append("v.user_id = ?")
        params.append(user_id)
    if kecamatan and kecamatan != "Semua (3 Kecamatan)":
        conditions.append("k.kecamatan = ?")
        params.append(kecamatan)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    query = f"""
        SELECT
            v.id,
            v.tanggal,
            k.nama_kepling,
            k.lingkungan,
            k.kelurahan,
            k.kecamatan,
            u.nama AS anak_lapangan,
            v.jenis_aktivitas,
            v.jumlah_prospek,
            v.jumlah_bpu_baru,
            v.kategori_kendala,
            v.catatan
        FROM kunjungan v
        JOIN kepling k ON k.id = v.kepling_id
        JOIN users u ON u.id = v.user_id
        {where_clause}
        ORDER BY v.tanggal DESC, v.id DESC
    """
    with get_conn() as conn:
        return pd.read_sql_query(query, conn, params=tuple(params))


def get_bpu_rekap_df(bulan_tahun: str, kecamatan: str | None = None) -> pd.DataFrame:
    """Return monthly BPU target vs master TK Aktif + app realization per Kepling."""
    where_kec = ""
    params: list[Any] = [bulan_tahun, bulan_tahun, bulan_tahun]
    if kecamatan and kecamatan != "Semua (3 Kecamatan)":
        where_kec = "WHERE k.kecamatan = ?"
        params.append(kecamatan)

    with get_conn() as conn:
        return pd.read_sql_query(
            f"""
            SELECT
                k.id AS kepling_id,
                k.nama_kepling,
                k.lingkungan,
                k.kelurahan,
                k.kecamatan,
                k.status_perisai,
                k.kode_perisai,
                COALESCE(u.nama, 'Belum Ditentukan') AS pic_nama,
                COALESCE(t.target_jumlah, 10) AS target_bpu,
                k.tk_aktif AS tk_aktif_master,
                k.jumlah_akuisisi AS akuisisi_master,
                COALESCE(SUM(CASE WHEN strftime('%Y-%m', v.tanggal) = ? THEN v.jumlah_bpu_baru ELSE 0 END), 0) AS bpu_log_bulan,
                (k.tk_aktif + COALESCE(SUM(CASE WHEN strftime('%Y-%m', v.tanggal) = ? THEN v.jumlah_bpu_baru ELSE 0 END), 0)) AS realisasi_bpu,
                COALESCE(t.bpu_menunggak, 0) AS bpu_menunggak,
                COALESCE(t.catatan_ark, '') AS catatan_ark
            FROM kepling k
            LEFT JOIN users u ON u.id = k.pic_user_id
            LEFT JOIN target_bpu t ON t.kepling_id = k.id AND t.bulan_tahun = ?
            LEFT JOIN kunjungan v ON v.kepling_id = k.id
            {where_kec}
            GROUP BY k.id
            ORDER BY realisasi_bpu DESC, k.kecamatan ASC, k.kelurahan ASC
            """,
            conn,
            params=tuple(params),
        )


def upsert_target_bpu(
    kepling_id: int,
    bulan_tahun: str,
    target_jumlah: int,
    bpu_menunggak: int,
    catatan_ark: str,
) -> None:
    """Set or update monthly BPU target and arrears count for a Kepling."""
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO target_bpu (kepling_id, bulan_tahun, target_jumlah, bpu_menunggak, catatan_ark)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(kepling_id, bulan_tahun) DO UPDATE SET
                target_jumlah = excluded.target_jumlah,
                bpu_menunggak = excluded.bpu_menunggak,
                catatan_ark = excluded.catatan_ark
            """,
            (kepling_id, bulan_tahun, target_jumlah, bpu_menunggak, catatan_ark.strip()),
        )


def get_followup_priority_df(kecamatan: str | None = None) -> pd.DataFrame:
    """Return Kepling needing follow-up: not yet contacted or missing PERISAI code."""
    df = get_kepling_df(kecamatan=kecamatan)
    if df.empty:
        return df

    cutoff = (date.today() - timedelta(days=14)).isoformat()
    mask = (
        (df["sudah_dihubungi"] == 0)
        | (df["kode_perisai"] == "")
        | (df["terakhir_dikunjungi"].notna() & (df["terakhir_dikunjungi"] < cutoff))
    )
    return df.loc[mask].sort_values(
        by=["sudah_dihubungi", "kecamatan", "kelurahan", "nama_kepling"],
        ascending=[True, True, True, True],
    )


def df_to_excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    """Serialize multiple DataFrames into an in-memory .xlsx workbook."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            df.to_excel(writer, index=False, sheet_name=sheet_name[:31])
    return buf.getvalue()
