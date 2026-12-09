# ruangkampus. — Sistem Layanan & Peminjaman Kampus

Aplikasi manajemen peminjaman buku, alat laboratorium, dan fasilitas kampus berbasis Python + Streamlit (Proyek Akhir DDP · Kelompok 13 · STT Terpadu Nurul Fikri).

## Fitur Utama

### Beranda & Katalog Peminjam
- **Dashboard editorial modern**: hero bernuansa terang dengan bilah pencarian cepat (keyword, rentang tanggal, kategori, ketersediaan), kartu fasilitas unggulan interaktif, statistik langsung, dan akses cepat layanan.
- **Katalog dinamis**: filter berdasarkan kategori, ketersediaan, pencarian kata kunci/lokasi, dan pengurutan stok.
- **Kalender swipe & klik interaktif**: peminjam dapat memilih rentang tanggal mulai hingga selesai dengan klik maupun geser (*swipe/drag*) langsung pada kalender dua bulan, dilengkapi tombol durasi cepat (`1 / 3 / 7 / 14 hari`) dan indikator jadwal aktif.
- **Bukti peminjaman**: otomatis mencatat nomor transaksi (`TRX-XXXX`), mengurangi stok, dan menyediakan bukti unduhan `.txt`.
- **Pengembalian & denda otomatis**: pratinjau denda keterlambatan langsung sebelum konfirmasi dan pemulihan stok otomatis.

### Panel Administrator Dinamis
- **Kelola fasilitas lengkap**: tambah item/fasilitas baru (termasuk kategori baru atau unggah foto), ubah detail apapun (termasuk kode item, nama, kategori, stok, lokasi, kondisi, batas hari pinjam, gambar, dan keterangan), serta **Editor Tabel Cepat** untuk edit massal.
- **Manajemen transaksi**: pantau status keterlambatan, proses pengembalian, perpanjang tenggat pinjam, atau batalkan transaksi (dengan pemulihan stok otomatis).
- **Laporan & analitik interaktif**: filter periode tanggal/kategori/status/kata kunci, KPI ringkasan, grafik interaktif (kategori, tren harian, item terpopuler), tabel utilisasi stok, serta unduhan CSV & TXT.
- **Pengaturan dinamis**: tambah/ubah/hapus kategori fasilitas, atur nama kampus & tarif denda harian, ganti kata sandi admin, serta muat ulang/kosongkan data demo.

## Cara Menjalankan (Windows PowerShell)

Pastikan berada di dalam folder `CampusHub1`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Atau tanpa virtual environment:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Buka `http://localhost:8501` di browser.

## Akses Admin Default
- Halaman: **Admin**
- Kata sandi awal: `admin123` (bisa diubah langsung di tab **Pengaturan dinamis** atau melalui environment variable `CAMPUSHUB_ADMIN_PASSWORD`).

## Struktur Berkas
- `app.py` — titik masuk aplikasi, navigasi utama, dan perutean halaman.
- `views/` — modul tampilan per halaman (`beranda.py`, `katalog.py`, `pengembalian.py`, `admin.py`).
- `ui.py` — komponen UI bersama (kartu item, badge, modal dialog, dan pemuat tema CSS).
- `calendar_component.py` — komponen kalender interaktif klik & swipe (`assets/range_calendar/`).
- `logic.py` — kelas OOP, validasi bisnis, manajemen kategori/pengaturan dinamis, transaksi, dan denda.
- `.streamlit/config.toml` — konfigurasi tema editorial dan static serving.
- `assets/` — gaya CSS (`style.css`), aset visual kampus, komponen kalender, dan unggahan foto fasilitas.
- `inventaris.csv`, `transaksi.csv`, `settings.json` — penyimpanan data lokal.
- `requirements.txt` — dependensi Python.
# ddp-project-akhir
# ddp-project-akhir
