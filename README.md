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
- **Pemilih tanggal interaktif (100% Python)**: peminjam dapat memilih rentang tanggal mulai hingga selesai langsung dari kalender native Streamlit, dilengkapi tombol durasi cepat (`1 / 3 / 7 / 14 hari`) dan indikator jadwal aktif.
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
├── .streamlit/
│   └── config.toml        # Tema warna & konfigurasi native Streamlit
├── modul/
│   ├── __init__.py
│   ├── auth.py            # Portal masuk & daftar akun User/Admin
│   ├── user.py            # Halaman User (Beranda, Katalog, Ajukan Pinjam, Pengembalian)
│   ├── admin.py           # Halaman Admin (Kelola Fasilitas, Transaksi, Laporan, Pengaturan)
│   ├── helpers.py         # Komponen UI native Streamlit, pemilih tanggal, QRIS PNG, popup, & sesi
│   └── logic.py           # Kelas OOP, autentikasi, validasi bisnis, & simpan CSV/JSON
├── assets/                # Foto arsitektur (.jpg) & file unggahan bukti/foto
├── app.py                 # Titik masuk aplikasi & perutean halaman (100% Python)
├── inventaris.csv         # Data fasilitas & stok
├── transaksi.csv          # Data transaksi peminjaman & pembayaran
├── users.csv              # Data akun peminjam terdaftar
├── settings.json          # Pengaturan kampus, tarif layanan, & admin
└── requirements.txt       # Dependensi Python
```

---

## Analisis & Penggunaan AI dalam Proyek

### 1. Penggunaan AI pada *Runtime* Aplikasi (Saat Dijalankan)
- **Tidak ada AI / Machine Learning di dalam *runtime* kode.**
- Aplikasi ini berjalan sepenuhnya secara **deterministik** menggunakan 100% kode Python murni dengan pustaka standar (`datetime`, `hashlib`, `io`, `json`, `os`, `pathlib`, `sys`, `time`, `uuid`) serta pustaka Python `streamlit`, `pandas`, dan `Pillow` (`PIL.Image`, `PIL.ImageDraw`). Tidak ada kode HTML, CSS, JavaScript, SVG/XML, maupun pemanggilan API/model AI di dalam *runtime* aplikasi.

### 2. Penggunaan AI pada Proses Pengembangan (*Development-Time*)
Pengembangan, perancangan UI/UX, pembuatan aset visual, dan pengujian pada proyek ini dibantu menggunakan perangkat AI berikut:
- **Google Antigravity (model Google Gemini)** — sebagai asisten pengkodean (*AI coding assistant*) untuk restrukturisasi kode ke 100% Python murni, pengembangan fitur, dan pengujian otomatis.
- **Nano Banana (generator gambar AI di Google Antigravity)** — untuk pembuatan 4 aset foto arsitektur kampus (`assets/hero_campus_photo.jpg`, `assets/photo_library.jpg`, `assets/photo_lab.jpg`, dan `assets/photo_facility.jpg`).

Rincian penggunaannya pada masing-masing bagian proyek:

| Area | Berkas Terkait | Rincian Bantuan AI |
| :--- | :--- | :--- |
| **Restrukturisasi & Modularisasi 100% Python** | `app.py`, `modul/__init__.py`, `.gitignore`, `requirements.txt`, `.streamlit/config.toml` | Merapikan seluruh aplikasi menjadi 100% kode Python murni + widget native Streamlit tanpa file CSS, HTML, JavaScript, atau SVG eksternal, agar mudah dijelaskan dan *deploy* di perangkat apa pun. |
| **Autentikasi & Persistensi Sesi** | `modul/auth.py`, `modul/logic.py`, `modul/helpers.py` | Menyatukan portal login User & Admin beserta fitur pendaftaran akun baru, hashing kata sandi SHA-256, serta penyimpanan sesi berbasis `sessions.json` + `st.query_params` agar tetap login saat halaman di-*refresh*. |
| **Alur Persetujuan, Bukti Bayar & Tagihan** | `modul/logic.py`, `modul/user.py`, `modul/admin.py`, `modul/helpers.py` | Menyusun alur persetujuan admin (`Menunggu Persetujuan` → `Dipinjam` / `Ditolak`), fitur unggah & pratinjau bukti transfer/QRIS (`bukti_bayar`), kontrol status pembayaran (`Lunas` / `Belum Lunas`) oleh admin, panel tagihan pelunasan khusus user, serta dialog notifikasi/konfirmasi admin. |
| **Generator Barcode QRIS & Gambar Cadangan Murni Python** | `modul/helpers.py` | Implementasi algoritma QR Code standar ISO/IEC 18004 (Version 4-L, 33×33) dengan koreksi *error* Reed-Solomon GF(256), render PNG via `PIL.Image`, serta generator gambar cadangan PNG murni Python (`PIL.ImageDraw`) tanpa dependensi QR atau SVG eksternal. |
| **Pemilih Tanggal & Antarmuka Native Python** | `modul/helpers.py`, `modul/user.py`, `modul/admin.py` | Pembuatan pemilih rentang tanggal native dengan tombol durasi cepat, carousel fasilitas unggulan, ringkasan KPI `st.metric`, serta kartu katalog memakai komponen bawaan Streamlit. |
| **Pembuatan Aset Foto dengan AI Generatif** | `assets/hero_campus_photo.jpg`, `assets/photo_library.jpg`, `assets/photo_lab.jpg`, `assets/photo_facility.jpg` | Pembuatan 4 gambar ilustrasi fotorealistik bergaya arsitektur kampus sebagai foto hero dan preset visual kategori Buku, Alat Lab, serta Fasilitas Kampus. |
| **Pengujian & Verifikasi Kode** | Seluruh modul Python (`app.py`, `modul/*.py`) | Bantuan penulisan skrip validasi kompilasi (`py_compile`), pengujian logika bisnis terisolasi, dan pengujian tampilan halaman dengan `streamlit.testing.v1.AppTest`. |
