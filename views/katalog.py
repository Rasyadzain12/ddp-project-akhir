from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import go_to, render_item_card, section_header


def _filter_catalog(inventory: pd.DataFrame, categories: list[str]) -> pd.DataFrame:
    with st.container(border=True):
        f1, f2, f3, f4 = st.columns([2.2, 1.5, 1.3, 1.1], vertical_alignment="bottom")
        search_val = f1.text_input(
            "Cari item, kode, atau lokasi",
            value=st.session_state.catalog_search,
            placeholder="Contoh: Arduino, Basis Data, Gedung A...",
            key="cat_search_box",
        )
        cat_opts = ["Semua"] + categories
        cat_idx = cat_opts.index(st.session_state.catalog_category) if st.session_state.catalog_category in cat_opts else 0
        cat_val = f2.selectbox("Kategori", cat_opts, index=cat_idx, key="cat_filter_box")
        avail_opts = ["Semua Item", "Tersedia Saja"]
        avail_idx = avail_opts.index(st.session_state.catalog_avail) if st.session_state.catalog_avail in avail_opts else 0
        avail_val = f3.selectbox("Ketersediaan", avail_opts, index=avail_idx, key="cat_avail_box")
        sort_val = f4.selectbox("Urutkan", ["Stok Terbanyak", "Nama A-Z", "Kode"], key="cat_sort_box")

        st.session_state.catalog_search = search_val
        st.session_state.catalog_category = cat_val
        st.session_state.catalog_avail = avail_val

    shown = inventory.copy()
    if search_val.strip():
        q = search_val.strip().lower()
        mask = shown[["kode", "nama", "lokasi", "keterangan"]].astype(str).apply(lambda c: c.str.lower().str.contains(q, na=False)).any(axis=1)
        shown = shown[mask]
    if cat_val != "Semua":
        shown = shown[shown["kategori"] == cat_val]
    if avail_val == "Tersedia Saja":
        shown = shown[(shown["stok"] > 0) & (shown["kondisi"] != "Maintenance")]

    sort_map = {"Stok Terbanyak": ("stok", False), "Nama A-Z": ("nama", True), "Kode": ("kode", True)}
    col_name, asc = sort_map[sort_val]
    return shown.sort_values(col_name, ascending=asc)


def render_katalog(inventory: pd.DataFrame, categories: list[str], settings: dict) -> None:
    """Halaman khusus penjelajahan dan filter katalog fasilitas."""
    section_header(
        "Katalog fasilitas & inventaris kampus",
        "Jelajahi ketersediaan buku, alat lab, dan ruangan. Klik 'Pinjam fasilitas ini' untuk lanjut ke halaman pengajuan & pembayaran.",
    )
    shown = _filter_catalog(inventory, categories)
    st.caption(f"Menampilkan **{len(shown)}** dari **{len(inventory)}** item terdaftar.")

    if shown.empty:
        st.info("Tidak ada fasilitas yang cocok dengan filter pencarian.", icon=":material/search_off:")
        return

    grid_items = list(shown.iterrows())
    for i in range(0, len(grid_items), 3):
        cols = st.columns(3, gap="medium")
        for col, (_, row) in zip(cols, grid_items[i : i + 3]):
            with col:
                if render_item_card(row, key_prefix="cat_pick", selected_kode=st.session_state.selected_kode, detailed=True):
                    go_to("Ajukan Pinjam", kode=str(row["kode"]))
                    st.rerun()
