# ruangkampus. — Sistem Layanan & Peminjaman Kampus

Aplikasi manajemen peminjaman buku, alat laboratorium, dan fasilitas kampus berbasis Python + Streamlit (Proyek Akhir DDP · Kelompok 13 · STT Terpadu Nurul Fikri).

## Fitur Utama

### Portal Masuk & Pendaftaran Terpadu
- **Satu portal autentikasi User & Admin**: pengguna dapat memilih masuk sebagai **User (Mahasiswa / Dosen)** maupun **Admin (Pengelola)** dalam satu tampilan login yang sama.
- **Buat akun baru**: calon peminjam yang belum memiliki akun dapat langsung mendaftar (Nama, NIM, Prodi/Unit, Username, dan Kata Sandi) dan langsung masuk ke aplikasi.

### Beranda & Katalog Peminjam
- **Dashboard editorial modern**: hero bernuansa terang dengan bilah pencarian cepat (keyword, rentang tanggal, kategori, ketersediaan), kartu fasilitas unggulan interaktif, statistik langsung, dan akses cepat layanan.
- **Katalog & halaman pinjam terpisah**: menu **Katalog** fokus untuk mencari/memfilter fasilitas, lalu mengklik item akan mengarahkan ke halaman **Ajukan Pinjam**.
- **Pembayaran sederhana**: kalkulasi biaya layanan otomatis (`unit × hari × tarif layanan`) dengan pilihan metode `QRIS Kampus`, `Transfer Bank`, atau `Tunai di Loket`.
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

## Akses Akun Demo
- **User (Mahasiswa)**: username `nadia` (atau NIM `0110223011`), kata sandi `user123` — atau buat akun baru langsung dari tab **Buat Akun Baru**.
- **Admin (Pengelola)**: pilih peran **Admin (Pengelola)** di halaman masuk dengan kata sandi awal `admin123` (bisa diubah langsung di tab **Pengaturan dinamis** atau melalui environment variable `CAMPUSHUB_ADMIN_PASSWORD`).

## Struktur Berkas
- `app.py` — titik masuk aplikasi, gerbang autentikasi, navigasi peran, dan perutean halaman.
- `views/` — modul tampilan per halaman (`auth.py`, `beranda.py`, `katalog.py`, `pinjam.py`, `pengembalian.py`, `admin.py`).
- `ui.py` — komponen UI bersama (kartu item, badge, modal dialog, dan pemuat tema CSS).
- `calendar_component.py` — komponen kalender interaktif klik & swipe (`assets/range_calendar/`).
- `logic.py` — kelas OOP, autentikasi user/admin, validasi bisnis, manajemen kategori/pengaturan dinamis, transaksi, dan denda.
- `.streamlit/config.toml` — konfigurasi tema editorial dan static serving.
- `assets/` — gaya CSS (`style.css`), aset visual kampus, komponen kalender, dan unggahan foto fasilitas.
- `inventaris.csv`, `transaksi.csv`, `users.csv`, `settings.json` — penyimpanan data lokal.
- `requirements.txt` — dependensi Python.
# ddp-project-akhir
# ddp-project-akhir
