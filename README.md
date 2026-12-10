# Monitoring PERISAI & Kepesertaan BPU — ARK BPJS Ketenagakerjaan

Aplikasi web dashboard sederhana berbasis **Python Streamlit + SQLite** untuk membantu koordinator di bidang **ARK (Account Representative Khusus)** memantau kinerja **Anak Lapangan** dalam membina **Kepling (Kepala Lingkungan)** sebagai agen **PERISAI** dan mengakuisisi peserta **BPU**.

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

Saat pertama kali dijalankan, database otomatis terisi **222 data Kepling** dan **19 PIC/Pembina** dari 3 kecamatan (**Medan Polonia, Medan Amplas, Medan Labuhan**):

| Peran | Username | Password |
| --- | --- | --- |
| Koordinator / Admin ARK | `admin` | `admin123` |
| PIC / Anak Lapangan (19 akun) | Nama depan huruf kecil (misal: `michael`, `romian`, `cindy`) | `lapangan123` |

> Untuk mereset data demo, hapus file `data/bpjs_perisai.db` lalu jalankan ulang aplikasi.
