# Monitoring Internal Aktivitas Lapangan & PERISAI Binaan Mentor
**Kecamatan Medan Amplas, Medan Labuhan, dan Medan Polonia — BPJS Ketenagakerjaan Cabang Medan Kota**

Aplikasi web *dashboard* internal berbasis **Python Streamlit + SQLite** yang dirancang untuk membantu koordinator/mentor di bidang **ARK (Account Representative Khusus)** memantau kinerja **Anak Lapangan** dalam membina **Kepling (Kepala Lingkungan)** sebagai agen **PERISAI** serta mengakuisisi peserta **BPU (Bukan Penerima Upah)** pada wilayah binaan **Kecamatan Medan Amplas, Medan Labuhan, dan Medan Polonia**.

---

## Fitur Utama

* **Dashboard Ringkasan Kinerja:** Menampilkan metrik utama progres pembinaan Kepling, aktivitas kunjungan lapangan, serta realisasi akuisisi peserta BPU per wilayah kecamatan binaan.
* **Monitoring Tim & Anak Lapangan:** Memantau aktivitas harian dan capaian masing-masing anak lapangan di bawah koordinasi mentor ARK.
* **Manajemen Pembinaan Kepling (PERISAI):** Mencatat status aktivasi, pendampingan, dan progres Kepling yang dibina sebagai agen PERISAI.
* **Data Kunjungan & Akuisisi Peserta BPU:** Merekam riwayat kunjungan lapangan dan pendataan calon/peserta baru segmen BPU secara terstruktur.
* **Sinkronisasi Google Sheets & Seed Data:** Mendukung inisialisasi data awal (`data/master_seed.xlsx`) dan sinkronisasi dengan *master data* Google Sheets lapangan (`src/gsheet_sync.py`).
* **Ekspor Laporan PDF:** Menghasilkan rekapitulasi laporan pemantauan aktivitas lapangan dan akuisisi BPU secara otomatis dalam format PDF (`src/pdf_report.py`).
* **Autentikasi Pengguna Internal:** Membatasi akses aplikasi hanya untuk koordinator/mentor ARK dan tim internal binaan (`src/auth.py`).

---

## Struktur Projek

```text
.
├── .streamlit/
│   └── config.toml         # Konfigurasi tema tampilan
├── data/
│   ├── bpjs_perisai.db     # Database SQLite (dibuat otomatis saat pertama dijalankan)
│   └── master_seed.xlsx    # Salinan master data 3 kecamatan (Medan Polonia, Medan Amplas, Medan Labuhan)
├── src/
│   ├── __init__.py
│   ├── auth.py             # Autentikasi & kontrol sesi role-based
│   ├── db.py               # Skema SQLite, sinkronisasi master data, query & export Excel
│   ├── gsheet_sync.py      # Parser & sinkronisasi langsung dari Google Sheet 3 kecamatan
│   └── ui.py               # Komponen UI bersama
├── views/
│   ├── dashboard.py        # /dashboard — Dashboard utama Koordinator ARK
│   ├── lapangan.py         # /lapangan — Beranda mobile-friendly Anak Lapangan
│   ├── kepling.py          # /kepling — Master data Kepling & import CSV/Excel
│   ├── tim_lapangan.py     # /tim-lapangan — Performa & kelola akun Anak Lapangan
│   ├── kunjungan.py        # /kunjungan — Form & log kunjungan harian
│   ├── bpu.py              # /bpu — Target vs realisasi BPU bulanan & tunggakan
│   └── laporan.py          # /laporan — Export Excel (.xlsx) & CSV
├── app.py                  # Root entrypoint & router berbasis role
└── requirements.txt
```

## Cara Menjalankan di Lokal

1. Pastikan virtual environment aktif (sudah disiapkan di `.venv`):

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

2. Buka browser ke alamat yang muncul (default `http://localhost:8501`).

## Akun Login Bawaan


| Peran | Username | Password |
| --- | --- | --- |
| Koordinator / Admin ARK | `admin` | `admin123` |


> Untuk mereset data demo, hapus file `data/bpjs_perisai.db` lalu jalankan ulang aplikasi.
