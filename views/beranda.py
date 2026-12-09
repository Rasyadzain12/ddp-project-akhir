from __future__ import annotations

import html
from datetime import date
import pandas as pd
import streamlit as st

from logic import enrich_transactions_status, money
from ui import (
    format_id_date,
    go_to,
    render_item_card,
    resolve_item_image_uri,
    section_header,
    show_guide_dialog,
    time_greeting,
)


def _render_welcome_strip(inventory: pd.DataFrame, transactions: pd.DataFrame, fine_per_day: int) -> None:
    user = st.session_state.get("auth_user")
    role = st.session_state.get("auth_role")
    total_units = int(inventory["stok"].sum()) if len(inventory) else 0

    if role == "user" and user:
        display_name = user["nama"]
        subtitle = f"{user['prodi']} · NIM {user['nim']}"
        enriched = enrich_transactions_status(transactions, fine_per_day)
        my_active = enriched[(enriched["status"] == "Dipinjam") & (enriched["nim"].astype(str) == str(user["nim"]))]
        my_cnt = len(my_active)
        my_late = int((my_active["hari_terlambat"] > 0).sum()) if my_cnt else 0
        pill_a = f"📦 <b>{my_cnt}</b> pinjaman aktif Anda"
        pill_b = f"⚠️ <b>{my_late}</b> melewati tenggat" if my_late else "✅ Semua tenggat aman"
    else:
        display_name = "Administrator"
        subtitle = "Mode Pengelola Sistem & Inventaris"
        active_cnt = int((transactions["status"] == "Dipinjam").sum()) if len(transactions) else 0
        pill_a = f"📦 <b>{active_cnt}</b> transaksi aktif"
        pill_b = f"🏛️ <b>{len(inventory)}</b> jenis fasilitas"

    st.html(
        f"""
        <div class="rk-welcome-strip">
            <div>
                <div style="font-size:11px;font-weight:700;letter-spacing:1.2px;text-transform:uppercase;color:#8E6334;">{time_greeting()}</div>
                <div style="font-size:18px;font-weight:800;color:#171C20;line-height:1.2;">{html.escape(display_name)}</div>
                <div style="font-size:12px;color:#6B7379;margin-top:2px;">{html.escape(subtitle)}</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
                <div class="rk-mini-kpi">{pill_a}</div>
                <div class="rk-mini-kpi">{pill_b}</div>
                <div class="rk-mini-kpi">✨ <b>{total_units}</b> unit siap pinjam</div>
            </div>
        </div>
        """
    )


def _render_hero(settings: dict) -> None:
    with st.container(key="hero_frame"):
        hero_l, hero_r = st.columns([1.45, 0.85], vertical_alignment="top")
        with hero_l:
            st.html(
                """
                <div class="rk-live-pill"><span class="rk-live-dot"></span> Layanan Kampus Aktif · Stok Real-Time</div>
                <div class="rk-hero-kicker">PERPUSTAKAAN &nbsp;—&nbsp; LABORATORIUM &nbsp;—&nbsp; FASILITAS &nbsp;—&nbsp; AKADEMIK</div>
                <div class="rk-hero-h1">Akses Fasilitas<br><span class="accent">Kampus</span> Lebih Mudah</div>
                <p class="rk-hero-sub">
                    Kelola peminjaman buku referensi, alat laboratorium, dan ruang kegiatan kampus dalam satu portal.
                    Cek stok langsung, geser kalender tanggal pinjam, dan pantau pengembalian tanpa antre.
                </p>
                """
            )
            with st.container(horizontal=True, vertical_alignment="center"):
                if st.button("Jelajahi Katalog", key="hero_explore_btn", type="primary", icon=":material/arrow_forward:"):
                    go_to("Katalog")
                    st.rerun()
                if st.button("Lihat Panduan", key="hero_guide_btn", type="secondary", icon=":material/play_circle:"):
                    show_guide_dialog(settings)
        with hero_r:
            st.html(
                f"""
                <div class="rk-hero-side-tag">
                    {html.escape(settings['campus_name'].upper())}<br>
                    FASILITAS TERPADU<br>KALENDER INTERAKTIF<br>AKSES REAL-TIME
                </div>
                """
            )


def _render_search_bar(categories: list[str]) -> None:
    with st.container(key="floating_search_bar"):
        q1, q2, q3, q4, q5 = st.columns([2.1, 2.0, 1.6, 1.4, 1.4], vertical_alignment="bottom")
        hero_q = q1.text_input("Fasilitas atau buku", value=st.session_state.catalog_search, placeholder="Mau pinjam apa?", key="hero_search_input")
        hero_dates = q2.date_input(
            "Rentang tanggal",
            value=(st.session_state.cal_start, st.session_state.cal_end),
            min_value=date.today(),
            format="DD/MM/YYYY",
            key="hero_date_picker",
        )
        hero_cat = q3.selectbox("Kategori", ["Semua"] + categories, key="hero_cat_select")
        hero_avail = q4.selectbox("Ketersediaan", ["Tersedia Saja", "Semua Item"], key="hero_avail_select")
        if q5.button("Cari Fasilitas", key="hero_search_submit", type="primary", icon=":material/search:", width="stretch"):
            if isinstance(hero_dates, tuple) and len(hero_dates) == 2:
                st.session_state.cal_start, st.session_state.cal_end = hero_dates
            go_to("Katalog", search=hero_q, category=hero_cat, avail=hero_avail)
            st.rerun()


def _render_bento_row(inventory: pd.DataFrame, transactions: pd.DataFrame, categories: list[str], fine_per_day: int) -> None:
    b1, b2, b3 = st.columns([1.05, 1.48, 0.95], gap="medium")

    with b1:
        with st.container(key="bento_featured"):
            ready = inventory[(inventory["stok"] > 0) & (inventory["kondisi"] != "Maintenance")] if len(inventory) else inventory
            pool = ready if len(ready) else inventory
            if len(pool):
                idx = st.session_state.featured_idx % len(pool)
                feat = pool.iloc[idx]
                img_uri = resolve_item_image_uri(feat["gambar"], feat["kategori"])
                stok_val = int(feat["stok"])
                pct = min(100, max(18, int(stok_val / 15 * 100))) if stok_val > 0 else 0
                st.html(
                    f"""
                    <div style="position:relative;border-radius:14px;overflow:hidden;margin-bottom:12px;">
                        <img src="{img_uri}" alt="{html.escape(feat['nama'])}" style="width:100%;height:124px;object-fit:cover;display:block;">
                        <span style="position:absolute;top:10px;left:10px;background:rgba(255,255,255,0.92);color:#171C20;font-size:9.5px;font-weight:800;letter-spacing:1.1px;padding:4px 10px;border-radius:999px;">FASILITAS UNGGULAN</span>
                        <span style="position:absolute;bottom:10px;right:10px;background:rgba(24,52,66,0.88);color:#FFFFFF;font-size:10px;font-weight:700;padding:3px 9px;border-radius:999px;">Maks {int(feat['maks_hari'])} hari</span>
                    </div>
                    <div style="font-size:16px;font-weight:700;color:#171C20;line-height:1.25;">{html.escape(feat['nama'])}</div>
                    <div style="font-size:12px;color:#8E6334;font-weight:600;margin:4px 0 6px 0;">★ {stok_val} unit siap &nbsp;·&nbsp; <span style="color:#6B7379;font-weight:500;">{html.escape(feat['lokasi'] or 'Area Kampus')}</span></div>
                    <div style="font-size:12px;color:#656E75;line-height:1.45;min-height:34px;">{html.escape(feat['keterangan'] or 'Siap dipinjam untuk kegiatan akademik.')}</div>
                    <div class="rk-stock-track" style="margin-bottom:10px;"><div class="rk-stock-fill" style="width:{pct}%;"></div></div>
                    """
                )
                fc1, fc2 = st.columns([1, 1.6], vertical_alignment="center")
                with fc1:
                    with st.container(horizontal=True):
                        if st.button("‹", key="feat_prev", help="Item sebelumnya"):
                            st.session_state.featured_idx = (idx - 1) % len(pool)
                            st.rerun()
                        if st.button("›", key="feat_next", help="Item berikutnya"):
                            st.session_state.featured_idx = (idx + 1) % len(pool)
                            st.rerun()
                with fc2:
                    if st.button("Pinjam item ini", key="feat_borrow_btn", icon=":material/arrow_forward:", width="stretch"):
                        go_to("Ajukan Pinjam", kode=str(feat["kode"]))
                        st.rerun()
            else:
                st.info("Belum ada fasilitas terdaftar.", icon=":material/inventory_2:")

    with b2:
        with st.container(key="bento_stats"):
            total_types = len(inventory)
            total_units = int(inventory["stok"].sum()) if len(inventory) else 0
            active_cnt = int((transactions["status"] == "Dipinjam").sum()) if len(transactions) else 0
            returned_cnt = int((transactions["status"] == "Dikembalikan").sum()) if len(transactions) else 0

            feed_html = '<div style="font-size:12px;color:#6B7379;padding-top:10px;">Belum ada aktivitas peminjaman tercatat hari ini.</div>'
            if len(transactions):
                rows_html = []
                for _, tx in transactions.tail(2).iloc[::-1].iterrows():
                    is_active = tx["status"] == "Dipinjam"
                    st_bg, st_fg = ("#FEF5E4", "#8D5B14") if is_active else ("#E5F2EB", "#1F5B3D")
                    rows_html.append(
                        f"""
                        <div class="rk-feed-row">
                            <span style="color:#171C20;"><b>{html.escape(tx['nama'])}</b> · {html.escape(tx['nama_item'])}</span>
                            <span class="rk-badge" style="background:{st_bg};color:{st_fg};">{html.escape(tx['status'])} · {format_id_date(tx['tanggal_pinjam'])}</span>
                        </div>
                        """
                    )
                feed_html = "".join(rows_html)

            st.html(
                f"""
                <div class="rk-stat-grid">
                    <div><div style="font-size:12px;color:#8E6334;font-weight:700;">KATALOG</div><div class="rk-stat-num">{total_types}</div><div class="rk-stat-lbl">Jenis fasilitas<br>terdaftar</div></div>
                    <div><div style="font-size:12px;color:#183442;font-weight:700;">STOK</div><div class="rk-stat-num">{total_units}</div><div class="rk-stat-lbl">Unit siap<br>dipinjam</div></div>
                    <div><div style="font-size:12px;color:#8E6334;font-weight:700;">AKTIF</div><div class="rk-stat-num">{active_cnt}</div><div class="rk-stat-lbl">Sedang dalam<br>peminjaman</div></div>
                    <div><div style="font-size:12px;color:#1F5B3D;font-weight:700;">SELESAI</div><div class="rk-stat-num">{returned_cnt}</div><div class="rk-stat-lbl">Pengembalian<br>tercatat</div></div>
                </div>
                <div style="padding-top:10px;">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:2px;">
                        <span style="font-size:11px;font-weight:700;color:#183442;letter-spacing:0.6px;text-transform:uppercase;">Aktivitas Terbaru</span>
                        <span style="font-size:11px;color:#8E6334;font-weight:600;">Denda {money(fine_per_day)}/hari</span>
                    </div>
                    {feed_html}
                </div>
                """
            )
            st.markdown("")
            with st.container(horizontal=True):
                for idx_c, cat_name in enumerate(categories[:3]):
                    cnt_cat = int(inventory[inventory["kategori"] == cat_name]["stok"].sum()) if len(inventory) else 0
                    if st.button(f"{cat_name} ({cnt_cat})", key=f"home_cat_jump_{idx_c}_{cat_name}", width="stretch"):
                        go_to("Katalog", category=cat_name)
                        st.rerun()

    with b3:
        with st.container(key="bento_story"):
            st.html(
                """
                <div style="min-height:152px;display:flex;flex-direction:column;justify-content:space-between;">
                    <div style="display:inline-flex;align-items:center;gap:6px;background:rgba(255,255,255,0.16);padding:4px 10px;border-radius:999px;width:fit-content;font-size:10px;font-weight:700;letter-spacing:1px;">LAYANAN CEPAT</div>
                    <div style="margin-top:24px;">
                        <div class="rk-serif" style="font-size:27px;font-weight:600;line-height:1.08;">Jadwal &<br>Pengembalian.</div>
                        <p style="font-size:12px;opacity:0.88;margin:8px 0 14px 0;line-height:1.45;">Pantau tenggat transaksi aktif atau selesaikan pengembalian inventaris.</p>
                    </div>
                </div>
                """
            )
            if st.button("Buka Pengembalian", key="bento_story_btn", icon=":material/assignment_return:", width="stretch"):
                go_to("Pengembalian")
                st.rerun()


def render_beranda(inventory: pd.DataFrame, transactions: pd.DataFrame, categories: list[str], settings: dict) -> None:
    _render_welcome_strip(inventory, transactions, int(settings["fine_per_day"]))
    _render_hero(settings)
    _render_search_bar(categories)
    _render_bento_row(inventory, transactions, categories, int(settings["fine_per_day"]))

    section_header("Fasilitas & inventaris tersedia", "Pilih kategori di bawah atau klik langsung item untuk mengecek jadwal dan mengajukan peminjaman.")
    home_cat = st.pills("Filter kategori beranda", ["Semua"] + categories, default="Semua", key="home_cat_pills", label_visibility="collapsed")

    preview_df = inventory if (not home_cat or home_cat == "Semua") else inventory[inventory["kategori"] == home_cat]
    if preview_df.empty:
        st.info("Belum ada item di kategori ini.", icon=":material/inventory_2:")
        return

    grid_items = list(preview_df.head(8).iterrows())
    for i in range(0, len(grid_items), 4):
        cols = st.columns(4, gap="medium")
        for col, (_, row) in zip(cols, grid_items[i : i + 4]):
            with col:
                if render_item_card(row, key_prefix="home_pick", detailed=False):
                    go_to("Ajukan Pinjam", kode=str(row["kode"]))
                    st.rerun()
