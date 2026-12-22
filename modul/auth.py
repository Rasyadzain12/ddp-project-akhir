import streamlit as st

from modul.helpers import DATA, hero_photo_path, login_session, set_popup
from modul.logic import register_user, verify_admin_password, verify_user_login


def _render_showcase(inventory, categories, settings):
    total_types = len(inventory)
    total_units = int(inventory["stok"].sum()) if len(inventory) else 0
    with st.container(border=True):
        st.badge(f"Akses Real-Time · {settings['campus_name']}", icon=":material/verified:", color="green")
        st.image(hero_photo_path(), width="stretch")
        st.markdown("## **Ruang Kampus Lebih Teratur.**")
        st.write(
            "Pinjam buku referensi, alat praktikum, dan ruang kegiatan dalam satu portal modern "
            "dengan jadwal fleksibel, bukti bayar QRIS, serta persetujuan admin yang transparan."
        )
        k1, k2, k3 = st.columns(3)
        k1.metric("Jenis Fasilitas", f"{total_types}+")
        k2.metric("Unit Siap", total_units)
        k3.metric("Kategori Aktif", len(categories))
        st.caption("Alur singkat: **1. Pilih fasilitas** → **2. Atur jadwal & unggah bukti bayar** → **3. Verifikasi admin & gunakan**")


def _render_user_login_tab():
    st.caption("Masuk sebagai mahasiswa atau dosen untuk menjelajahi katalog, mengajukan pinjam, dan memantau tagihan.")
    with st.form("unified_user_login_form", border=False):
        ident = st.text_input("Username atau NIM", placeholder="Contoh: nadia atau 0110223011", key="login_user_ident")
        pw_user = st.text_input("Kata sandi", type="password", placeholder="Masukkan kata sandi...", key="login_user_pw")
        if st.form_submit_button("Masuk sebagai User", type="primary", icon=":material/arrow_forward:", width="stretch"):
            user = verify_user_login(DATA, ident, pw_user)
            if user:
                login_session("user", user, page="Beranda")
                set_popup(True, "Berhasil Masuk", f"Selamat datang, **{user['nama']}**!", f"NIM: {user['nim']} · {user['prodi']}")
                st.rerun()
            st.error("Username/NIM atau kata sandi tidak sesuai.")


def _render_admin_login_tab():
    st.caption("Buka akses pengelola untuk menyetujui peminjaman, memverifikasi pembayaran QRIS/transfer, mengelola fasilitas, dan mengatur akun.")
    with st.form("unified_admin_login_form", border=False):
        st.text_input("Peran akses", value="Administrator (Pengelola Kampus)", disabled=True, key="login_admin_label")
        pw_admin = st.text_input("Kata sandi admin", type="password", placeholder="Masukkan kata sandi admin...", key="login_admin_pw")
        if st.form_submit_button("Buka Panel Admin", type="primary", icon=":material/admin_panel_settings:", width="stretch"):
            if verify_admin_password(DATA, pw_admin):
                login_session("admin", None, page="Admin")
                set_popup(True, "Akses Administrator Dibuka", "Anda berhasil masuk ke Panel Administrator.")
                st.rerun()
            st.error("Kata sandi admin tidak sesuai.")


def _render_register_tab():
    st.caption("Belum punya akun? Buat akun peminjam baru dan langsung masuk ke beranda.")
    with st.form("unified_user_register_form", border=False):
        r1, r2 = st.columns(2)
        reg_nama = r1.text_input("Nama lengkap", placeholder="Nama sesuai KTM", key="reg_nama")
        reg_nim = r2.text_input("NIM / Identitas", placeholder="Minimal 5 karakter", key="reg_nim")
        r3, r4 = st.columns(2)
        reg_user = r3.text_input("Username", placeholder="Contoh: budi.ti", key="reg_username")
        reg_prodi = r4.text_input("Program Studi / Unit", placeholder="Teknik Informatika", key="reg_prodi")
        p1, p2 = st.columns(2)
        reg_pw = p1.text_input("Kata sandi", type="password", placeholder="Minimal 4 karakter", key="reg_pw")
        reg_pw2 = p2.text_input("Ulangi kata sandi", type="password", placeholder="Ketik ulang sandi", key="reg_pw2")

        if st.form_submit_button("Daftar & Masuk Sekarang", type="primary", icon=":material/person_add:", width="stretch"):
            if reg_pw != reg_pw2:
                st.error("Konfirmasi kata sandi tidak cocok.")
                return
            try:
                profile = register_user(DATA, reg_user, reg_nama, reg_nim, reg_pw, reg_prodi)
                login_session("user", profile, page="Beranda")
                set_popup(
                    True,
                    "Akun Berhasil Dibuat",
                    f"Akun **{profile['username']}** ({profile['nama']}) berhasil didaftarkan dan langsung masuk.",
                    f"NIM: {profile['nim']} · {profile['prodi']}",
                )
                st.rerun()
            except ValueError as err:
                st.error(str(err))


def render_auth_portal(inventory, categories, settings):
    """Tampilkan portal login terpadu untuk User, pembukaan Akses Admin, serta pendaftaran akun baru."""
    h1, h2 = st.columns([3, 1], vertical_alignment="center")
    h1.markdown(f"### **RK · RUANG KAMPUS** — {settings['campus_name']}")
    h2.badge("Portal Layanan Terpadu", icon=":material/shield:", color="green")
    st.divider()

    col_left, col_right = st.columns([1.08, 1.0], gap="large", vertical_alignment="top")
    with col_left:
        _render_showcase(inventory, categories, settings)

    with col_right:
        with st.container(border=True):
            st.caption("AKSES PORTAL")
            st.subheader("Masuk atau Daftar")
            st.caption("Pilih tab sesuai peran Anda untuk membuka akses User, Panel Admin, atau mendaftar akun baru.")

            tab_user, tab_admin, tab_reg = st.tabs([
                ":material/person: Masuk User",
                ":material/admin_panel_settings: Akses Admin",
                ":material/person_add: Daftar Akun",
            ])
            with tab_user:
                _render_user_login_tab()
            with tab_admin:
                _render_admin_login_tab()
            with tab_reg:
                _render_register_tab()

            with st.expander("Akun demo untuk uji coba cepat", expanded=False):
                st.markdown(
                    "- **User Demo**: username `nadia` (atau NIM `0110223011`), sandi `user123`\n"
                    "- **Admin Demo**: sandi `admin123` *(bisa diubah di tab Pengaturan & Akses Admin)*"
                )
