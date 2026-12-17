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

## Cara Menjalankan di Komputer Lain (Windows / macOS / Linux)

Pastikan Python `>=3.9` terpasang, lalu masuk ke folder `CampusHub1`:

### Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

### macOS / Linux (Terminal)
```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
```

Atau jalankan langsung dari luar folder (`streamlit run CampusHub1/app.py`), lalu buka `http://localhost:8501` di browser.

## Deploy ke Streamlit Community Cloud
1. Pastikan `.venv/` tidak ikut di-push ke GitHub (sudah diatur di `.gitignore`; bila `.venv/` sempat ter-commit sebelumnya, jalankan `git rm -r --cached .venv __pycache__ .DS_Store sessions.json`).
2. Push repositori ke GitHub.
3. Buka [share.streamlit.io](https://share.streamlit.io) → **Create app** → pilih repositori, branch `main`, dan **Main file path**: `app.py`.
4. *(Opsional)* Tambahkan `CAMPUSHUB_ADMIN_PASSWORD = "sandi_rahasia"` di **App settings → Secrets**.
5. Klik **Deploy**.

## Akses Akun Demo
- **User (Mahasiswa)**: username `nadia` (atau NIM `0110223011`), kata sandi `user123` — atau buat akun baru langsung dari tab **Buat Akun Baru**.
- **Admin (Pengelola)**: pilih peran **Admin (Pengelola)** di halaman masuk dengan kata sandi awal `admin123` (bisa diubah langsung di tab **Pengaturan dinamis** atau melalui environment variable `CAMPUSHUB_ADMIN_PASSWORD`).

## Struktur Berkas
```
CampusHub1/
├── css/
│   └── style.css          # Tema visual dan tata letak CSS
├── modul/
│   ├── __init__.py
│   ├── auth.py            # Portal masuk & daftar akun User/Admin
│   ├── user.py            # Halaman User (Beranda, Katalog, Ajukan Pinjam, Pengembalian)
│   ├── admin.py           # Halaman Admin (Kelola Fasilitas, Transaksi, Laporan, Pengaturan)
│   ├── helpers.py         # Komponen UI bersama, kalender seret, popup, & sesi login
│   └── logic.py           # Kelas OOP, autentikasi, validasi bisnis, & simpan CSV/JSON
├── assets/                # Ikon SVG, foto unggahan, & komponen kalender/cookie
├── app.py                 # Titik masuk aplikasi & perutean halaman
├── inventaris.csv         # Data fasilitas & stok
├── transaksi.csv          # Data transaksi peminjaman & pembayaran
├── users.csv              # Data akun peminjam terdaftar
├── settings.json          # Pengaturan kampus, tarif layanan, & admin
└── requirements.txt       # Dependensi Python
```
# tugas-dep-uas-semester-1
