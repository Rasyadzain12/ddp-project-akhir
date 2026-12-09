from __future__ import annotations

import html
import pandas as pd
import streamlit as st

from logic import register_user, verify_admin_password, verify_user_login
from ui import DATA, login_session


def render_auth_portal(inventory: pd.DataFrame, categories: list[str], settings: dict) -> None:
    """Portal login terpadu untuk User & Admin serta pendaftaran akun user baru."""
    st.html(
        f"""
        <div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0 18px 0;flex-wrap:wrap;gap:10px;">
            <div style="display:flex;align-items:center;gap:10px;">
                <div style="width:36px;height:36px;border-radius:10px;background:#161B1E;color:#FFFFFF;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:14px;">RK</div>
                <div>
                    <div style="font-size:12px;font-weight:800;letter-spacing:2.2px;color:#171C20;text-transform:uppercase;">RUANG KAMPUS</div>
                    <div style="font-size:11px;color:#6B7379;">{html.escape(settings['campus_name'])} · {html.escape(settings['unit_name'])}</div>
                </div>
            </div>
            <div class="rk-live-pill" style="margin:0;"><span class="rk-live-dot"></span> Portal Layanan Terpadu</div>
        </div>
        """
    )

    col_left, col_right = st.columns([1.08, 1.0], gap="large", vertical_alignment="center")

    with col_left:
        total_types = len(inventory)
        total_units = int(inventory["stok"].sum()) if len(inventory) else 0
        with st.container(key="auth_showcase"):
            st.html(
                f"""
                <div class="rk-live-pill" style="background:rgba(255,255,255,0.14);border-color:rgba(255,255,255,0.22);color:#FFFFFF;">
                    <span class="rk-live-dot"></span> Akses Real-Time · {html.escape(settings['campus_name'])}
                </div>
                <div class="rk-serif" style="font-size:44px;font-weight:600;line-height:1.02;margin:6px 0 12px 0;color:#FFFFFF;">
                    Satu Portal untuk<br>Peminjaman Kampus.
                </div>
                <p style="font-size:13.5px;line-height:1.6;color:rgba(255,255,255,0.85);margin-bottom:20px;">
                    Masuk sebagai mahasiswa/dosen untuk meminjam buku, alat lab, dan ruangan, atau masuk sebagai pengelola untuk mengatur inventaris dan laporan.
                </p>
                <div class="rk-auth-feature">
                    <div style="font-size:18px;">📚</div>
                    <div>
                        <div style="font-size:13px;font-weight:700;color:#FFFFFF;">Katalog & Stok Live</div>
                        <div style="font-size:11.5px;color:rgba(255,255,255,0.78);">Pantau ketersediaan unit secara langsung sebelum mengajukan pinjaman.</div>
                    </div>
                </div>
                <div class="rk-auth-feature">
                    <div style="font-size:18px;">📅</div>
                    <div>
                        <div style="font-size:13px;font-weight:700;color:#FFFFFF;">Kalender Interaktif Klik & Geser</div>
                        <div style="font-size:11.5px;color:rgba(255,255,255,0.78);">Pilih rentang tanggal pinjam langsung pada kalender dengan bukti TRX otomatis.</div>
                    </div>
                </div>
                <div class="rk-auth-feature" style="margin-bottom:18px;">
                    <div style="font-size:18px;">🛡️</div>
                    <div>
                        <div style="font-size:13px;font-weight:700;color:#FFFFFF;">Akses Terpisah User & Admin</div>
                        <div style="font-size:11.5px;color:rgba(255,255,255,0.78);">Belum punya akun user? Daftar langsung dalam hitungan detik di sebelah kanan.</div>
                    </div>
                </div>
                <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;padding-top:14px;border-top:1px solid rgba(255,255,255,0.18);">
                    <div><div style="font-size:22px;font-weight:800;color:#FFFFFF;">{total_types}</div><div style="font-size:11px;color:rgba(255,255,255,0.75);">Jenis Fasilitas</div></div>
                    <div><div style="font-size:22px;font-weight:800;color:#FFFFFF;">{total_units}</div><div style="font-size:11px;color:rgba(255,255,255,0.75);">Unit Siap</div></div>
                    <div><div style="font-size:22px;font-weight:800;color:#FFFFFF;">{len(categories)}</div><div style="font-size:11px;color:rgba(255,255,255,0.75);">Kategori Aktif</div></div>
                </div>
                """
            )

    with col_right:
        with st.container(key="auth_card"):
            st.subheader(":material/login: Masuk atau Buat Akun")
            st.caption("Pilih peran login Anda (User / Admin) atau daftar akun baru bila belum memiliki akun.")

            tab_login, tab_reg = st.tabs([":material/person: Masuk (User / Admin)", ":material/person_add: Buat Akun Baru"])

            with tab_login:
                role_choice = st.radio(
                    "Masuk sebagai",
                    ["User (Mahasiswa / Dosen)", "Admin (Pengelola)"],
                    horizontal=True,
                    key="auth_role_selector",
                )

                if role_choice == "User (Mahasiswa / Dosen)":
                    with st.form("unified_user_login_form", border=False):
                        ident = st.text_input("Username atau NIM", placeholder="Contoh: nadia atau 0110223011", key="login_user_ident")
                        pw_user = st.text_input("Kata sandi", type="password", placeholder="Masukkan kata sandi...", key="login_user_pw")
                        if st.form_submit_button("Masuk sebagai User", type="primary", icon=":material/arrow_forward:", width="stretch"):
                            user = verify_user_login(DATA, ident, pw_user)
                            if user:
                                login_session("user", user, page="Beranda")
                                st.toast(f"Selamat datang, {user['nama']}!", icon=":material/check_circle:")
                                st.rerun()
                            st.error("Username/NIM atau kata sandi tidak sesuai.")
                else:
                    with st.form("unified_admin_login_form", border=False):
                        st.text_input("Akun pengelola", value="Administrator", disabled=True, key="login_admin_label")
                        pw_admin = st.text_input("Kata sandi admin", type="password", placeholder="Masukkan kata sandi admin...", key="login_admin_pw")
                        if st.form_submit_button("Masuk sebagai Admin", type="primary", icon=":material/admin_panel_settings:", width="stretch"):
                            if verify_admin_password(DATA, pw_admin):
                                login_session("admin", None, page="Admin")
                                st.toast("Login Administrator berhasil.", icon=":material/verified_user:")
                                st.rerun()
                            st.error("Kata sandi admin tidak sesuai.")

            with tab_reg:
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
                        else:
                            try:
                                profile = register_user(DATA, reg_user, reg_nama, reg_nim, reg_pw, reg_prodi)
                                login_session("user", profile, page="Beranda")
                                st.toast(f"Akun {profile['username']} berhasil dibuat!", icon=":material/check_circle:")
                                st.rerun()
                            except ValueError as err:
                                st.error(str(err))

            with st.expander("Akun demo untuk uji coba cepat", expanded=False):
                st.markdown(
                    """
                    - **User Demo**: username `nadia` (atau NIM `0110223011`), kata sandi `user123`
                    - **Admin Demo**: kata sandi `admin123` *(bisa diubah di menu Pengaturan Admin)*
                    """
                )
