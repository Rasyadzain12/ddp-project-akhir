from __future__ import annotations

from datetime import date
import pandas as pd
import streamlit as st

from logic import PAYMENT_METHODS, enrich_transactions_status, money, return_loan
from ui import DATA, format_id_date, section_header


def render_pengembalian(transactions: pd.DataFrame, settings: dict) -> None:
    section_header(
        "Pengembalian fasilitas & penyelesaian transaksi",
        "Pilih transaksi aktif untuk mengembalikan stok dan menghitung denda keterlambatan secara otomatis.",
    )
    fine_per_day = int(settings["fine_per_day"])
    enriched = enrich_transactions_status(transactions, fine_per_day)
    active = enriched[enriched["status"] == "Dipinjam"] if len(enriched) else enriched

    user = st.session_state.get("auth_user")
    if st.session_state.get("auth_role") == "user" and user and len(active):
        scope = st.radio(
            "Tampilkan transaksi",
            ["Semua Aktif", "Pinjaman Saya"],
            horizontal=True,
            key="return_scope_filter",
        )
        if scope == "Pinjaman Saya":
            active = active[active["nim"].astype(str) == str(user["nim"])]

    overdue_cnt = int((active["hari_terlambat"] > 0).sum()) if len(active) else 0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Peminjaman aktif", len(active), border=True, height="stretch")
    m2.metric("Dalam tenggat", len(active) - overdue_cnt, border=True, height="stretch")
    m3.metric("Melewati tenggat", overdue_cnt, border=True, height="stretch")
    m4.metric("Tarif denda", f"{money(fine_per_day)}/hari", border=True, height="stretch")
    st.markdown("")

    if active.empty:
        st.success("Tidak ada peminjaman aktif pada tampilan ini.", icon=":material/check_circle:")
        return

    ret_left, ret_right = st.columns([1.05, 1.45], gap="large")
    with ret_left:
        with st.container(border=True):
            st.subheader(":material/assignment_return: Proses pengembalian")
            tid = st.selectbox(
                "Pilih transaksi aktif",
                active["id_transaksi"].tolist(),
                format_func=lambda t: f"{t} — {active.loc[active['id_transaksi'] == t, 'nama'].iloc[0]} ({active.loc[active['id_transaksi'] == t, 'nama_item'].iloc[0]})",
                key="return_tid_select",
            )
            sel_trx = active.loc[active["id_transaksi"] == tid].iloc[0]
            actual_date = st.date_input("Tanggal barang dikembalikan", value=date.today(), format="DD/MM/YYYY", key="return_actual_date")

            due_dt = date.fromisoformat(str(sel_trx["jatuh_tempo"])[:10])
            preview_late = max(0, (actual_date - due_dt).days)
            preview_fee = preview_late * fine_per_day

            if preview_late > 0:
                st.warning(f"Terlambat **{preview_late} hari** dari jatuh tempo ({format_id_date(sel_trx['jatuh_tempo'])}). Estimasi denda: **{money(preview_fee)}**.", icon=":material/schedule:")
                st.selectbox("Metode pembayaran denda", PAYMENT_METHODS, key="return_fine_method")
            else:
                st.info(f"Dikembalikan tepat waktu (jatuh tempo {format_id_date(sel_trx['jatuh_tempo'])}). Denda: **Rp0**.", icon=":material/verified:")

            if st.button("Konfirmasi pengembalian", type="primary", icon=":material/check_circle:", width="stretch", key="confirm_return_btn"):
                try:
                    _, fee = return_loan(DATA, tid, actual_date)
                    st.toast(f"Pengembalian {tid} selesai. Denda: {money(fee)}", icon=":material/check_circle:")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))

    with ret_right:
        with st.container(border=True):
            st.subheader(":material/list_alt: Daftar peminjaman aktif")
            st.dataframe(
                active[["id_transaksi", "nama", "nim", "nama_item", "jumlah", "tanggal_pinjam", "jatuh_tempo", "hari_terlambat", "estimasi_denda"]],
                hide_index=True,
                column_config={
                    "id_transaksi": st.column_config.TextColumn("ID"),
                    "nama": st.column_config.TextColumn("Peminjam"),
                    "nim": st.column_config.TextColumn("NIM"),
                    "nama_item": st.column_config.TextColumn("Fasilitas"),
                    "jumlah": st.column_config.NumberColumn("Qty"),
                    "tanggal_pinjam": st.column_config.TextColumn("Tgl Pinjam"),
                    "jatuh_tempo": st.column_config.TextColumn("Jatuh Tempo"),
                    "hari_terlambat": st.column_config.NumberColumn("Telat (Hari)"),
                    "estimasi_denda": st.column_config.NumberColumn("Est. Denda", format="Rp%d"),
                },
            )
