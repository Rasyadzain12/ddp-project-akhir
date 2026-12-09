from __future__ import annotations

import html
from datetime import date, timedelta
import streamlit as st

from logic import get_categories, load_inventory, load_settings, load_transactions, seed_data, update_auth_session_state
from ui import DATA, get_accessible_pages, go_to, load_styles, logout_session, restore_session_from_url, sync_auth_cookie
from views import render_admin, render_auth_portal, render_beranda, render_katalog, render_pengembalian, render_pinjam

st.set_page_config(
    page_title="RuangKampus — Sistem Peminjaman & Fasilitas Kampus",
    page_icon=":material/account_balance:",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def init_state() -> None:
    today = date.today()
    defaults = {
        "auth_role": None,
        "auth_user": None,
        "auth_sid": None,
        "page": "Beranda",
        "admin_ok": False,
        "selected_kode": None,
        "catalog_search": "",
        "catalog_category": "Semua",
        "catalog_avail": "Semua Item",
        "cal_start": today,
        "cal_end": today + timedelta(days=7),
        "featured_idx": 0,
        "last_receipt": None,
        "confirm_delete_kode": None,
        "confirm_cancel_tid": None,
        "admin_feedback": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    if st.session_state.admin_ok and st.session_state.auth_role is None:
        st.session_state.auth_role = "admin"

    restore_session_from_url()


def render_topbar(pages: list[str]) -> None:
    role = st.session_state.get("auth_role")
    user = st.session_state.get("auth_user") or {}
    is_admin = role == "admin"
    display_name = "Administrator" if is_admin else user.get("nama", "User")
    initials = "AD" if is_admin else "".join(part[0].upper() for part in display_name.split()[:2]) or "US"
    role_tag = "Admin" if is_admin else user.get("nim", "User")

    nav_left, nav_center, nav_right = st.columns([2.0, 4.8, 2.9], vertical_alignment="center")
    with nav_left:
        st.html(
            """
            <div style="display:flex;align-items:center;gap:10px;padding:4px 0;">
                <div style="width:34px;height:34px;border-radius:10px;background:#161B1E;color:#FFFFFF;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:14px;letter-spacing:-0.8px;">RK</div>
                <div style="font-size:12px;font-weight:700;letter-spacing:2.4px;color:#171C20;text-transform:uppercase;">RUANG KAMPUS</div>
            </div>
            """
        )
    with nav_center:
        with st.container(key="nav_pill_group", horizontal=True, horizontal_alignment="center"):
            for p in pages:
                if st.button(p, key=f"topnav_{p}", type="primary" if st.session_state.page == p else "tertiary"):
                    go_to(p)
                    st.rerun()
    with nav_right:
        with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
            st.html(
                f"""
                <div class="rk-user-chip">
                    <span class="rk-user-avatar {'is-admin' if is_admin else ''}">{html.escape(initials)}</span>
                    <div style="line-height:1.15;padding-right:2px;">
                        <div style="font-size:11.5px;font-weight:700;color:#171C20;">{html.escape(display_name.split()[0])}</div>
                        <div style="font-size:9.5px;color:#6B7379;">{html.escape(role_tag)}</div>
                    </div>
                </div>
                """
            )
            if st.button("Keluar", key="top_logout_btn", icon=":material/logout:", type="secondary", help="Keluar dari akun"):
                logout_session()
                st.rerun()


def main() -> None:
    seed_data(DATA)
    init_state()
    load_styles()

    settings = load_settings(DATA)
    inventory = load_inventory(DATA)
    transactions = load_transactions(DATA)
    categories = get_categories(DATA)

    if st.session_state.auth_role is None:
        if "sid" in st.query_params:
            st.query_params.pop("sid", None)
        render_auth_portal(inventory, categories, settings)
        cookie_sid = ""
    else:
        pages = get_accessible_pages()
        if st.session_state.page not in pages:
            st.session_state.page = pages[0]

        sid = st.session_state.get("auth_sid")
        if sid and st.query_params.get("sid") != sid:
            st.query_params["sid"] = sid
        cookie_sid = sid or ""

        update_auth_session_state(
            DATA,
            sid,
            page=st.session_state.page,
            selected_kode=st.session_state.selected_kode,
        )

        render_topbar(pages)

        page = st.session_state.page
        if page == "Beranda":
            render_beranda(inventory, transactions, categories, settings)
        elif page == "Katalog":
            render_katalog(inventory, categories, settings)
        elif page == "Ajukan Pinjam":
            render_pinjam(inventory, settings)
        elif page == "Pengembalian":
            render_pengembalian(transactions, settings)
        elif page == "Admin" and st.session_state.auth_role == "admin":
            render_admin(inventory, transactions, categories, settings)

    st.html(
        f"""
        <div style="border-top:1px solid #E2DDD2;margin-top:38px;padding-top:16px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;color:#6B7379;font-size:11.5px;">
            <span>RUANGKAMPUS · {html.escape(settings['campus_name'])}</span>
            <span>{html.escape(settings['unit_name'])} · Sistem Layanan & Peminjaman Kampus</span>
        </div>
        """
    )
    sync_auth_cookie(cookie_sid)


main()
