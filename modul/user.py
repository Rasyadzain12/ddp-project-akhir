from datetime import date, timedelta
import streamlit as st

from modul.helpers import (
    DATA,
    date_range_calendar,
    format_id_date,
    go_to,
    hero_photo_path,
    render_arch_kpi_strip,
    render_flow_steps,
    render_item_card,
    render_item_spotlight,
    render_payment_summary_box,
    render_qris_card,
    reset_catalog_filters,
    resolve_item_image_path,
    save_payment_proof,
    section_header,
    show_guide_dialog,
    time_greeting,
)
from modul.logic import (
    PAYMENT_METHODS,
    calculate_loan_fee,
    create_loan,
    enrich_transactions_status,
    filter_transactions,
    get_item_booked_dates,
    money,
    return_loan,
    submit_payment_proof,
)


# =============================================================================
# 1. HALAMAN BERANDA (100% PYTHON)
# =============================================================================
def _render_hero_banner(inventory, transactions, settings):
    user = st.session_state.get("auth_user") or {}
    role = st.session_state.get("auth_role")
    is_admin = (role == "admin")
    display_name = "Administrator" if is_admin else user.get("nama", "User")
    total_units = int(inventory["stok"].sum()) if len(inventory) else 0
    active_cnt = int((transactions["status"] == "Dipinjam").sum()) if len(transactions) else 0
    greeting_line = (
        f"{time_greeting()}, {display_name} · {active_cnt} transaksi aktif"
        if is_admin
        else f"{time_greeting()}, {display_name} · {total_units} unit siap pinjam"
    )

    with st.container(border=True):
        hero_l, hero_r = st.columns([1.25, 1.0], gap="large", vertical_alignment="center")
        with hero_l:
            st.badge(greeting_line, icon=":material/waving_hand:", color="green")
            st.caption(f"PERPUSTAKAAN — LABORATORIUM — FASILITAS · {settings['campus_name'].upper()}")
            st.title("Ruang Kampus Terpadu")
            st.write(
                "Akses koleksi buku referensi, instrumen laboratorium, dan ruang kegiatan secara real-time "
                "dalam satu portal dengan pengajuan, pembayaran QRIS, dan persetujuan admin."
            )
            b1, b2 = st.columns(2)
            if b1.button("Jelajahi Katalog", key="hero_explore_btn", type="primary", icon=":material/arrow_forward:", width="stretch"):
                go_to("Katalog")
                st.rerun()
            if b2.button("Lihat Panduan", key="hero_guide_btn", type="secondary", icon=":material/play_circle:", width="stretch"):
                show_guide_dialog(settings)
        with hero_r:
            st.image(hero_photo_path(), width="stretch")


def _render_bento_summary(inventory, transactions, settings):
    total_types = len(inventory)
    total_units = int(inventory["stok"].sum()) if total_types else 0
    active_cnt = int((transactions["status"] == "Dipinjam").sum()) if len(transactions) else 0

    b1, b2 = st.columns([1.25, 1.0], gap="medium")
    with b1:
        with st.container(border=True, height="stretch"):
            ready = inventory[(inventory["stok"] > 0) & (inventory["kondisi"] != "Maintenance")] if total_types else inventory
            pool = ready if len(ready) else inventory
            if len(pool):
                idx = st.session_state.featured_idx % len(pool)
                feat = pool.iloc[idx]
                img_path = resolve_item_image_path(feat["gambar"], feat["kategori"])
                f_img, f_info = st.columns([1, 1.35], gap="medium", vertical_alignment="center")
                with f_img:
                    if img_path:
                        st.image(img_path, width="stretch")
                with f_info:
                    st.badge(f"Fasilitas Unggulan · {idx + 1:02d}/{len(pool):02d}", color="orange")
                    st.markdown(f"#### {feat['nama']}")
                    st.caption(feat["keterangan"] or "Siap digunakan untuk kegiatan akademik.")
                    st.caption(f"{int(feat['stok'])} unit siap · Maks {int(feat['maks_hari'])} hari · {feat['lokasi'] or 'Kampus'}")
                nav_a, nav_b, nav_c = st.columns([1, 1, 2])
                if nav_a.button("‹ Sebelumnya", key="feat_prev", width="stretch"):
                    st.session_state.featured_idx = (idx - 1) % len(pool)
                    st.rerun()
                if nav_b.button("Berikutnya ›", key="feat_next", width="stretch"):
                    st.session_state.featured_idx = (idx + 1) % len(pool)
                    st.rerun()
                if nav_c.button("Pinjam Item Ini", key="feat_borrow_btn", type="primary", icon=":material/arrow_forward:", width="stretch"):
                    go_to("Ajukan Pinjam", kode=str(feat["kode"]))
                    st.rerun()
            else:
                st.info("Belum ada fasilitas terdaftar.", icon=":material/inventory_2:")

    with b2:
        with st.container(border=True, height="stretch"):
            st.subheader("Ringkasan & Layanan Cepat")
            m1, m2, m3 = st.columns(3)
            m1.metric("Jenis Fasilitas", f"{total_types}+")
            m2.metric("Unit Siap", total_units)
            m3.metric("Aktif Dipinjam", active_cnt)
            st.divider()
            st.markdown("**Pantau Pengajuan, Tagihan & Pengembalian**")
            st.caption("Cek status persetujuan admin, unggah bukti pelunasan, atau kembalikan barang tepat waktu.")
            if st.session_state.get("auth_role") == "admin":
                q_a, q_b = st.columns(2)
                if q_a.button("Pengembalian", key="home_open_return_btn", type="secondary", icon=":material/assignment_return:", width="stretch"):
                    go_to("Pengembalian")
                    st.rerun()
                if q_b.button("Buka Panel Admin", key="home_open_admin_btn", type="primary", icon=":material/admin_panel_settings:", width="stretch"):
                    go_to("Admin")
                    st.rerun()
            else:
                if st.button("Buka Pengembalian & Tagihan", key="home_open_return_btn", type="primary", icon=":material/assignment_return:", width="stretch"):
                    go_to("Pengembalian")
                    st.rerun()


def _render_search_dock(categories):
    with st.container(border=True):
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


def render_beranda(inventory, transactions, categories, settings):
    """Halaman Beranda utama untuk user dan admin."""
    _render_hero_banner(inventory, transactions, settings)
    _render_bento_summary(inventory, transactions, settings)
    _render_search_dock(categories)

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


# =============================================================================
# 2. HALAMAN KATALOG (CARI & PILIH FASILITAS)
# =============================================================================
def _filter_catalog(inventory, categories):
    cat_opts = ["Semua"] + categories
    avail_opts = ["Semua Item", "Tersedia Saja", "Stok Habis / Perawatan"]
    sort_opts = ["Stok Terbanyak", "Nama A-Z", "Kode"]

    if "cat_search_box" not in st.session_state:
        st.session_state["cat_search_box"] = st.session_state.catalog_search
    if "cat_filter_box" not in st.session_state or st.session_state["cat_filter_box"] not in cat_opts:
        st.session_state["cat_filter_box"] = (
            st.session_state.catalog_category if st.session_state.catalog_category in cat_opts else "Semua"
        )
    if "cat_avail_box" not in st.session_state or st.session_state["cat_avail_box"] not in avail_opts:
        st.session_state["cat_avail_box"] = (
            st.session_state.catalog_avail if st.session_state.catalog_avail in avail_opts else "Semua Item"
        )
    if "cat_sort_box" not in st.session_state or st.session_state["cat_sort_box"] not in sort_opts:
        st.session_state["cat_sort_box"] = "Stok Terbanyak"

    with st.container(border=True):
        f1, f2, f3, f4, f5 = st.columns([2.2, 1.4, 1.4, 1.2, 0.85], vertical_alignment="bottom")
        search_val = f1.text_input(
            "Cari item, kode, atau lokasi",
            placeholder="Contoh: Arduino, Basis Data, Gedung A...",
            key="cat_search_box",
        )
        cat_val = f2.selectbox("Kategori", cat_opts, key="cat_filter_box")
        avail_val = f3.selectbox("Ketersediaan", avail_opts, key="cat_avail_box")
        sort_val = f4.selectbox("Urutkan", sort_opts, key="cat_sort_box")
        f5.button("Reset", icon=":material/restart_alt:", width="stretch", key="cat_reset_btn", on_click=reset_catalog_filters)

        st.session_state.catalog_search = search_val
        st.session_state.catalog_category = cat_val
        st.session_state.catalog_avail = avail_val

    shown = inventory.copy()
    q = search_val.strip().lower()
    if q and len(shown):
        cocok = []
        for _, row in shown.iterrows():
            teks = f"{row['kode']} {row['nama']} {row['lokasi']} {row['keterangan']}".lower()
            cocok.append(q in teks)
        shown = shown[cocok]

    if cat_val != "Semua":
        shown = shown[shown["kategori"] == cat_val]
    if avail_val == "Tersedia Saja":
        shown = shown[(shown["stok"] > 0) & (shown["kondisi"] != "Maintenance")]
    elif avail_val == "Stok Habis / Perawatan":
        shown = shown[(shown["stok"] <= 0) | (shown["kondisi"] == "Maintenance")]

    if sort_val == "Stok Terbanyak":
        return shown.sort_values("stok", ascending=False)
    if sort_val == "Nama A-Z":
        return shown.sort_values("nama", ascending=True)
    return shown.sort_values("kode", ascending=True)


def render_katalog(inventory, categories, settings):
    """Halaman khusus penjelajahan dan filter katalog fasilitas."""
    section_header(
        "Katalog fasilitas & inventaris kampus",
        "Jelajahi ketersediaan buku, alat lab, dan ruangan. Klik 'Pinjam fasilitas ini' untuk lanjut ke halaman pengajuan & pembayaran.",
        eyebrow="KOLEKSI KAMPUS",
    )
    render_flow_steps(["Pilih Fasilitas", "Atur Tanggal & Data", "Bayar & Unggah Bukti", "Verifikasi Admin"], current_idx=0)
    st.markdown("")

    shown = _filter_catalog(inventory, categories)
    ready_cnt = int(((shown["stok"] > 0) & (shown["kondisi"] != "Maintenance")).sum()) if len(shown) else 0
    render_arch_kpi_strip([
        ("DITAMPILKAN", f"{len(shown)} dari {len(inventory)}", "Item sesuai filter"),
        ("SIAP PINJAM", ready_cnt, "Item stok tersedia"),
        ("TOTAL UNIT", int(shown["stok"].sum()) if len(shown) else 0, "Unit pada hasil ini"),
    ])
    st.markdown("")

    if shown.empty:
        st.info("Tidak ada fasilitas yang cocok dengan filter pencarian.", icon=":material/search_off:")
        st.button("Tampilkan semua fasilitas", icon=":material/restart_alt:", key="cat_empty_reset_btn", on_click=reset_catalog_filters)
        return

    grid_items = list(shown.iterrows())
    for i in range(0, len(grid_items), 3):
        cols = st.columns(3, gap="medium")
        for col, (_, row) in zip(cols, grid_items[i : i + 3]):
            with col:
                if render_item_card(row, key_prefix="cat_pick", selected_kode=st.session_state.selected_kode, detailed=True):
                    go_to("Ajukan Pinjam", kode=str(row["kode"]))
                    st.rerun()


# =============================================================================
# 3. HALAMAN AJUKAN PINJAM & PEMBAYARAN SEDERHANA
# =============================================================================
def _render_receipt_banner(settings):
    rc = st.session_state.last_receipt
    if not rc:
        return
    fine_per_day = int(settings["fine_per_day"])
    with st.container(border=True):
        st.info(
            f"**Pengajuan terkirim!** Nomor transaksi: **{rc['id']}** · Status Peminjaman: **{rc.get('status_pinjam', 'Menunggu Persetujuan')}** · Status Pembayaran: **{rc.get('status_bayar', 'Menunggu Konfirmasi')}**",
            icon=":material/hourglass_top:",
        )
        receipt_text = (
            f"BUKTI PENGAJUAN PEMINJAMAN RUANGKAMPUS ({settings['campus_name']})\n"
            f"ID Transaksi : {rc['id']}\n"
            f"Peminjam     : {rc['nama']} ({rc['nim']})\n"
            f"Item         : {rc['kode']} - {rc['nama_item']}\n"
            f"Jumlah       : {rc['jumlah']} unit\n"
            f"Periode      : {rc['mulai']} s/d {rc['selesai']}\n"
            f"Keperluan    : {rc['keperluan'] or '-'}\n"
            f"Status Pinjam: {rc.get('status_pinjam', 'Menunggu Persetujuan')}\n"
            f"Total Bayar  : {money(rc.get('biaya_pinjam', 0))} ({rc.get('metode_bayar', '-')})\n"
            f"Status Bayar : {rc.get('status_bayar', 'Menunggu Konfirmasi')}\n"
            f"Tarif Denda  : {money(fine_per_day)}/hari keterlambatan\n"
        )
        c1, c2, c3 = st.columns([2.6, 1.1, 1.2], vertical_alignment="center")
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
        if c3.button("Pantau Status", type="primary", icon=":material/arrow_forward:", width="stretch", key="receipt_to_return_btn"):
            go_to("Pengembalian")
            st.rerun()


def _payment_instruction(method, total_fee, kode, nim):
    ref_suffix = nim[-4:] if len(nim) >= 4 else "0001"
    if method == "QRIS Kampus":
        return f"Kode QRIS: `QRIS-RK-{kode}-{ref_suffix}` · Total **{money(total_fee)}** (status pembayaran akan dikonfirmasi **Lunas / Belum Lunas** oleh admin)."
    if method == "Transfer Bank":
        return f"Virtual Account Kampus: `8810-00{ref_suffix}` · Total **{money(total_fee)}** (admin akan memverifikasi transfer & menyetujui peminjaman Anda)."
    return f"Bayar tunai sebesar **{money(total_fee)}** di Loket Sarana setelah pengajuan disetujui admin (status awal **Belum Lunas (Loket)**)."


def render_pinjam(inventory, settings):
    """Halaman khusus pengajuan peminjaman, jadwal kalender, dan bukti pembayaran."""
    head_l, head_r = st.columns([3.5, 1], vertical_alignment="center")
    with head_l:
        section_header(
            "Pengajuan peminjaman & pembayaran",
            "Lengkapi data peminjaman, pilih rentang tanggal, lalu kirim pengajuan beserta bukti bayar.",
        )
    with head_r:
        if st.button("Kembali ke Katalog", icon=":material/arrow_back:", width="stretch", key="back_to_catalog_btn"):
            go_to("Katalog")
            st.rerun()

    step_idx = 3 if st.session_state.last_receipt else 1
    render_flow_steps(["Pilih Fasilitas", "Atur Tanggal & Data", "Bayar & Unggah Bukti", "Verifikasi Admin"], current_idx=step_idx)
    st.markdown("")

    _render_receipt_banner(settings)

    available_df = inventory[(inventory["stok"] > 0) & (inventory["kondisi"] != "Maintenance")] if len(inventory) else inventory
    if available_df.empty:
        st.warning("Saat ini semua item sedang habis dipinjam atau dalam perawatan.", icon=":material/inventory:")
        return

    avail_codes = available_df["kode"].tolist()
    if st.session_state.selected_kode not in avail_codes:
        st.session_state.selected_kode = avail_codes[0]

    label_item = {
        row["kode"]: f"{row['kode']} — {row['nama']} (stok {int(row['stok'])})"
        for _, row in available_df.iterrows()
    }

    sel_preview = available_df.loc[available_df["kode"] == st.session_state.selected_kode].iloc[0]
    render_item_spotlight(sel_preview)

    user = st.session_state.get("auth_user") or {}
    cal_col, form_col = st.columns([1.3, 1.0], gap="large")

    with form_col:
        with st.container(border=True):
            st.subheader(":material/assignment: Detail Peminjaman")
            selected_kode = st.selectbox(
                "Pilih fasilitas / buku yang dipinjam",
                avail_codes,
                index=avail_codes.index(st.session_state.selected_kode),
                format_func=label_item.get,
                key="loan_item_select",
            )
            st.session_state.selected_kode = selected_kode
            sel_row = available_df.loc[available_df["kode"] == selected_kode].iloc[0]
            max_qty = max(1, int(sel_row["stok"]))
            item_max_days = int(sel_row["maks_hari"])

            booked_map, active_bookings = get_item_booked_dates(DATA, selected_kode)
            if active_bookings:
                info_list = [
                    f"{b['nama']} ({b['jumlah']} unit: {format_id_date(b['mulai'])}–{format_id_date(b['selesai'])})"
                    for b in active_bookings[:3]
                ]
                st.info(f"Unit sedang digunakan oleh: {', '.join(info_list)}. Sisa stok tersedia: **{max_qty} unit**.", icon=":material/event_busy:")
            else:
                st.caption(f"Lokasi: **{sel_row['lokasi'] or 'Kampus'}** · Maksimal pinjam: **{item_max_days} hari** · Tersedia **{max_qty} unit**.")

            borrower_name = st.text_input("Nama lengkap", value=user.get("nama", ""), placeholder="Nama mahasiswa / dosen", key="loan_borrower_name")
            borrower_nim = st.text_input("NIM / nomor identitas", value=user.get("nim", ""), placeholder="Minimal 5 karakter", key="loan_borrower_nim")
            borrower_qty = st.number_input("Jumlah unit", min_value=1, max_value=max_qty, value=1, key="loan_qty")
            borrower_note = st.text_input("Keperluan peminjaman (opsional)", placeholder="Contoh: Praktikum IoT / Diskusi kelompok", key="loan_purpose")

    with cal_col:
        st.session_state.cal_start = max(date.today(), st.session_state.cal_start)
        st.session_state.cal_end = max(st.session_state.cal_start, st.session_state.cal_end)
        if (st.session_state.cal_end - st.session_state.cal_start).days > item_max_days:
            st.session_state.cal_end = st.session_state.cal_start + timedelta(days=item_max_days)

        picked_start, picked_end = date_range_calendar(
            key="loan_date_calendar",
            start_date=st.session_state.cal_start,
            end_date=st.session_state.cal_end,
            min_date=date.today(),
            max_days=item_max_days,
            booked_map=booked_map,
        )
        st.session_state.cal_start = picked_start
        st.session_state.cal_end = picked_end

    dur_days = (picked_end - picked_start).days
    bill_days = max(1, dur_days)
    dur_display = "1 hari (hari yang sama)" if dur_days == 0 else f"{dur_days} hari"
    fee_rate = int(settings.get("loan_fee_per_day", 2000))
    total_fee = calculate_loan_fee(DATA, int(borrower_qty), bill_days)

    with st.container(border=True):
        st.subheader(":material/payments: Pembayaran & Bukti Transfer")
        pay_l, pay_r = st.columns([1.35, 1.0], gap="large", vertical_alignment="top")

        with pay_l:
            pay_method = st.radio("Pilih metode pembayaran", PAYMENT_METHODS, horizontal=True, key="loan_payment_method")
            if pay_method == "QRIS Kampus":
                ref_suffix = str(borrower_nim).strip()[-4:] or "0001"
                render_qris_card(f"QRIS-RK-{selected_kode}-{ref_suffix}", total_fee, settings["campus_name"])
            else:
                st.info(_payment_instruction(pay_method, total_fee, selected_kode, borrower_nim), icon=":material/account_balance:")
            proof_file = st.file_uploader(
                "Unggah bukti transfer / QRIS (SS atau PDF)",
                type=["png", "jpg", "jpeg", "webp", "pdf"],
                key="loan_proof_file",
            )
            proof_note = st.text_input(
                "Catatan / No. Referensi Transfer (opsional bila sudah unggah gambar)",
                placeholder="Contoh: Transfer BCA a.n. Nadia / Ref #8821",
                key="loan_proof_note",
            )

        with pay_r:
            render_payment_summary_box(str(sel_row["nama"]), int(borrower_qty), dur_display, bill_days, fee_rate, total_fee)
            btn_label = "Kirim Pengajuan (Bayar di Loket)" if pay_method == "Tunai di Loket" else "Kirim Pengajuan & Bukti Bayar"
            submit_loan = st.button(btn_label, type="primary", icon=":material/send:", width="stretch", key="submit_loan_btn")

        if submit_loan:
            try:
                note_clean = proof_note.strip()
                if pay_method != "Tunai di Loket" and proof_file is None and not note_clean:
                    raise ValueError("Mohon unggah bukti transfer/QRIS atau isi nomor referensi pembayaran terlebih dahulu.")
                proof_val = note_clean
                if proof_file is not None:
                    saved_path = save_payment_proof(proof_file, selected_kode)
                    proof_val = f"{saved_path} | {note_clean}" if note_clean else saved_path

                tid = create_loan(
                    DATA, borrower_name, borrower_nim, selected_kode,
                    int(borrower_qty), bill_days, picked_start, picked_end,
                    borrower_note, metode_bayar=pay_method, biaya_pinjam=total_fee, bukti_bayar=proof_val,
                )
                pay_status = "Belum Lunas (Loket)" if pay_method == "Tunai di Loket" else "Menunggu Konfirmasi"
                st.session_state.last_receipt = {
                    "id": tid, "nama": borrower_name.strip(), "nim": borrower_nim.strip(),
                    "kode": selected_kode, "nama_item": str(sel_row["nama"]),
                    "jumlah": int(borrower_qty), "mulai": picked_start.isoformat(),
                    "selesai": picked_end.isoformat(), "keperluan": borrower_note.strip(),
                    "biaya_pinjam": total_fee, "metode_bayar": pay_method,
                    "status_pinjam": "Menunggu Persetujuan", "status_bayar": pay_status,
                }
                st.toast(f"Pengajuan {tid} dikirim — menunggu persetujuan & verifikasi pembayaran admin.", icon=":material/hourglass_top:")
                st.rerun()
            except ValueError as err:
                st.error(str(err), icon=":material/error:")


# =============================================================================
# 4. HALAMAN PENGEMBALIAN, TAGIHAN & DENDA
# =============================================================================
def _render_active_return_tab(active, fine_per_day):
    if active.empty:
        st.success("Tidak ada peminjaman aktif pada tampilan ini.", icon=":material/check_circle:")
        return

    q_active = st.text_input(
        "Filter pinjaman aktif",
        placeholder="Cari ID transaksi, fasilitas, atau nama...",
        key="return_active_search",
    )
    shown_active = filter_transactions(active, query=q_active)
    if shown_active.empty:
        st.info("Tidak ada pinjaman aktif yang cocok dengan pencarian.", icon=":material/search_off:")
        return

    label_trx = {
        row["id_transaksi"]: f"{row['id_transaksi']} — {row['nama']} ({row['nama_item']})"
        for _, row in shown_active.iterrows()
    }

    ret_left, ret_right = st.columns([1.05, 1.45], gap="large")
    with ret_left:
        with st.container(border=True):
            st.subheader(":material/assignment_return: Proses pengembalian")
            tid = st.selectbox(
                "Pilih transaksi aktif",
                shown_active["id_transaksi"].tolist(),
                format_func=label_trx.get,
                key="return_tid_select",
            )
            sel_trx = shown_active.loc[shown_active["id_transaksi"] == tid].iloc[0]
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
                shown_active[["id_transaksi", "nama", "nim", "nama_item", "jumlah", "tanggal_pinjam", "jatuh_tempo", "biaya_pinjam", "nominal_dibayar", "sisa_tagihan", "status_bayar", "hari_terlambat", "estimasi_denda"]],
                hide_index=True,
                column_config={
                    "id_transaksi": st.column_config.TextColumn("ID"),
                    "nama": st.column_config.TextColumn("Peminjam"),
                    "nim": st.column_config.TextColumn("NIM"),
                    "nama_item": st.column_config.TextColumn("Fasilitas"),
                    "jumlah": st.column_config.NumberColumn("Qty"),
                    "tanggal_pinjam": st.column_config.TextColumn("Tgl Pinjam"),
                    "jatuh_tempo": st.column_config.TextColumn("Jatuh Tempo"),
                    "biaya_pinjam": st.column_config.NumberColumn("Biaya", format="Rp%d"),
                    "nominal_dibayar": st.column_config.NumberColumn("Dibayar", format="Rp%d"),
                    "sisa_tagihan": st.column_config.NumberColumn("Sisa", format="Rp%d"),
                    "status_bayar": st.column_config.TextColumn("Status Bayar"),
                    "hari_terlambat": st.column_config.NumberColumn("Telat (Hari)"),
                    "estimasi_denda": st.column_config.NumberColumn("Est. Denda", format="Rp%d"),
                },
            )


def _render_unpaid_bills_tab(unpaid_df, settings):
    if unpaid_df.empty:
        st.success("Tidak ada tagihan peminjaman yang belum lunas.", icon=":material/verified:")
        return

    with st.container(border=True):
        st.warning(
            f"Terdapat **{len(unpaid_df)}** tagihan peminjaman yang sudah disetujui namun belum lunas. Kirim bukti pelunasan agar admin dapat mengonfirmasi.",
            icon=":material/payments:",
        )
        bill_labels = {
            r["id_transaksi"]: f"{r['id_transaksi']} — {r['nama_item']} · Tagihan {money(r['biaya_pinjam'])} ({r['status_bayar']})"
            for _, r in unpaid_df.iterrows()
        }
        u1, u2 = st.columns([1.2, 1.0], gap="medium")
        with u1:
            bill_tid = st.selectbox("Pilih tagihan yang akan dilunasi", unpaid_df["id_transaksi"].tolist(), format_func=bill_labels.get, key="bill_tid_select")
            b_row = unpaid_df.loc[unpaid_df["id_transaksi"] == bill_tid].iloc[0]
            bill_method = st.radio("Metode pelunasan", ["QRIS Kampus", "Transfer Bank"], horizontal=True, key="bill_pay_method")
            if bill_method == "QRIS Kampus":
                ref_suffix = str(b_row["nim"]).strip()[-4:] or "0001"
                render_qris_card(f"QRIS-RK-{b_row['kode_barang']}-{ref_suffix}", int(b_row["biaya_pinjam"]), settings["campus_name"])
            else:
                st.info(_payment_instruction(bill_method, int(b_row["biaya_pinjam"]), str(b_row["kode_barang"]), str(b_row["nim"])), icon=":material/account_balance:")
        with u2:
            bill_file = st.file_uploader("Unggah bukti pelunasan", type=["png", "jpg", "jpeg", "webp", "pdf"], key="bill_proof_file")
            bill_note = st.text_input("Catatan / No. Referensi", placeholder="Contoh: Pelunasan QRIS #9012", key="bill_proof_note")
            if st.button("Kirim Bukti Pelunasan", type="primary", icon=":material/upload_file:", width="stretch", key="submit_bill_proof_btn"):
                try:
                    b_note = bill_note.strip()
                    if bill_file is None and not b_note:
                        raise ValueError("Mohon unggah bukti pelunasan atau isi nomor referensi transfer.")
                    b_val = b_note
                    if bill_file is not None:
                        saved_b = save_payment_proof(bill_file, bill_tid)
                        b_val = f"{saved_b} | {b_note}" if b_note else saved_b
                    submit_payment_proof(DATA, bill_tid, bill_method, b_val)
                    st.toast(f"Bukti pelunasan {bill_tid} terkirim! Menunggu verifikasi admin.", icon=":material/check_circle:")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))


def _render_history_status_tab(scoped_df):
    hist_pool = scoped_df[scoped_df["status"].isin(["Menunggu Persetujuan", "Ditolak", "Dikembalikan"])] if len(scoped_df) else scoped_df
    if hist_pool.empty:
        st.info("Belum ada pengajuan menunggu persetujuan maupun riwayat pengembalian.", icon=":material/history:")
        return

    hf1, hf2 = st.columns([1.2, 2.2])
    hist_status = hf1.selectbox(
        "Filter status",
        ["Semua", "Menunggu Persetujuan", "Dikembalikan", "Ditolak"],
        key="user_hist_status_filter",
    )
    hist_q = hf2.text_input("Cari ID transaksi atau nama fasilitas", placeholder="Ketik kata kunci...", key="user_hist_search")
    shown_hist = filter_transactions(hist_pool, status=hist_status, query=hist_q)

    if shown_hist.empty:
        st.info("Tidak ada data riwayat sesuai filter.", icon=":material/search_off:")
        return

    st.dataframe(
        shown_hist[["id_transaksi", "nama", "nama_item", "jumlah", "tanggal_pinjam", "jatuh_tempo", "tanggal_kembali", "status", "biaya_pinjam", "denda", "nominal_dibayar", "metode_bayar", "status_bayar"]],
        hide_index=True,
        column_config={
            "id_transaksi": st.column_config.TextColumn("ID"),
            "nama": st.column_config.TextColumn("Peminjam"),
            "nama_item": st.column_config.TextColumn("Fasilitas"),
            "jumlah": st.column_config.NumberColumn("Qty"),
            "tanggal_pinjam": st.column_config.TextColumn("Mulai"),
            "jatuh_tempo": st.column_config.TextColumn("Jatuh Tempo"),
            "tanggal_kembali": st.column_config.TextColumn("Kembali"),
            "status": st.column_config.TextColumn("Status Pinjam"),
            "biaya_pinjam": st.column_config.NumberColumn("Biaya", format="Rp%d"),
            "denda": st.column_config.NumberColumn("Denda", format="Rp%d"),
            "nominal_dibayar": st.column_config.NumberColumn("Dibayar", format="Rp%d"),
            "metode_bayar": st.column_config.TextColumn("Metode"),
            "status_bayar": st.column_config.TextColumn("Status Bayar"),
        },
    )


def render_pengembalian(transactions, settings):
    """Halaman pengembalian fasilitas, tagihan pelunasan user, status pengajuan, dan riwayat."""
    section_header(
        "Pengembalian, tagihan & status pengajuan",
        "Pantau pengajuan menunggu persetujuan, lunasi tagihan pembayaran, dan proses pengembalian dengan denda otomatis.",
    )
    fine_per_day = int(settings["fine_per_day"])
    enriched = enrich_transactions_status(transactions, fine_per_day)

    user = st.session_state.get("auth_user")
    scoped = enriched
    if st.session_state.get("auth_role") == "user" and user and len(enriched):
        scope = st.radio(
            "Cakupan transaksi",
            ["Pinjaman Saya", "Semua Transaksi Kampus"],
            horizontal=True,
            key="return_scope_filter",
        )
        if scope == "Pinjaman Saya":
            scoped = enriched[enriched["nim"].astype(str) == str(user["nim"])]

    active = scoped[scoped["status"] == "Dipinjam"] if len(scoped) else scoped
    unpaid_df = scoped[(scoped["status"] == "Dipinjam") & (scoped["status_bayar"] != "Lunas")] if len(scoped) else scoped
    pending_cnt = int((scoped["status"] == "Menunggu Persetujuan").sum()) if len(scoped) else 0
    overdue_cnt = int((active["hari_terlambat"] > 0).sum()) if len(active) else 0
    hist_cnt = int(scoped["status"].isin(["Menunggu Persetujuan", "Ditolak", "Dikembalikan"]).sum()) if len(scoped) else 0

    render_arch_kpi_strip([
        ("MENUNGGU ADMIN", pending_cnt, "Pengajuan belum dikonfirmasi"),
        ("TAGIHAN BELUM LUNAS", len(unpaid_df), "Perlu kirim bukti pelunasan"),
        ("AKTIF DIPINJAM", len(active), f"Terlambat: {overdue_cnt} transaksi"),
        ("TARIF DENDA", f"{money(fine_per_day)}/h", "Denda keterlambatan harian"),
    ])
    st.markdown("")

    if len(unpaid_df):
        st.info(
            f"Ada **{len(unpaid_df)}** tagihan peminjaman yang belum lunas. Buka tab **Tagihan & Pelunasan** di bawah untuk mengirim bukti bayar.",
            icon=":material/payments:",
        )

    tab_act, tab_bill, tab_hist = st.tabs([
        f":material/assignment_return: Pinjaman Aktif & Pengembalian ({len(active)})",
        f":material/payments: Tagihan & Pelunasan ({len(unpaid_df)})",
        f":material/history: Status Pengajuan & Riwayat ({hist_cnt})",
    ])
    with tab_act:
        _render_active_return_tab(active, fine_per_day)
    with tab_bill:
        _render_unpaid_bills_tab(unpaid_df, settings)
    with tab_hist:
        _render_history_status_tab(scoped)
