from __future__ import annotations

import html
from datetime import date, timedelta
import pandas as pd
import streamlit as st

from calendar_component import date_range_calendar
from logic import PAYMENT_METHODS, calculate_loan_fee, create_loan, get_item_booked_dates, money
from ui import (
    DATA,
    category_badge_style,
    condition_badge,
    format_id_date,
    go_to,
    resolve_item_image_uri,
    section_header,
)


def _render_receipt_banner(settings: dict) -> None:
    rc = st.session_state.last_receipt
    if not rc:
        return
    fine_per_day = int(settings["fine_per_day"])
    with st.container(border=True):
        st.success(
            f"**Peminjaman tercatat!** Nomor transaksi: **{rc['id']}** · Status Pembayaran: **{rc.get('status_bayar', 'Lunas')}**",
            icon=":material/check_circle:",
        )
        receipt_text = (
            f"BUKTI PEMINJAMAN & PEMBAYARAN RUANGKAMPUS ({settings['campus_name']})\n"
            f"ID Transaksi : {rc['id']}\n"
            f"Peminjam     : {rc['nama']} ({rc['nim']})\n"
            f"Item         : {rc['kode']} - {rc['nama_item']}\n"
            f"Jumlah       : {rc['jumlah']} unit\n"
            f"Periode      : {rc['mulai']} s/d {rc['selesai']}\n"
            f"Keperluan    : {rc['keperluan'] or '-'}\n"
            f"Total Bayar  : {money(rc.get('biaya_pinjam', 0))} ({rc.get('metode_bayar', '-')})\n"
            f"Status Bayar : {rc.get('status_bayar', 'Lunas')}\n"
            f"Tarif Denda  : {money(fine_per_day)}/hari keterlambatan\n"
        )
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        c1.caption(
            f"Peminjam: **{rc['nama']}** · Item: **{rc['nama_item']}** ({rc['jumlah']} unit) · "
            f"Total: **{money(rc.get('biaya_pinjam', 0))}** ({rc.get('metode_bayar', '-')})"
        )
        c2.download_button(
            "Unduh bukti (.txt)",
            data=receipt_text.encode("utf-8"),
            file_name=f"{rc['id']}_bukti.txt",
            mime="text/plain",
            icon=":material/download:",
            width="stretch",
            key="download_receipt_btn",
        )


def _render_selected_spotlight(sel_row) -> None:
    img_uri = resolve_item_image_uri(sel_row["gambar"], sel_row["kategori"])
    cat_bg, cat_fg = category_badge_style(sel_row["kategori"])
    cond_bg, cond_fg = condition_badge(sel_row["kondisi"])
    st.html(
        f"""
        <div style="display:flex;align-items:center;gap:14px;background:#FFFFFF;border:1px solid #E2DDD2;border-radius:16px;padding:12px 16px;margin-bottom:14px;">
            <img src="{img_uri}" alt="{html.escape(sel_row['nama'])}" style="width:78px;height:60px;object-fit:cover;border-radius:10px;flex-shrink:0;">
            <div style="flex:1;min-width:180px;">
                <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:4px;">
                    <span class="rk-badge" style="background:{cat_bg};color:{cat_fg};">{html.escape(sel_row['kategori'])}</span>
                    <span class="rk-badge" style="background:{cond_bg};color:{cond_fg};">{int(sel_row['stok'])} unit siap</span>
                    <span style="font-family:monospace;font-size:11px;color:#6B7379;">{html.escape(sel_row['kode'])}</span>
                </div>
                <div style="font-size:15.5px;font-weight:700;color:#171C20;">{html.escape(sel_row['nama'])}</div>
                <div style="font-size:12px;color:#656E75;">{html.escape(sel_row['lokasi'] or 'Kampus')} · Maksimal {int(sel_row['maks_hari'])} hari</div>
            </div>
        </div>
        """
    )


def _payment_instruction(method: str, total_fee: int, kode: str, nim: str) -> str:
    ref_suffix = (nim[-4:] if len(nim) >= 4 else "0001")
    if method == "QRIS Kampus":
        return f"Kode QRIS: `QRIS-RK-{kode}-{ref_suffix}` · Total **{money(total_fee)}** (status otomatis tercatat **Lunas** setelah konfirmasi)."
    if method == "Transfer Bank":
        return f"Virtual Account Kampus: `8810-00{ref_suffix}` · Total **{money(total_fee)}** (status otomatis tercatat **Lunas** setelah konfirmasi)."
    return f"Bayar tunai sebesar **{money(total_fee)}** di Loket Sarana saat pengambilan barang (status tercatat **Bayar di Loket**)."


def render_pinjam(inventory: pd.DataFrame, settings: dict) -> None:
    """Halaman khusus pengajuan peminjaman, kalender jadwal, dan pembayaran sederhana."""
    head_l, head_r = st.columns([3.5, 1], vertical_alignment="center")
    with head_l:
        section_header(
            "Pengajuan peminjaman & pembayaran",
            "Lengkapi data peminjaman, pilih rentang tanggal di kalender, lalu selesaikan pembayaran sederhana.",
        )
    with head_r:
        if st.button("Kembali ke Katalog", icon=":material/arrow_back:", width="stretch", key="back_to_catalog_btn"):
            go_to("Katalog")
            st.rerun()

    _render_receipt_banner(settings)

    available_df = inventory[(inventory["stok"] > 0) & (inventory["kondisi"] != "Maintenance")] if len(inventory) else inventory
    if available_df.empty:
        st.warning("Saat ini semua item sedang habis dipinjam atau dalam perawatan.", icon=":material/inventory:")
        return

    avail_codes = available_df["kode"].tolist()
    if st.session_state.selected_kode not in avail_codes:
        st.session_state.selected_kode = avail_codes[0]

    sel_preview = available_df.loc[available_df["kode"] == st.session_state.selected_kode].iloc[0]
    _render_selected_spotlight(sel_preview)

    user = st.session_state.get("auth_user") or {}
    default_nama = user.get("nama", "")
    default_nim = user.get("nim", "")

    form_col, cal_col = st.columns([1.0, 1.35], gap="large")
    with form_col:
        with st.container(border=True):
            st.subheader(":material/assignment: Detail Peminjaman")
            selected_kode = st.selectbox(
                "Pilih fasilitas / buku yang dipinjam",
                avail_codes,
                index=avail_codes.index(st.session_state.selected_kode),
                format_func=lambda k: f"{k} — {available_df.loc[available_df['kode'] == k, 'nama'].iloc[0]} (stok {int(available_df.loc[available_df['kode'] == k, 'stok'].iloc[0])})",
                key="loan_item_select",
            )
            st.session_state.selected_kode = selected_kode
            sel_row = available_df.loc[available_df["kode"] == selected_kode].iloc[0]
            max_qty = max(1, int(sel_row["stok"]))
            item_max_days = int(sel_row["maks_hari"])

            booked_map, active_bookings = get_item_booked_dates(DATA, selected_kode)
            if active_bookings:
                lines = ", ".join(f"{b['nama']} ({b['jumlah']} unit: {format_id_date(b['mulai'])}–{format_id_date(b['selesai'])})" for b in active_bookings[:3])
                st.info(f"Unit sedang digunakan oleh: {lines}. Sisa stok tersedia: **{max_qty} unit**.", icon=":material/event_busy:")
            else:
                st.caption(f"Lokasi: **{sel_row['lokasi'] or 'Kampus'}** · Maksimal pinjam: **{item_max_days} hari** · Tersedia **{max_qty} unit**.")

            borrower_name = st.text_input("Nama lengkap", value=default_nama, placeholder="Nama mahasiswa / dosen", key="loan_borrower_name")
            borrower_nim = st.text_input("NIM / nomor identitas", value=default_nim, placeholder="Minimal 5 karakter", key="loan_borrower_nim")
            borrower_qty = st.number_input("Jumlah unit", min_value=1, max_value=max_qty, value=1, key="loan_qty")
            borrower_note = st.text_input("Keperluan peminjaman (opsional)", placeholder="Contoh: Praktikum IoT / Diskusi kelompok", key="loan_purpose")

    with cal_col:
        st.session_state.cal_start = max(date.today(), st.session_state.cal_start)
        st.session_state.cal_end = max(st.session_state.cal_start, st.session_state.cal_end)
        if (st.session_state.cal_end - st.session_state.cal_start).days > item_max_days:
            st.session_state.cal_end = st.session_state.cal_start + timedelta(days=item_max_days)

        cal_ver = st.session_state.get("cal_ver", 0)
        picked_start, picked_end = date_range_calendar(
            key=f"loan_swipe_calendar_{cal_ver}",
            start_date=st.session_state.cal_start,
            end_date=st.session_state.cal_end,
            min_date=date.today(),
            max_days=item_max_days,
            booked_map=booked_map,
        )

        st.session_state.cal_start = picked_start
        st.session_state.cal_end = picked_end
        st.session_state["loan_manual_date_input"] = (picked_start, picked_end)

        def _sync_manual_dates() -> None:
            val = st.session_state.get("loan_manual_date_input")
            if isinstance(val, tuple) and len(val) == 2:
                st.session_state.cal_start, st.session_state.cal_end = val
                st.session_state["cal_ver"] = st.session_state.get("cal_ver", 0) + 1

        with st.expander("Atau atur tanggal lewat input kalender teks", expanded=False):
            st.date_input(
                "Rentang tanggal manual",
                min_value=date.today(),
                max_value=date.today() + timedelta(days=365),
                format="DD/MM/YYYY",
                key="loan_manual_date_input",
                on_change=_sync_manual_dates,
            )

    dur_days = (picked_end - picked_start).days
    bill_days = max(1, dur_days)
    dur_display = "1 hari (hari yang sama)" if dur_days == 0 else f"{dur_days} hari"
    fee_rate = int(settings.get("loan_fee_per_day", 2000))
    total_fee = calculate_loan_fee(DATA, int(borrower_qty), bill_days)

    # ── Simple Payment & Checkout Card ───────────────────────────────────────
    with st.container(border=True):
        st.subheader(":material/payments: Pembayaran Sederhana")
        pay_l, pay_r = st.columns([1.35, 1.0], gap="large", vertical_alignment="center")

        with pay_l:
            pay_method = st.radio(
                "Pilih metode pembayaran",
                PAYMENT_METHODS,
                horizontal=True,
                key="loan_payment_method",
            )
            st.info(_payment_instruction(pay_method, total_fee, selected_kode, borrower_nim), icon=":material/qr_code_2:")

        with pay_r:
            st.html(
                f"""
                <div style="background:#FAF8F4;border:1px solid #E2DDD2;border-radius:14px;padding:12px 14px;margin-bottom:10px;">
                    <div style="font-size:12px;color:#6B7379;display:flex;justify-content:space-between;margin-bottom:4px;">
                        <span>{int(borrower_qty)}× {html.escape(sel_row['nama'])}</span>
                        <span>{dur_display}</span>
                    </div>
                    <div style="font-size:12px;color:#6B7379;display:flex;justify-content:space-between;margin-bottom:6px;">
                        <span>Tarif layanan ({bill_days}h × {money(fee_rate)})</span>
                        <span>{money(total_fee)}</span>
                    </div>
                    <div style="border-top:1px solid #E2DDD2;padding-top:6px;display:flex;justify-content:space-between;align-items:center;">
                        <span style="font-size:13px;font-weight:700;color:#171C20;">Total Pembayaran</span>
                        <span style="font-size:18px;font-weight:800;color:#183442;">{money(total_fee)}</span>
                    </div>
                </div>
                """
            )
            btn_label = "Ajukan & Bayar di Loket" if pay_method == "Tunai di Loket" else "Bayar & Ajukan Peminjaman"
            submit_loan = st.button(btn_label, type="primary", icon=":material/check_circle:", width="stretch", key="submit_loan_btn")

        if submit_loan:
            try:
                tid = create_loan(
                    DATA, borrower_name, borrower_nim, selected_kode,
                    int(borrower_qty), bill_days, picked_start, picked_end,
                    borrower_note, metode_bayar=pay_method, biaya_pinjam=total_fee,
                )
                pay_status = "Bayar di Loket" if pay_method == "Tunai di Loket" else "Lunas"
                st.session_state.last_receipt = {
                    "id": tid, "nama": borrower_name.strip(), "nim": borrower_nim.strip(),
                    "kode": selected_kode, "nama_item": str(sel_row["nama"]),
                    "jumlah": int(borrower_qty), "mulai": picked_start.isoformat(),
                    "selesai": picked_end.isoformat(), "keperluan": borrower_note.strip(),
                    "biaya_pinjam": total_fee, "metode_bayar": pay_method, "status_bayar": pay_status,
                }
                st.toast(f"Transaksi {tid} berhasil dicatat ({pay_status})!", icon=":material/check_circle:")
                st.rerun()
            except ValueError as err:
                st.error(str(err), icon=":material/error:")
