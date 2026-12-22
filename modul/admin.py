from datetime import date, timedelta
import os
import pandas as pd
import streamlit as st

from modul.helpers import (
    DATA,
    confirm_cancel_trx_dialog,
    confirm_delete_category_dialog,
    confirm_delete_dialog,
    confirm_delete_user_dialog,
    confirm_reset_demo_dialog,
    format_id_date,
    go_to,
    login_session,
    logout_session,
    render_arch_kpi_strip,
    render_payment_proof_preview,
    resolve_form_image,
    resolve_item_image_path,
    section_header,
    set_popup,
)
from modul.logic import (
    DEFAULT_CONDITIONS,
    PAYMENT_METHODS,
    add_category,
    add_item,
    approve_loan,
    enrich_transactions_status,
    extend_loan,
    filter_transactions,
    get_categories,
    load_inventory,
    load_users,
    money,
    register_user,
    reject_loan,
    rename_category,
    reset_user_password,
    return_loan,
    save_inventory,
    save_settings,
    set_admin_password,
    set_payment_status,
    update_item,
    verify_admin_password,
)


# =============================================================================
# 1. HELPER FEEDBACK, RESET FILTER & LOGIN FALLBACK ADMIN
# =============================================================================
def _set_feedback(ok, title, message, detail=""):
    set_popup(ok, title, message, detail)


def _reset_verify_filters():
    st.session_state["adm_ver_type"] = "Semua Perlu Verifikasi"
    st.session_state["adm_ver_method"] = "Semua"
    st.session_state["adm_ver_proof"] = "Semua"
    st.session_state["adm_ver_q"] = ""


def _reset_admin_trx_filters():
    st.session_state["adm_trx_status"] = "Semua"
    st.session_state["adm_trx_pay"] = "Semua"
    st.session_state["adm_trx_method"] = "Semua"
    st.session_state["adm_trx_sort"] = "Terbaru (ID)"
    st.session_state["adm_trx_query"] = ""


def _reset_admin_inv_filters():
    st.session_state["adm_inv_q"] = ""
    st.session_state["adm_inv_cat"] = "Semua"
    st.session_state["adm_inv_cond"] = "Semua"
    st.session_state["adm_inv_stock"] = "Semua Stok"


def _reset_report_filters(min_d, max_d):
    st.session_state["rep_date_range"] = (min_d, max_d)
    st.session_state["rep_cat_filter"] = "Semua"
    st.session_state["rep_status_filter"] = "Semua"
    st.session_state["rep_pay_filter"] = "Semua"
    st.session_state["rep_search_filter"] = ""


def _reset_user_filters():
    st.session_state["adm_user_search"] = ""
    st.session_state["adm_user_loan_filter"] = "Semua Akun"


def _render_login():
    col_login, col_info = st.columns([1.1, 1.0], gap="large")
    with col_login:
        with st.container(border=True):
            st.subheader(":material/lock: Buka akses administrator")
            with st.form("admin_login_form", border=False):
                pw = st.text_input("Kata sandi admin", type="password", placeholder="Masukkan kata sandi...")
                if st.form_submit_button("Buka panel admin", type="primary", icon=":material/login:", width="stretch"):
                    if verify_admin_password(DATA, pw):
                        login_session("admin", None, page="Admin")
                        _set_feedback(True, "Akses Administrator Dibuka", "Anda berhasil masuk ke Panel Administrator.")
                        st.rerun()
                    st.error("Kata sandi tidak sesuai.")
            st.caption("Kata sandi awal demo: `admin123` (dapat diganti di tab Pengaturan & Akses atau lewat env `CAMPUSHUB_ADMIN_PASSWORD`).")

    with col_info:
        with st.container(border=True):
            st.subheader(":material/admin_panel_settings: Hak akses administrator")
            st.markdown(
                "- **Pusat verifikasi terpandu**: filter antrean, cek stok & bukti bayar, lalu setujui/konfirmasi dengan satu klik.\n"
                "- **Semua transaksi**: cari & saring seluruh transaksi, proses pengembalian + denda, perpanjang, atau batalkan.\n"
                "- **Kelola fasilitas**: tambah item, filter & ubah detail/foto, serta edit massal lewat tabel.\n"
                "- **Laporan & pengaturan akses**: analitik grafik, ekspor CSV/TXT, kategori, tarif, dan kontrol akun user."
            )


# =============================================================================
# 2. TAB 1: PUSAT VERIFIKASI TERPANDU (PENGAJUAN & BUKTI PEMBAYARAN)
# =============================================================================
def _classify_verify_task(row):
    if row["status"] == "Menunggu Persetujuan":
        return "Persetujuan Pinjam Baru"
    if row["status_bayar"] == "Menunggu Konfirmasi":
        return "Verifikasi Bukti Bayar"
    return "Tagihan Belum Lunas"


def _build_verify_queue(enriched_trx):
    """Kumpulkan seluruh transaksi yang membutuhkan verifikasi persetujuan, bukti bayar, atau masih belum lunas."""
    if enriched_trx.empty:
        return enriched_trx.copy()
    mask_pending = enriched_trx["status"] == "Menunggu Persetujuan"
    not_pending_or_rejected = ~enriched_trx["status"].isin(["Menunggu Persetujuan", "Ditolak"])
    mask_pay_confirm = not_pending_or_rejected & (enriched_trx["status_bayar"] == "Menunggu Konfirmasi")
    mask_unpaid = not_pending_or_rejected & (
        enriched_trx["status_bayar"].isin(["Belum Lunas", "Belum Lunas (Loket)"])
    )
    queue = enriched_trx[mask_pending | mask_pay_confirm | mask_unpaid].copy()
    if queue.empty:
        return queue

    queue["tugas_verifikasi"] = [_classify_verify_task(r) for _, r in queue.iterrows()]
    queue["ada_bukti"] = [
        "Tersedia" if str(r.get("bukti_bayar", "")).strip() else "Belum ada"
        for _, r in queue.iterrows()
    ]
    queue["jadwal"] = [
        f"{format_id_date(r['tanggal_pinjam'])} – {format_id_date(r['jatuh_tempo'])}"
        for _, r in queue.iterrows()
    ]
    priority = {"Persetujuan Pinjam Baru": 0, "Verifikasi Bukti Bayar": 1, "Tagihan Belum Lunas": 2}
    queue["_prio"] = queue["tugas_verifikasi"].map(priority).fillna(9)
    return queue.sort_values(["_prio", "id_transaksi"], ascending=[True, False]).drop(columns=["_prio"])


def _render_verification_tab(enriched_trx, inventory):
    section_header(
        "Pusat verifikasi pengajuan & pembayaran",
        "Saring antrean di bawah, pilih transaksi yang ingin diperiksa, cek bukti transfer/QRIS, lalu klik keputusan verifikasi.",
        eyebrow="LANGKAH VERIFIKASI ADMIN",
    )

    with st.expander("Panduan cara verifikasi (3 langkah mudah)", icon=":material/help:", expanded=False):
        st.markdown(
            "1. **Filter antrean** sesuai kebutuhan (misalnya *Pengajuan Pinjam Baru* atau *Verifikasi Bukti Bayar*).\n"
            "2. **Pilih transaksi** pada kotak *Pilih transaksi untuk diperiksa* — detail peminjam & ketersediaan stok tampil di kiri, bukti bayar tampil di kanan.\n"
            "3. **Pilih keputusan**:\n"
            "   - **Setujui & Lunas**: bukti bayar valid → stok berkurang, peminjaman aktif (`Dipinjam`), dan status bayar menjadi `Lunas`.\n"
            "   - **Setujui (Belum Lunas)**: pinjaman diizinkan dulu, pembayaran belum masuk → stok berkurang dan muncul tagihan pelunasan di akun user.\n"
            "   - **Tolak Pengajuan**: pengajuan ditolak → stok tidak berkurang.\n"
            "   - **Konfirmasi Lunas / Tandai Belum Lunas**: dipakai khusus untuk transaksi yang sudah berjalan saat user mengirim bukti pelunasan."
        )

    queue_all = _build_verify_queue(enriched_trx)
    if queue_all.empty:
        st.success("Semua pengajuan dan pembayaran sudah terverifikasi. Tidak ada antrean saat ini.", icon=":material/verified:")
        return

    new_req_cnt = int((queue_all["tugas_verifikasi"] == "Persetujuan Pinjam Baru").sum())
    pay_chk_cnt = int((queue_all["tugas_verifikasi"] == "Verifikasi Bukti Bayar").sum())
    unpaid_only_cnt = int((queue_all["tugas_verifikasi"] == "Tagihan Belum Lunas").sum())
    q_m1, q_m2, q_m3 = st.columns(3)
    q_m1.metric("Pengajuan Pinjam Baru", f"{new_req_cnt} orang", border=True)
    q_m2.metric("Verifikasi Bukti Bayar", f"{pay_chk_cnt} transaksi", border=True)
    q_m3.metric("Tagihan Belum Lunas", f"{unpaid_only_cnt} transaksi", border=True)
    st.markdown("")

    type_opts = [
        "Semua Perlu Verifikasi",
        "Pengajuan Pinjam Baru",
        "Verifikasi Bukti Bayar",
        "Tagihan Belum Lunas (Menunggu User)",
        "Semua Antrean & Tagihan",
    ]
    method_opts = ["Semua"] + PAYMENT_METHODS
    proof_opts = ["Semua", "Sudah Unggah Bukti", "Belum Ada Bukti"]

    if "adm_ver_type" not in st.session_state or st.session_state["adm_ver_type"] not in type_opts:
        st.session_state["adm_ver_type"] = "Semua Perlu Verifikasi"
    if "adm_ver_method" not in st.session_state or st.session_state["adm_ver_method"] not in method_opts:
        st.session_state["adm_ver_method"] = "Semua"
    if "adm_ver_proof" not in st.session_state or st.session_state["adm_ver_proof"] not in proof_opts:
        st.session_state["adm_ver_proof"] = "Semua"
    if "adm_ver_q" not in st.session_state:
        st.session_state["adm_ver_q"] = ""

    with st.container(border=True):
        st.caption("FILTER ANTREAN VERIFIKASI")
        v1, v2, v3 = st.columns([1.6, 1.1, 1.1])
        ver_type = v1.selectbox("Jenis verifikasi", type_opts, key="adm_ver_type")
        ver_method = v2.selectbox("Metode bayar", method_opts, key="adm_ver_method")
        ver_proof = v3.selectbox("Kelengkapan bukti", proof_opts, key="adm_ver_proof")

        v4, v5 = st.columns([4.2, 1.0], vertical_alignment="bottom")
        ver_q = v4.text_input(
            "Cari peminjam, NIM, ID transaksi, atau nama fasilitas",
            placeholder="Contoh: TRX-0008, rasyad, 0110226102, Laptop...",
            key="adm_ver_q",
        )
        v5.button("Reset Filter", icon=":material/restart_alt:", width="stretch", key="adm_ver_reset_btn", on_click=_reset_verify_filters)

    shown_q = queue_all.copy()
    if ver_type == "Semua Perlu Verifikasi":
        shown_q = shown_q[shown_q["tugas_verifikasi"].isin(["Persetujuan Pinjam Baru", "Verifikasi Bukti Bayar"])]
    elif ver_type == "Pengajuan Pinjam Baru":
        shown_q = shown_q[shown_q["tugas_verifikasi"] == "Persetujuan Pinjam Baru"]
    elif ver_type == "Verifikasi Bukti Bayar":
        shown_q = shown_q[shown_q["tugas_verifikasi"] == "Verifikasi Bukti Bayar"]
    elif ver_type == "Tagihan Belum Lunas (Menunggu User)":
        shown_q = shown_q[shown_q["tugas_verifikasi"] == "Tagihan Belum Lunas"]
    elif ver_type == "Semua Antrean & Tagihan":
        shown_q = queue_all.copy()

    if ver_method != "Semua":
        shown_q = shown_q[shown_q["metode_bayar"] == ver_method]
    if ver_proof == "Sudah Unggah Bukti":
        shown_q = shown_q[shown_q["ada_bukti"] == "Tersedia"]
    elif ver_proof == "Belum Ada Bukti":
        shown_q = shown_q[shown_q["ada_bukti"] == "Belum ada"]

    q_clean = ver_q.strip().lower()
    if q_clean and len(shown_q):
        mask = [
            q_clean in f"{r['id_transaksi']} {r['nama']} {r['nim']} {r['kode_barang']} {r['nama_item']} {r['tugas_verifikasi']}".lower()
            for _, r in shown_q.iterrows()
        ]
        shown_q = shown_q[mask]

    st.caption(f"Menampilkan **{len(shown_q)}** dari **{len(queue_all)}** antrean verifikasi & tagihan.")
    if shown_q.empty:
        st.info("Tidak ada antrean yang cocok dengan filter verifikasi saat ini.", icon=":material/search_off:")
        st.button(
            "Tampilkan semua antrean verifikasi",
            icon=":material/restart_alt:",
            key="adm_ver_empty_reset_btn",
            on_click=_reset_verify_filters,
        )
        return

    shown_q = shown_q.copy()
    shown_q["fasilitas_qty"] = [
        f"{r['nama_item']} ({int(r['jumlah'])}x)" for _, r in shown_q.iterrows()
    ]
    st.markdown("**Daftar Pemohon & Antrean Verifikasi**")
    st.dataframe(
        shown_q[["id_transaksi", "nama", "nim", "fasilitas_qty", "tugas_verifikasi", "total_tagihan", "status_bayar", "ada_bukti"]],
        hide_index=True,
        column_config={
            "id_transaksi": st.column_config.TextColumn("ID"),
            "nama": st.column_config.TextColumn("Peminjam"),
            "nim": st.column_config.TextColumn("NIM"),
            "fasilitas_qty": st.column_config.TextColumn("Fasilitas"),
            "tugas_verifikasi": st.column_config.TextColumn("Jenis Verifikasi"),
            "total_tagihan": st.column_config.NumberColumn("Nominal", format="Rp%d"),
            "status_bayar": st.column_config.TextColumn("Status Bayar"),
            "ada_bukti": st.column_config.TextColumn("Bukti"),
        },
    )

    st.markdown("")
    tid_options = shown_q["id_transaksi"].tolist()
    if st.session_state.get("adm_ver_selected_tid") not in tid_options:
        st.session_state["adm_ver_selected_tid"] = tid_options[0]
    sel_labels = {
        r["id_transaksi"]: f"{r['id_transaksi']} · {r['nama']} ({r['nim']}) — {r['nama_item']} [{r['tugas_verifikasi']}]"
        for _, r in shown_q.iterrows()
    }
    sel_tid = st.selectbox(
        "Pilih pemohon dari daftar di atas untuk diperiksa & diverifikasi",
        tid_options,
        format_func=sel_labels.get,
        key="adm_ver_selected_tid",
    )
    row = shown_q.loc[shown_q["id_transaksi"] == sel_tid].iloc[0]
    is_new_request = row["status"] == "Menunggu Persetujuan"
    biaya_val = int(row["biaya_pinjam"])
    denda_val = int(row["estimasi_denda"])
    total_due_val = int(row["total_tagihan"])
    paid_so_far = int(row["nominal_dibayar"])
    sisa_val = int(row["sisa_tagihan"])

    inv_match = inventory[inventory["kode"] == str(row["kode_barang"])] if len(inventory) else inventory
    cur_stock = int(inv_match.iloc[0]["stok"]) if len(inv_match) else 0
    cur_cond = str(inv_match.iloc[0]["kondisi"]) if len(inv_match) else "Tidak ditemukan"
    req_qty = int(row["jumlah"])
    stock_ok = (len(inv_match) > 0) and (cur_cond != "Maintenance") and (cur_stock >= req_qty)

    with st.container(border=True):
        st.markdown(f"#### {row['id_transaksi']} — {row['nama']} (`{row['nim']}`)")
        with st.container(horizontal=True):
            st.badge(str(row["tugas_verifikasi"]), color="orange" if is_new_request else "blue")
            st.badge(f"Status Pinjam: {row['status']}", color="gray")
            st.badge(f"Status Bayar: {row['status_bayar']}", color="green" if row["status_bayar"] == "Lunas" else "red")
        st.divider()

        col_det, col_act = st.columns([1.1, 1.0], gap="large", vertical_alignment="top")

        with col_det:
            st.markdown("**Detail Pengajuan & Tagihan**")
            st.markdown(
                f"- **Fasilitas:** `{row['kode_barang']}` — {row['nama_item']} (**{req_qty} unit**)\n"
                f"- **Jadwal Pinjam:** {format_id_date(row['tanggal_pinjam'])} – {format_id_date(row['jatuh_tempo'])}\n"
                f"- **Keperluan:** {row['keperluan'] or '-'}\n"
                f"- **Metode Bayar:** {row['metode_bayar']}"
            )
            with st.container(border=True):
                st.markdown(
                    f"**Rincian Pembayaran**  \n"
                    f"Biaya Pinjam: **{money(biaya_val)}** · Denda: **{money(denda_val)}**  \n"
                    f"Total Tagihan: **{money(total_due_val)}** · Sudah Dibayar: **{money(paid_so_far)}** · Sisa: **{money(sisa_val)}**"
                )

            if is_new_request:
                if stock_ok:
                    st.success(f"Cek stok aman: tersedia **{cur_stock} unit** (diminta {req_qty} unit, kondisi {cur_cond}).", icon=":material/inventory_2:")
                else:
                    st.error(f"Perhatian stok: tersedia **{cur_stock} unit** (diminta {req_qty} unit, kondisi {cur_cond}).", icon=":material/warning:")
            else:
                st.info("Pinjaman sudah berjalan/selesai. Cek bukti bayar di sebelah kanan lalu konfirmasi Lunas.", icon=":material/info:")

        with col_act:
            st.markdown("**1. Periksa Bukti Pembayaran**")
            render_payment_proof_preview(row.get("bukti_bayar", ""), key_prefix=f"ver_{sel_tid}")
            st.divider()
            st.markdown("**2. Catat Nominal & Keputusan Verifikasi**")

            default_paid_input = max(total_due_val, paid_so_far)
            paid_input = st.number_input(
                "Nominal pembayaran diterima (Rp)",
                min_value=0,
                max_value=100000000,
                step=500,
                value=default_paid_input,
                help="Otomatis terisi sesuai total tagihan. Ubah bila nominal yang diterima berbeda.",
                key=f"ver_paid_amt_{sel_tid}",
            )

            if is_new_request:
                st.caption("Pastikan stok cukup dan nominal transfer/QRIS sesuai sebelum menyetujui & menandai Lunas.")
                if st.button(
                    f"Setujui Pinjaman & Tandai Lunas ({money(paid_input)})",
                    type="primary",
                    icon=":material/verified:",
                    width="stretch",
                    disabled=not stock_ok,
                    key=f"ver_app_paid_{sel_tid}",
                ):
                    try:
                        approve_loan(DATA, sel_tid, mark_paid=True, paid_amount=int(paid_input))
                        _set_feedback(
                            True,
                            "Pinjaman Disetujui & Lunas",
                            f"Pengajuan **{sel_tid}** ({row['nama']} — {row['nama_item']}) berhasil disetujui dan ditandai **Lunas**.",
                            f"Nominal pembayaran tercatat masuk: {money(paid_input)}",
                        )
                        st.rerun()
                    except ValueError as err:
                        _set_feedback(False, "Persetujuan Gagal", str(err))
                        st.rerun()

                a_sub1, a_sub2 = st.columns(2)
                if a_sub1.button(
                    "Setujui (Belum Lunas)",
                    icon=":material/check_circle:",
                    width="stretch",
                    disabled=not stock_ok,
                    key=f"ver_app_unpaid_{sel_tid}",
                ):
                    try:
                        approve_loan(DATA, sel_tid, mark_paid=False)
                        _set_feedback(
                            True,
                            "Pinjaman Disetujui (Belum Lunas)",
                            f"Pengajuan **{sel_tid}** ({row['nama']} — {row['nama_item']}) berhasil disetujui.",
                            "Tagihan pelunasan otomatis tampil di akun user.",
                        )
                        st.rerun()
                    except ValueError as err:
                        _set_feedback(False, "Persetujuan Gagal", str(err))
                        st.rerun()

                if a_sub2.button(
                    "Tolak Pengajuan",
                    icon=":material/cancel:",
                    width="stretch",
                    key=f"ver_reject_{sel_tid}",
                ):
                    try:
                        reject_loan(DATA, sel_tid)
                        _set_feedback(
                            True,
                            "Pengajuan Berhasil Ditolak",
                            f"Pengajuan **{sel_tid}** ({row['nama']} — {row['nama_item']}) telah ditolak.",
                            "Stok fasilitas tetap utuh dan tidak berkurang.",
                        )
                        st.rerun()
                    except ValueError as err:
                        _set_feedback(False, "Penolakan Gagal", str(err))
                        st.rerun()
            else:
                st.caption("Klik **Konfirmasi Lunas** agar nominal masuk tercatat di laporan & rekap admin.")
                p_b1, p_b2 = st.columns(2)
                if p_b1.button(
                    f"Konfirmasi Lunas ({money(paid_input)})",
                    type="primary",
                    icon=":material/verified:",
                    width="stretch",
                    key=f"ver_pay_lunas_{sel_tid}",
                ):
                    set_payment_status(DATA, sel_tid, paid=True, paid_amount=int(paid_input))
                    _set_feedback(
                        True,
                        "Pembayaran Dikonfirmasi Lunas",
                        f"Pembayaran untuk transaksi **{sel_tid}** ({row['nama']}) berhasil dikonfirmasi **Lunas**.",
                        f"Nominal pembayaran masuk: {money(paid_input)}",
                    )
                    st.rerun()
                if p_b2.button(
                    "Tandai Belum Lunas",
                    icon=":material/money_off:",
                    width="stretch",
                    key=f"ver_pay_unpaid_{sel_tid}",
                ):
                    set_payment_status(DATA, sel_tid, paid=False, paid_amount=0)
                    _set_feedback(
                        True,
                        "Status Pembayaran Diubah",
                        f"Pembayaran transaksi **{sel_tid}** ditandai **Belum Lunas**.",
                        "User dapat mengunggah ulang bukti pelunasan dari akunnya.",
                    )
                    st.rerun()


# =============================================================================
# 3. TAB 2: SEMUA TRANSAKSI, FILTER LENGKAP & TINDAKAN AKTIF
# =============================================================================
def _render_transactions_tab(enriched_trx, fine_per_day):
    section_header(
        "Daftar semua transaksi & tindakan aktif",
        "Filter riwayat peminjaman secara lengkap, proses pengembalian barang, perpanjang tenggat, atau batalkan transaksi.",
        eyebrow="MANAJEMEN TRANSAKSI",
    )

    status_opts = ["Semua", "Menunggu Persetujuan", "Dipinjam", "Terlambat", "Dikembalikan", "Ditolak"]
    pay_opts = ["Semua", "Menunggu Konfirmasi", "Belum Lunas (Semua)", "Belum Lunas", "Belum Lunas (Loket)", "Lunas"]
    method_opts = ["Semua"] + PAYMENT_METHODS
    sort_opts = ["Terbaru (ID)", "Jatuh Tempo Terdekat", "Keterlambatan Tertinggi"]

    if "adm_trx_status" not in st.session_state or st.session_state["adm_trx_status"] not in status_opts:
        st.session_state["adm_trx_status"] = "Semua"
    if "adm_trx_pay" not in st.session_state or st.session_state["adm_trx_pay"] not in pay_opts:
        st.session_state["adm_trx_pay"] = "Semua"
    if "adm_trx_method" not in st.session_state or st.session_state["adm_trx_method"] not in method_opts:
        st.session_state["adm_trx_method"] = "Semua"
    if "adm_trx_sort" not in st.session_state or st.session_state["adm_trx_sort"] not in sort_opts:
        st.session_state["adm_trx_sort"] = "Terbaru (ID)"
    if "adm_trx_query" not in st.session_state:
        st.session_state["adm_trx_query"] = ""

    with st.container(border=True):
        st.caption("FILTER TRANSAKSI")
        r1a, r1b, r1c = st.columns([2.0, 1.3, 1.3])
        t_query = r1a.text_input("Cari nama, NIM, ID, atau fasilitas", placeholder="Ketik kata kunci...", key="adm_trx_query")
        t_status = r1b.selectbox("Status pinjam", status_opts, key="adm_trx_status")
        t_pay = r1c.selectbox("Status bayar", pay_opts, key="adm_trx_pay")

        r2a, r2b, r2c = st.columns([1.6, 1.6, 1.0], vertical_alignment="bottom")
        t_method = r2a.selectbox("Metode bayar", method_opts, key="adm_trx_method")
        t_sort = r2b.selectbox("Urutkan", sort_opts, key="adm_trx_sort")
        r2c.button("Reset Filter", icon=":material/restart_alt:", width="stretch", key="adm_trx_reset_btn", on_click=_reset_admin_trx_filters)

    shown_trx = filter_transactions(
        enriched_trx,
        status=t_status,
        query=t_query,
        payment_status=t_pay,
        payment_method=t_method,
    )
    if len(shown_trx):
        if t_sort == "Terbaru (ID)":
            shown_trx = shown_trx.sort_values("id_transaksi", ascending=False)
        elif t_sort == "Jatuh Tempo Terdekat":
            shown_trx = shown_trx.sort_values("jatuh_tempo", ascending=True)
        elif t_sort == "Keterlambatan Tertinggi":
            shown_trx = shown_trx.sort_values("hari_terlambat", ascending=False)

    st.caption(f"Menampilkan **{len(shown_trx)}** dari **{len(enriched_trx)}** transaksi.")
    if len(shown_trx):
        sum_billed = int(pd.to_numeric(shown_trx["total_tagihan"], errors="coerce").fillna(0).sum())
        sum_paid = int(pd.to_numeric(shown_trx["nominal_dibayar"], errors="coerce").fillna(0).sum())
        sum_sisa = int(pd.to_numeric(shown_trx["sisa_tagihan"], errors="coerce").fillna(0).sum())
        sum_fine = int(pd.to_numeric(shown_trx["estimasi_denda"], errors="coerce").fillna(0).sum())
        paid_cnt = int((shown_trx["status_bayar"] == "Lunas").sum())
        unpaid_cnt = int((shown_trx["sisa_tagihan"] > 0).sum())

        render_arch_kpi_strip([
            ("TOTAL TAGIHAN", money(sum_billed), "Biaya pinjam + denda pada filter ini"),
            ("SUDAH DIBAYAR (MASUK)", money(sum_paid), f"{paid_cnt} transaksi berstatus Lunas"),
            ("BELUM LUNAS (SISA)", money(sum_sisa), f"{unpaid_cnt} transaksi masih ada sisa"),
            ("TOTAL DENDA", money(sum_fine), "Akumulasi denda pada filter ini"),
        ])
        st.markdown("")

        st.dataframe(
            shown_trx[["id_transaksi", "nama", "nim", "kode_barang", "nama_item", "jumlah", "tanggal_pinjam", "jatuh_tempo", "status", "biaya_pinjam", "estimasi_denda", "total_tagihan", "nominal_dibayar", "sisa_tagihan", "metode_bayar", "status_bayar"]],
            hide_index=True,
            column_config={
                "id_transaksi": st.column_config.TextColumn("ID"),
                "nama": st.column_config.TextColumn("Peminjam"),
                "nim": st.column_config.TextColumn("NIM"),
                "kode_barang": st.column_config.TextColumn("Kode"),
                "nama_item": st.column_config.TextColumn("Item"),
                "jumlah": st.column_config.NumberColumn("Qty"),
                "tanggal_pinjam": st.column_config.TextColumn("Pinjam"),
                "jatuh_tempo": st.column_config.TextColumn("Jatuh Tempo"),
                "status": st.column_config.TextColumn("Status"),
                "biaya_pinjam": st.column_config.NumberColumn("Biaya Pinjam", format="Rp%d"),
                "estimasi_denda": st.column_config.NumberColumn("Denda", format="Rp%d"),
                "total_tagihan": st.column_config.NumberColumn("Total Tagihan", format="Rp%d"),
                "nominal_dibayar": st.column_config.NumberColumn("Dibayar", format="Rp%d"),
                "sisa_tagihan": st.column_config.NumberColumn("Sisa", format="Rp%d"),
                "metode_bayar": st.column_config.TextColumn("Metode"),
                "status_bayar": st.column_config.TextColumn("Status Bayar"),
            },
        )
    else:
        st.info("Tidak ada transaksi yang cocok dengan filter.", icon=":material/receipt_long:")

    active_adm = enriched_trx[enriched_trx["status"] == "Dipinjam"] if len(enriched_trx) else enriched_trx
    if active_adm.empty:
        return

    st.divider()
    section_header(
        "Tindakan untuk pinjaman aktif",
        "Proses pengembalian barang (stok otomatis kembali), perpanjang jatuh tempo, atau batalkan transaksi. Untuk verifikasi bayar, gunakan tab Verifikasi.",
        eyebrow="AKSI PINJAMAN BERJALAN",
    )

    label_ret = {
        row["id_transaksi"]: f"{row['id_transaksi']} — {row['nama']} / {row['nama_item']}"
        for _, row in active_adm.iterrows()
    }
    label_mod = {
        row["id_transaksi"]: f"{row['id_transaksi']} — {row['nama']} (Tempo {format_id_date(row['jatuh_tempo'])})"
        for _, row in active_adm.iterrows()
    }

    act_c1, act_c2 = st.columns(2, gap="medium")
    with act_c1:
        with st.container(border=True):
            st.markdown("**Proses pengembalian barang**")
            tid_ret = st.selectbox("Pilih transaksi aktif", active_adm["id_transaksi"].tolist(), format_func=label_ret.get, key="adm_ret_tid")
            ret_row = active_adm.loc[active_adm["id_transaksi"] == tid_ret].iloc[0]
            ret_dt = st.date_input("Tanggal barang dikembalikan", value=date.today(), format="DD/MM/YYYY", key="adm_ret_dt")
            due_dt = date.fromisoformat(str(ret_row["jatuh_tempo"])[:10])
            est_late = max(0, (ret_dt - due_dt).days)
            est_fee = est_late * fine_per_day
            fine_paid_flag = False
            if est_late > 0:
                st.warning(f"Terlambat **{est_late} hari** · Estimasi denda: **{money(est_fee)}**.", icon=":material/schedule:")
                fine_paid_flag = st.checkbox("Denda keterlambatan sudah dibayar", value=True, key="adm_ret_fine_paid")
            else:
                st.info(f"Tepat waktu (jatuh tempo {format_id_date(ret_row['jatuh_tempo'])}) · Denda: **Rp0**.", icon=":material/verified:")
            if st.button("Konfirmasi Pengembalian", type="primary", icon=":material/assignment_return:", width="stretch", key="adm_confirm_return_btn"):
                try:
                    late, fee = return_loan(DATA, tid_ret, ret_dt, fine_paid=fine_paid_flag)
                    _set_feedback(
                        True,
                        "Pengembalian Berhasil Diproses",
                        f"Transaksi **{tid_ret}** berhasil dikembalikan dan stok fasilitas sudah ditambahkan kembali.",
                        f"Keterlambatan: {late} hari · Denda: {money(fee)}",
                    )
                    st.rerun()
                except ValueError as err:
                    _set_feedback(False, "Pengembalian Gagal Diproses", str(err))
                    st.rerun()

    with act_c2:
        with st.container(border=True):
            st.markdown("**Perpanjang tenggat atau batalkan**")
            tid_mod = st.selectbox("Pilih transaksi aktif", active_adm["id_transaksi"].tolist(), format_func=label_mod.get, key="adm_mod_tid")
            mod_row = active_adm.loc[active_adm["id_transaksi"] == tid_mod].iloc[0]
            cur_due = date.fromisoformat(str(mod_row["jatuh_tempo"])[:10])
            st.caption(f"Item: **{mod_row['nama_item']}** ({int(mod_row['jumlah'])} unit) · Status bayar: **{mod_row['status_bayar']}**")
            new_due = st.date_input("Jatuh tempo baru", value=max(date.today(), cur_due) + timedelta(days=3), format="DD/MM/YYYY", key="adm_new_due")
            b_ext, b_can = st.columns(2)
            if b_ext.button("Perpanjang Tenggat", type="primary", icon=":material/update:", width="stretch", key="adm_extend_btn"):
                try:
                    extend_loan(DATA, tid_mod, new_due)
                    _set_feedback(
                        True,
                        "Tenggat Berhasil Diperpanjang",
                        f"Jatuh tempo transaksi **{tid_mod}** diperpanjang hingga **{format_id_date(new_due.isoformat())}**.",
                    )
                    st.rerun()
                except ValueError as err:
                    _set_feedback(False, "Perpanjangan Tenggat Gagal", str(err))
                    st.rerun()
            if b_can.button("Batalkan Transaksi", icon=":material/delete_forever:", width="stretch", key="adm_cancel_trx_btn"):
                st.session_state.confirm_cancel_tid = tid_mod
                st.rerun()


# =============================================================================
# 4. TAB 3: KELOLA FASILITAS (DAFTAR & UBAH, TAMBAH BARU, EDITOR MASSAL)
# =============================================================================
def _render_bulk_editor(inventory, categories):
    st.caption("Edit stok, nama, kategori, lokasi, kondisi, dan keterangan banyak item sekaligus lalu klik Simpan.")
    edited_df = st.data_editor(
        inventory[["kode", "nama", "kategori", "stok", "lokasi", "kondisi", "maks_hari", "keterangan"]],
        key="admin_bulk_editor",
        hide_index=True,
        disabled=["kode"],
        column_config={
            "kode": st.column_config.TextColumn("Kode"),
            "nama": st.column_config.TextColumn("Nama", required=True),
            "kategori": st.column_config.SelectboxColumn("Kategori", options=categories, required=True),
            "stok": st.column_config.NumberColumn("Stok", min_value=0, max_value=10000, step=1, required=True),
            "lokasi": st.column_config.TextColumn("Lokasi"),
            "kondisi": st.column_config.SelectboxColumn("Kondisi", options=DEFAULT_CONDITIONS, required=True),
            "maks_hari": st.column_config.NumberColumn("Maks (Hari)", min_value=1, max_value=90, step=1, required=True),
            "keterangan": st.column_config.TextColumn("Keterangan"),
        },
    )
    if st.button("Simpan perubahan tabel", type="primary", icon=":material/save:", key="save_bulk_table_btn"):
        try:
            if edited_df["nama"].astype(str).str.strip().eq("").any():
                raise ValueError("Nama fasilitas tidak boleh ada yang kosong.")
            merged = inventory.copy()
            for col in ["nama", "kategori", "stok", "lokasi", "kondisi", "maks_hari", "keterangan"]:
                merged[col] = edited_df[col]
            save_inventory(DATA, merged)
            _set_feedback(True, "Perubahan Tabel Berhasil Disimpan", f"Sebanyak **{len(merged)}** data fasilitas berhasil diperbarui.")
        except Exception as err:
            _set_feedback(False, "Tidak Berhasil Diubah", str(err))
        st.rerun()


def _render_add_form(categories, settings):
    with st.container(border=True):
        st.subheader(":material/add_circle: Tambah fasilitas atau item baru")
        with st.form("admin_add_item_form", clear_on_submit=True, border=False):
            a1, a2, a3 = st.columns(3)
            new_kode = a1.text_input("Kode unik", placeholder="Contoh: FAS-003")
            new_nama = a2.text_input("Nama fasilitas / buku", placeholder="Contoh: Studio Podcast")
            new_kat = a3.selectbox("Kategori (pilih atau ketik baru)", options=categories, accept_new_options=True, placeholder="Pilih atau ketik kategori...")

            b1, b2, b3, b4 = st.columns(4)
            new_stok = b1.number_input("Stok tersedia", min_value=0, max_value=10000, value=1)
            new_lokasi = b2.text_input("Lokasi", placeholder="Gedung B · Lt. 2")
            new_kondisi = b3.selectbox("Kondisi", DEFAULT_CONDITIONS)
            new_max_days = b4.number_input("Maks. pinjam (hari)", min_value=1, max_value=90, value=int(settings["default_max_days"]))

            c1, c2 = st.columns([1.2, 1.8])
            new_preset = c1.selectbox("Visual tampilan", ["Otomatis sesuai kategori", "library", "lab", "facility", "URL gambar kustom"])
            new_url = c2.text_input("URL gambar (jika pilih kustom)", placeholder="https://...")
            new_upload = st.file_uploader("Atau unggah foto fasilitas (opsional)", type=["png", "jpg", "jpeg", "webp"], key="add_upload_img")
            new_ket = st.text_input("Keterangan / spesifikasi", placeholder="Deskripsi singkat kapasitas, kelengkapan, atau catatan...")

            if st.form_submit_button("Simpan item baru", type="primary", icon=":material/save:"):
                try:
                    img_val = resolve_form_image(new_upload, new_preset, new_url, new_kode or "NEW")
                    add_item(DATA, new_kode, new_nama, str(new_kat or ""), int(new_stok), new_lokasi, new_ket, new_kondisi, int(new_max_days), img_val)
                    _set_feedback(
                        True,
                        "Fasilitas Berhasil Ditambahkan",
                        f"Fasilitas **{str(new_kode).strip().upper()} — {str(new_nama).strip()}** berhasil ditambahkan ke inventaris.",
                        f"Kategori: {new_kat} · Stok: {int(new_stok)} unit · Kondisi: {new_kondisi}",
                    )
                except ValueError as err:
                    _set_feedback(False, "Tidak Berhasil Ditambahkan", str(err))
                st.rerun()


def _filter_admin_inventory(inventory, categories):
    cat_opts = ["Semua"] + categories
    cond_opts = ["Semua"] + DEFAULT_CONDITIONS
    stock_opts = ["Semua Stok", "Tersedia (> 0)", "Stok Habis (0)"]

    if "adm_inv_q" not in st.session_state:
        st.session_state["adm_inv_q"] = ""
    if "adm_inv_cat" not in st.session_state or st.session_state["adm_inv_cat"] not in cat_opts:
        st.session_state["adm_inv_cat"] = "Semua"
    if "adm_inv_cond" not in st.session_state or st.session_state["adm_inv_cond"] not in cond_opts:
        st.session_state["adm_inv_cond"] = "Semua"
    if "adm_inv_stock" not in st.session_state or st.session_state["adm_inv_stock"] not in stock_opts:
        st.session_state["adm_inv_stock"] = "Semua Stok"

    with st.container(border=True):
        st.caption("FILTER FASILITAS")
        r1a, r1b, r1c = st.columns([2.2, 1.3, 1.3])
        q = r1a.text_input("Cari kode, nama, atau lokasi", placeholder="Contoh: BK-001, Lab, Gedung A...", key="adm_inv_q")
        cat = r1b.selectbox("Kategori", cat_opts, key="adm_inv_cat")
        cond = r1c.selectbox("Kondisi", cond_opts, key="adm_inv_cond")

        r2a, r2b = st.columns([3.8, 1.0], vertical_alignment="bottom")
        stock_f = r2a.selectbox("Status stok", stock_opts, key="adm_inv_stock")
        r2b.button("Reset Filter", icon=":material/restart_alt:", width="stretch", key="adm_inv_reset_btn", on_click=_reset_admin_inv_filters)

    shown = inventory.copy()
    q_clean = q.strip().lower()
    if q_clean and len(shown):
        mask = [
            q_clean in f"{r['kode']} {r['nama']} {r['kategori']} {r['lokasi']} {r['keterangan']}".lower()
            for _, r in shown.iterrows()
        ]
        shown = shown[mask]
    if cat != "Semua":
        shown = shown[shown["kategori"] == cat]
    if cond != "Semua":
        shown = shown[shown["kondisi"] == cond]
    if stock_f == "Tersedia (> 0)":
        shown = shown[shown["stok"] > 0]
    elif stock_f == "Stok Habis (0)":
        shown = shown[shown["stok"] <= 0]
    return shown


def _render_edit_form(shown_inv):
    st.divider()
    section_header("Ubah atau hapus fasilitas", "Pilih salah satu item dari daftar hasil filter untuk mengubah detail, foto, atau menghapusnya.")

    code_options = shown_inv["kode"].tolist()
    if st.session_state.get("admin_edit_select") not in code_options:
        st.session_state["admin_edit_select"] = code_options[0]
    label_edit = {row["kode"]: f"{row['kode']} — {row['nama']}" for _, row in shown_inv.iterrows()}
    sel_edit_code = st.selectbox(
        "Pilih item untuk diubah",
        code_options,
        format_func=label_edit.get,
        key="admin_edit_select",
    )
    row_edit = shown_inv.loc[shown_inv["kode"] == sel_edit_code].iloc[0]

    with st.container(border=True):
        prev_col, form_col = st.columns([0.9, 2.5], gap="large", vertical_alignment="top")
        with prev_col:
            img_src = resolve_item_image_path(row_edit["gambar"], row_edit["kategori"])
            st.image(img_src, caption=f"{row_edit['kode']} · {row_edit['kategori']}", width="stretch")
            if st.button("Hapus fasilitas ini", type="secondary", icon=":material/delete:", width="stretch", key="admin_open_del_btn"):
                st.session_state.confirm_delete_kode = sel_edit_code
                st.rerun()

        with form_col:
            with st.form("admin_edit_item_form", border=False):
                e1, e2, e3 = st.columns([1, 1.8, 1.4])
                ed_kode = e1.text_input("Kode", value=str(row_edit["kode"]))
                ed_nama = e2.text_input("Nama fasilitas / item", value=str(row_edit["nama"]))
                curr_cats = get_categories(DATA)
                ed_kat_idx = curr_cats.index(row_edit["kategori"]) if row_edit["kategori"] in curr_cats else 0
                ed_kat = e3.selectbox("Kategori (pilih atau ketik baru)", options=curr_cats, index=ed_kat_idx, accept_new_options=True)

                f1, f2, f3, f4 = st.columns(4)
                ed_stok = f1.number_input("Stok", min_value=0, max_value=10000, value=int(row_edit["stok"]))
                ed_lokasi = f2.text_input("Lokasi", value=str(row_edit["lokasi"]))
                cond_idx = DEFAULT_CONDITIONS.index(row_edit["kondisi"]) if row_edit["kondisi"] in DEFAULT_CONDITIONS else 0
                ed_kondisi = f3.selectbox("Kondisi", DEFAULT_CONDITIONS, index=cond_idx)
                ed_max = f4.number_input("Maks. hari pinjam", min_value=1, max_value=90, value=int(row_edit["maks_hari"]))

                g1, g2 = st.columns([1.2, 1.8])
                cur_img = str(row_edit["gambar"])
                ed_preset = g1.selectbox("Visual / gambar", ["Pertahankan saat ini", "library", "lab", "facility", "URL kustom"])
                ed_url = g2.text_input("URL / path gambar", value=cur_img)
                ed_upload = st.file_uploader("Unggah foto baru (opsional)", type=["png", "jpg", "jpeg", "webp"], key=f"edit_upload_{sel_edit_code}")
                ed_ket = st.text_input("Keterangan", value=str(row_edit["keterangan"]))

                if st.form_submit_button("Simpan semua perubahan", type="primary", icon=":material/save:", width="stretch"):
                    try:
                        img_final = resolve_form_image(ed_upload, ed_preset, ed_url, ed_kode or sel_edit_code, fallback=cur_img)
                        update_item(
                            DATA, sel_edit_code, ed_nama, str(ed_kat or row_edit["kategori"]),
                            int(ed_stok), ed_lokasi, ed_ket, new_kode=ed_kode,
                            kondisi=ed_kondisi, maks_hari=int(ed_max), gambar=img_final,
                        )
                        final_code = str(ed_kode).strip().upper() or sel_edit_code
                        _set_feedback(
                            True,
                            "Fasilitas Berhasil Diubah",
                            f"Perubahan pada **{final_code} — {str(ed_nama).strip()}** berhasil disimpan.",
                            f"Kategori: {ed_kat} · Stok: {int(ed_stok)} unit · Kondisi: {ed_kondisi}",
                        )
                    except ValueError as err:
                        _set_feedback(False, "Tidak Berhasil Diubah", str(err))
                    st.rerun()


def _render_inventory_tab(inventory, categories, settings):
    inv_mode = st.radio(
        "Pilih bagian pengelolaan fasilitas",
        ["Daftar & Ubah Fasilitas", "Tambah Fasilitas Baru", "Editor Massal (Bulk)"],
        horizontal=True,
        key="admin_inv_mode",
    )

    if inv_mode == "Tambah Fasilitas Baru":
        _render_add_form(categories, settings)
        return
    if inv_mode == "Editor Massal (Bulk)":
        _render_bulk_editor(inventory, categories)
        return

    inventory = load_inventory(DATA)
    if inventory.empty:
        st.info("Belum ada fasilitas terdaftar. Pilih 'Tambah Fasilitas Baru' untuk menambahkan item.", icon=":material/inventory_2:")
        return

    shown_inv = _filter_admin_inventory(inventory, categories)
    st.caption(f"Menampilkan **{len(shown_inv)}** dari **{len(inventory)}** fasilitas terdaftar.")
    if shown_inv.empty:
        st.info("Tidak ada fasilitas yang cocok dengan filter.", icon=":material/search_off:")
        return

    st.dataframe(
        shown_inv[["kode", "nama", "kategori", "stok", "lokasi", "kondisi", "maks_hari", "keterangan"]],
        hide_index=True,
        column_config={
            "kode": st.column_config.TextColumn("Kode"),
            "nama": st.column_config.TextColumn("Nama"),
            "kategori": st.column_config.TextColumn("Kategori"),
            "stok": st.column_config.NumberColumn("Stok"),
            "lokasi": st.column_config.TextColumn("Lokasi"),
            "kondisi": st.column_config.TextColumn("Kondisi"),
            "maks_hari": st.column_config.NumberColumn("Maks (Hari)"),
            "keterangan": st.column_config.TextColumn("Keterangan"),
        },
    )
    _render_edit_form(shown_inv)


# =============================================================================
# 5. TAB 4: LAPORAN & ANALITIK
# =============================================================================
def _render_report_charts(rep_df, inventory, transactions):
    ch1, ch2 = st.columns(2, gap="medium")
    with ch1:
        with st.container(border=True):
            st.markdown("**Peminjaman berdasarkan kategori**")
            cat_agg = rep_df.groupby("kategori", as_index=False).agg(Transaksi=("id_transaksi", "count"), Unit=("jumlah", "sum"))
            st.bar_chart(cat_agg.set_index("kategori")[["Transaksi", "Unit"]], height=260, color=["#23211E", "#7D5832"])

    with ch2:
        with st.container(border=True):
            st.markdown("**Tren peminjaman harian**")
            trend_agg = rep_df.groupby("tanggal_pinjam", as_index=False).agg(Transaksi=("id_transaksi", "count")).sort_values("tanggal_pinjam")
            st.area_chart(trend_agg.set_index("tanggal_pinjam")[["Transaksi"]], height=260, color="#23211E")

    ch3, ch4 = st.columns(2, gap="medium")
    with ch3:
        with st.container(border=True):
            st.markdown("**Item paling sering dipinjam**")
            top_agg = rep_df.groupby("nama_item", as_index=False).agg(Dipinjam=("jumlah", "sum")).sort_values("Dipinjam", ascending=False).head(6)
            st.bar_chart(top_agg, x="nama_item", y="Dipinjam", horizontal=True, height=240, color="#8E6334")

    with ch4:
        with st.container(border=True):
            st.markdown("**Ringkasan stok & pemakaian per kategori**")
            active_by_item = transactions[transactions["status"] == "Dipinjam"].groupby("kode_barang")["jumlah"].sum()
            inv_summary = inventory.copy()
            inv_summary["dipinjam"] = inv_summary["kode"].map(active_by_item).fillna(0).astype(int)
            cat_summary = inv_summary.groupby("kategori", as_index=False).agg(
                Jenis=("kode", "count"), Stok_Tersedia=("stok", "sum"), Sedang_Dipinjam=("dipinjam", "sum")
            )
            total_cap = (cat_summary["Stok_Tersedia"] + cat_summary["Sedang_Dipinjam"]).replace(0, 1)
            cat_summary["Utilisasi"] = (cat_summary["Sedang_Dipinjam"] / total_cap * 100).round(1)
            st.dataframe(
                cat_summary,
                hide_index=True,
                column_config={
                    "kategori": st.column_config.TextColumn("Kategori"),
                    "Jenis": st.column_config.NumberColumn("Jenis"),
                    "Stok_Tersedia": st.column_config.NumberColumn("Tersedia"),
                    "Sedang_Dipinjam": st.column_config.NumberColumn("Dipinjam"),
                    "Utilisasi": st.column_config.ProgressColumn("Terpakai", min_value=0, max_value=100, format="%.1f%%"),
                },
            )


def _render_reports_tab(inventory, transactions, categories, settings):
    section_header("Laporan operasional & analitik", "Saring data berdasarkan periode, kategori, status pinjam, dan pembayaran lalu unduh laporan.")
    if transactions.empty:
        st.info("Belum ada data transaksi untuk dilaporkan.", icon=":material/assessment:")
        return

    enriched_rep = enrich_transactions_status(transactions, int(settings["fine_per_day"]))
    inv_cat_map = dict(zip(inventory["kode"], inventory["kategori"])) if len(inventory) else {}
    enriched_rep["kategori"] = enriched_rep["kode_barang"].map(inv_cat_map).fillna("Lainnya")

    valid_dates = pd.to_datetime(enriched_rep["tanggal_pinjam"], errors="coerce").dt.date.dropna()
    min_d = valid_dates.min() if len(valid_dates) else date.today() - timedelta(days=30)
    max_d = max(valid_dates.max(), date.today()) if len(valid_dates) else date.today()

    rep_cat_opts = ["Semua"] + categories
    rep_status_opts = ["Semua", "Menunggu Persetujuan", "Dipinjam", "Dikembalikan", "Terlambat", "Ditolak"]
    rep_pay_opts = ["Semua", "Lunas", "Belum Lunas (Semua)", "Menunggu Konfirmasi"]

    if "rep_date_range" not in st.session_state:
        st.session_state["rep_date_range"] = (min_d, max_d)
    if "rep_cat_filter" not in st.session_state or st.session_state["rep_cat_filter"] not in rep_cat_opts:
        st.session_state["rep_cat_filter"] = "Semua"
    if "rep_status_filter" not in st.session_state or st.session_state["rep_status_filter"] not in rep_status_opts:
        st.session_state["rep_status_filter"] = "Semua"
    if "rep_pay_filter" not in st.session_state or st.session_state["rep_pay_filter"] not in rep_pay_opts:
        st.session_state["rep_pay_filter"] = "Semua"
    if "rep_search_filter" not in st.session_state:
        st.session_state["rep_search_filter"] = ""

    with st.container(border=True):
        st.caption("FILTER LAPORAN")
        r1a, r1b, r1c = st.columns([1.6, 1.2, 1.3])
        rep_range = r1a.date_input("Periode tanggal pinjam", format="DD/MM/YYYY", key="rep_date_range")
        rep_cat = r1b.selectbox("Kategori", rep_cat_opts, key="rep_cat_filter")
        rep_status = r1c.selectbox("Status pinjam", rep_status_opts, key="rep_status_filter")

        r2a, r2b, r2c = st.columns([1.4, 2.0, 1.0], vertical_alignment="bottom")
        rep_pay = r2a.selectbox("Status bayar", rep_pay_opts, key="rep_pay_filter")
        rep_query = r2b.text_input("Cari nama / NIM / ID", placeholder="Filter bebas...", key="rep_search_filter")
        r2c.button("Reset Filter", icon=":material/restart_alt:", width="stretch", key="rep_reset_btn", on_click=_reset_report_filters, args=(min_d, max_d))

    date_tuple = rep_range if isinstance(rep_range, tuple) and len(rep_range) == 2 else None
    rep_df = filter_transactions(
        enriched_rep,
        status=rep_status,
        query=rep_query,
        category=rep_cat,
        date_range=date_tuple,
        payment_status=rep_pay,
    )

    total_billed = int(pd.to_numeric(rep_df["total_tagihan"], errors="coerce").fillna(0).sum())
    total_paid = int(pd.to_numeric(rep_df["nominal_dibayar"], errors="coerce").fillna(0).sum())
    total_sisa = int(pd.to_numeric(rep_df["sisa_tagihan"], errors="coerce").fillna(0).sum())
    total_fine = int(pd.to_numeric(rep_df["denda"], errors="coerce").fillna(0).sum())
    render_arch_kpi_strip([
        ("TRANSAKSI", len(rep_df), f"Aktif dipinjam: {int((rep_df['status'] == 'Dipinjam').sum())}"),
        ("PEMBAYARAN MASUK", money(total_paid), f"{int((rep_df['status_bayar'] == 'Lunas').sum())} transaksi Lunas"),
        ("BELUM LUNAS (SISA)", money(total_sisa), f"{int((rep_df['sisa_tagihan'] > 0).sum())} transaksi masih ada sisa"),
        ("TOTAL TAGIHAN", money(total_billed), f"Termasuk denda {money(total_fine)}"),
    ])
    st.markdown("")

    if len(rep_df):
        _render_report_charts(rep_df, inventory, transactions)

    st.dataframe(
        rep_df[["id_transaksi", "nama", "nim", "kategori", "nama_item", "jumlah", "tanggal_pinjam", "jatuh_tempo", "status", "biaya_pinjam", "denda", "total_tagihan", "nominal_dibayar", "sisa_tagihan", "status_bayar"]],
        hide_index=True,
        column_config={
            "id_transaksi": st.column_config.TextColumn("ID"),
            "nama": st.column_config.TextColumn("Peminjam"),
            "nim": st.column_config.TextColumn("NIM"),
            "kategori": st.column_config.TextColumn("Kategori"),
            "nama_item": st.column_config.TextColumn("Item"),
            "jumlah": st.column_config.NumberColumn("Qty"),
            "tanggal_pinjam": st.column_config.TextColumn("Pinjam"),
            "jatuh_tempo": st.column_config.TextColumn("Jatuh Tempo"),
            "status": st.column_config.TextColumn("Status"),
            "biaya_pinjam": st.column_config.NumberColumn("Biaya Pinjam", format="Rp%d"),
            "denda": st.column_config.NumberColumn("Denda", format="Rp%d"),
            "total_tagihan": st.column_config.NumberColumn("Total Tagihan", format="Rp%d"),
            "nominal_dibayar": st.column_config.NumberColumn("Dibayar", format="Rp%d"),
            "sisa_tagihan": st.column_config.NumberColumn("Sisa", format="Rp%d"),
            "status_bayar": st.column_config.TextColumn("Status Bayar"),
        },
    )

    summary_txt = (
        f"LAPORAN OPERASIONAL RUANGKAMPUS - {settings['campus_name']}\n"
        f"Tanggal Cetak     : {date.today().isoformat()}\n"
        f"Total Transaksi   : {len(rep_df)}\n"
        f"Aktif Dipinjam    : {int((rep_df['status'] == 'Dipinjam').sum())}\n"
        f"Dikembalikan      : {int((rep_df['status'] == 'Dikembalikan').sum())}\n"
        f"Total Tagihan     : {money(total_billed)}\n"
        f"Pembayaran Masuk  : {money(total_paid)}\n"
        f"Belum Lunas (Sisa): {money(total_sisa)}\n"
        f"Total Denda       : {money(total_fine)}\n\n"
        + rep_df[["id_transaksi", "nama", "nama_item", "jumlah", "tanggal_pinjam", "jatuh_tempo", "status", "biaya_pinjam", "denda", "nominal_dibayar", "status_bayar"]].to_string(index=False)
    )
    dl1, dl2, dl3 = st.columns(3)
    dl1.download_button("Unduh laporan transaksi (CSV)", rep_df.to_csv(index=False).encode("utf-8-sig"), "laporan_transaksi_ruangkampus.csv", "text/csv", type="primary", icon=":material/download:", width="stretch", key="dl_trx_csv")
    dl2.download_button("Unduh data inventaris (CSV)", inventory.to_csv(index=False).encode("utf-8-sig"), "inventaris_ruangkampus.csv", "text/csv", icon=":material/inventory:", width="stretch", key="dl_inv_csv")
    dl3.download_button("Unduh ringkasan laporan (TXT)", summary_txt.encode("utf-8"), "ringkasan_laporan_ruangkampus.txt", "text/plain", icon=":material/description:", width="stretch", key="dl_summary_txt")


# =============================================================================
# 6. TAB 5: PENGATURAN & MANAJEMEN AKSES
# =============================================================================
def _render_user_access_panel(transactions):
    users_df = load_users(DATA)
    loan_filter_opts = ["Semua Akun", "Ada Pinjaman / Antrean", "Tanpa Pinjaman Aktif"]

    if "adm_user_search" not in st.session_state:
        st.session_state["adm_user_search"] = ""
    if "adm_user_loan_filter" not in st.session_state or st.session_state["adm_user_loan_filter"] not in loan_filter_opts:
        st.session_state["adm_user_loan_filter"] = "Semua Akun"

    with st.container(border=True):
        st.subheader(":material/manage_accounts: Manajemen akses akun user")
        if len(users_df):
            active_counts = (
                transactions[transactions["status"].isin(["Dipinjam", "Menunggu Persetujuan"])]
                .groupby("nim")["id_transaksi"]
                .count()
                if len(transactions)
                else pd.Series(dtype="int")
            )
            users_view = users_df.copy()
            users_view["pinjaman_aktif"] = users_view["nim"].astype(str).map(active_counts).fillna(0).astype(int)

            uf1, uf2, uf3 = st.columns([2.2, 1.4, 0.9], vertical_alignment="bottom")
            u_q = uf1.text_input("Cari username, nama, NIM, atau prodi", placeholder="Ketik kata kunci...", key="adm_user_search")
            u_loan_f = uf2.selectbox("Status pinjaman", loan_filter_opts, key="adm_user_loan_filter")
            uf3.button("Reset", icon=":material/restart_alt:", width="stretch", key="adm_user_reset_btn", on_click=_reset_user_filters)

            q_low = u_q.strip().lower()
            if q_low:
                mask = [
                    q_low in f"{r['username']} {r['nama']} {r['nim']} {r['prodi']}".lower()
                    for _, r in users_view.iterrows()
                ]
                users_view = users_view[mask]
            if u_loan_f == "Ada Pinjaman / Antrean":
                users_view = users_view[users_view["pinjaman_aktif"] > 0]
            elif u_loan_f == "Tanpa Pinjaman Aktif":
                users_view = users_view[users_view["pinjaman_aktif"] == 0]

            st.caption(f"Menampilkan **{len(users_view)}** dari **{len(users_df)}** akun terdaftar.")
            st.dataframe(
                users_view[["username", "nama", "nim", "prodi", "pinjaman_aktif", "created_at"]],
                hide_index=True,
                column_config={
                    "username": st.column_config.TextColumn("Username"),
                    "nama": st.column_config.TextColumn("Nama"),
                    "nim": st.column_config.TextColumn("NIM"),
                    "prodi": st.column_config.TextColumn("Prodi / Unit"),
                    "pinjaman_aktif": st.column_config.NumberColumn("Aktif/Antre"),
                    "created_at": st.column_config.TextColumn("Terdaftar"),
                },
            )

            if len(users_view):
                u_opts = users_view["username"].tolist()
                if st.session_state.get("adm_manage_user_sel") not in u_opts:
                    st.session_state["adm_manage_user_sel"] = u_opts[0]
                u_labels = {
                    r["username"]: f"{r['username']} — {r['nama']} ({r['nim']})"
                    for _, r in users_view.iterrows()
                }
                ua1, ua2 = st.columns([1.4, 1.0], gap="medium", vertical_alignment="bottom")
                sel_u = ua1.selectbox(
                    "Pilih akun untuk atur ulang sandi atau hapus akses",
                    u_opts,
                    format_func=u_labels.get,
                    key="adm_manage_user_sel",
                )
                new_u_pw = ua2.text_input("Sandi baru user", type="password", placeholder="Minimal 4 karakter", key="adm_reset_user_pw")
                ub1, ub2 = st.columns(2)
                if ub1.button("Atur ulang sandi user", icon=":material/key:", width="stretch", key="adm_reset_user_pw_btn"):
                    try:
                        reset_user_password(DATA, sel_u, new_u_pw)
                        _set_feedback(True, "Sandi User Berhasil Diatur Ulang", f"Kata sandi akun **{sel_u}** berhasil diperbarui.")
                        st.rerun()
                    except ValueError as err:
                        _set_feedback(False, "Gagal Mengatur Ulang Sandi", str(err))
                        st.rerun()
                if ub2.button("Hapus akses akun user", icon=":material/person_remove:", width="stretch", key="adm_del_user_btn"):
                    st.session_state.confirm_delete_user = sel_u
                    st.rerun()
        else:
            st.info("Belum ada akun user terdaftar.", icon=":material/group:")

        with st.expander("Tambah akun user baru dari admin", icon=":material/person_add:", expanded=False):
            with st.form("adm_create_user_form", border=False, clear_on_submit=True):
                c1, c2 = st.columns(2)
                au_nama = c1.text_input("Nama lengkap", placeholder="Nama mahasiswa/dosen")
                au_nim = c2.text_input("NIM / Identitas", placeholder="Minimal 5 karakter")
                c3, c4, c5 = st.columns(3)
                au_user = c3.text_input("Username", placeholder="Contoh: ahmad.ti")
                au_prodi = c4.text_input("Prodi / Unit", placeholder="Teknik Informatika")
                au_pw = c5.text_input("Kata sandi awal", type="password", placeholder="Minimal 4 karakter")
                if st.form_submit_button("Buat akun user", type="primary", icon=":material/person_add:"):
                    try:
                        prof = register_user(DATA, au_user, au_nama, au_nim, au_pw, au_prodi)
                        _set_feedback(
                            True,
                            "Akun User Berhasil Dibuat",
                            f"Akun **{prof['username']}** ({prof['nama']}) berhasil ditambahkan.",
                            f"NIM: {prof['nim']} · {prof['prodi']}",
                        )
                        st.rerun()
                    except ValueError as err:
                        _set_feedback(False, "Gagal Membuat Akun User", str(err))
                        st.rerun()


def _render_settings_tab(categories, settings, transactions):
    cfg_section = st.radio(
        "Pilih bagian pengaturan",
        ["Kategori & Aturan Kampus", "Akun User", "Keamanan Admin & Data Demo"],
        horizontal=True,
        key="adm_cfg_section",
    )

    if cfg_section == "Akun User":
        _render_user_access_panel(transactions)
        return

    if cfg_section == "Keamanan Admin & Data Demo":
        k1, k2 = st.columns(2, gap="large")
        with k1:
            with st.container(border=True):
                st.subheader(":material/lock: Keamanan akses admin")
                pw_source = "Environment / Secrets (`CAMPUSHUB_ADMIN_PASSWORD`)" if os.getenv("CAMPUSHUB_ADMIN_PASSWORD") else "Lokal (`settings.json` · SHA-256)"
                st.caption(f"Sumber autentikasi admin aktif: **{pw_source}**")
                with st.form("change_pw_form", border=False, clear_on_submit=True):
                    new_pw = st.text_input("Kata sandi admin baru", type="password", placeholder="Minimal 4 karakter")
                    if st.form_submit_button("Ganti kata sandi admin", type="primary", icon=":material/key:", width="stretch"):
                        try:
                            set_admin_password(DATA, new_pw)
                            _set_feedback(True, "Kata Sandi Admin Diperbarui", "Kata sandi administrator berhasil diganti.")
                            st.rerun()
                        except ValueError as err:
                            _set_feedback(False, "Gagal Mengganti Kata Sandi", str(err))
                            st.rerun()
        with k2:
            with st.container(border=True):
                st.subheader(":material/database: Data contoh & simulasi")
                st.caption("Pulihkan inventaris & transaksi contoh atau kosongkan seluruh transaksi untuk mulai bersih.")
                if st.button("Muat ulang data demo", icon=":material/restart_alt:", width="stretch", key="reset_demo_full"):
                    st.session_state.confirm_reset_demo = "full"
                    st.rerun()
                if st.button("Kosongkan transaksi", icon=":material/cleaning_services:", width="stretch", key="reset_demo_empty"):
                    st.session_state.confirm_reset_demo = "empty"
                    st.rerun()
        return

    cfg_l, cfg_r = st.columns(2, gap="large")
    with cfg_l:
        with st.container(border=True):
            st.markdown("**Kelola kategori fasilitas**")
            st.caption(f"Kategori aktif: {', '.join(categories)}")
            with st.form("add_cat_form", border=False, clear_on_submit=True):
                c_in, c_btn = st.columns([2.2, 1], vertical_alignment="bottom")
                new_cat_name = c_in.text_input("Tambah kategori baru", placeholder="Misal: Ruang Seminar / Multimedia")
                if c_btn.form_submit_button("Tambah", type="primary", width="stretch"):
                    try:
                        add_category(DATA, new_cat_name)
                        _set_feedback(True, "Kategori Berhasil Ditambahkan", f"Kategori **{new_cat_name.strip()}** berhasil ditambahkan.")
                        st.rerun()
                    except ValueError as err:
                        _set_feedback(False, "Gagal Menambah Kategori", str(err))
                        st.rerun()

            with st.form("rename_cat_form", border=False):
                rc1, rc2 = st.columns(2)
                old_cat = rc1.selectbox("Kategori lama", categories, key="old_cat_sel")
                ren_cat = rc2.text_input("Nama kategori baru", placeholder="Nama pengganti...")
                if st.form_submit_button("Ubah nama kategori", icon=":material/edit:"):
                    try:
                        rename_category(DATA, old_cat, ren_cat)
                        _set_feedback(True, "Kategori Berhasil Diubah", f"Kategori **{old_cat}** berhasil diubah menjadi **{ren_cat.strip()}**.")
                        st.rerun()
                    except ValueError as err:
                        _set_feedback(False, "Gagal Mengubah Kategori", str(err))
                        st.rerun()

            with st.form("del_cat_form", border=False):
                dc1, dc2 = st.columns([2.2, 1], vertical_alignment="bottom")
                del_cat_target = dc1.selectbox("Hapus kategori kosong", categories, key="del_cat_sel")
                if dc2.form_submit_button("Hapus", width="stretch"):
                    st.session_state.confirm_delete_category = del_cat_target
                    st.rerun()

    with cfg_r:
        with st.container(border=True):
            st.markdown("**Identitas kampus & aturan peminjaman**")
            with st.form("campus_rules_form", border=False):
                s_campus = st.text_input("Nama institusi / kampus", value=settings["campus_name"])
                s_unit = st.text_input("Subjudul / unit pengelola", value=settings["unit_name"])
                r_a, r_b, r_c = st.columns(3)
                s_loan_fee = r_a.number_input("Tarif layanan/hari (Rp)", min_value=0, max_value=500000, step=500, value=int(settings.get("loan_fee_per_day", 2000)))
                s_fine = r_b.number_input("Denda telat/hari (Rp)", min_value=0, max_value=500000, step=500, value=int(settings["fine_per_day"]))
                s_days = r_c.number_input("Durasi default (hari)", min_value=1, max_value=90, value=int(settings["default_max_days"]))
                if st.form_submit_button("Simpan pengaturan", type="primary", icon=":material/save:"):
                    settings["campus_name"] = s_campus.strip() or "STT Terpadu Nurul Fikri"
                    settings["unit_name"] = s_unit.strip() or "Kelompok 13 · TI02"
                    settings["loan_fee_per_day"] = int(s_loan_fee)
                    settings["fine_per_day"] = int(s_fine)
                    settings["default_max_days"] = int(s_days)
                    save_settings(DATA, settings)
                    _set_feedback(
                        True,
                        "Pengaturan Berhasil Disimpan",
                        f"Identitas dan aturan layanan **{settings['campus_name']}** berhasil diperbarui.",
                        f"Tarif: {money(s_loan_fee)}/hari · Denda: {money(s_fine)}/hari · Durasi default: {int(s_days)} hari",
                    )
                    st.rerun()


# =============================================================================
# 7. HALAMAN UTAMA PANEL ADMINISTRATOR
# =============================================================================
def render_admin(inventory, transactions, categories, settings):
    """Halaman utama Panel Administrator."""
    section_header("Panel administrator", "Verifikasi pengajuan & pembayaran, kelola transaksi, inventaris, laporan, dan akses pengguna.")

    if not st.session_state.admin_ok:
        _render_login()
        return

    if st.session_state.confirm_delete_kode:
        match = inventory[inventory["kode"] == st.session_state.confirm_delete_kode]
        if len(match):
            confirm_delete_dialog(st.session_state.confirm_delete_kode, str(match.iloc[0]["nama"]))
        else:
            st.session_state.confirm_delete_kode = None
    elif st.session_state.confirm_cancel_tid:
        match = transactions[transactions["id_transaksi"] == st.session_state.confirm_cancel_tid]
        if len(match):
            confirm_cancel_trx_dialog(st.session_state.confirm_cancel_tid, str(match.iloc[0]["nama"]), str(match.iloc[0]["nama_item"]))
        else:
            st.session_state.confirm_cancel_tid = None
    elif st.session_state.get("confirm_delete_user"):
        users_df = load_users(DATA)
        match = users_df[users_df["username"].str.lower() == str(st.session_state.confirm_delete_user).lower()]
        if len(match):
            u_row = match.iloc[0]
            confirm_delete_user_dialog(str(u_row["username"]), str(u_row["nama"]), str(u_row["nim"]))
        else:
            st.session_state.confirm_delete_user = None
    elif st.session_state.get("confirm_delete_category"):
        confirm_delete_category_dialog(str(st.session_state.confirm_delete_category))
    elif st.session_state.get("confirm_reset_demo"):
        confirm_reset_demo_dialog(str(st.session_state.confirm_reset_demo))

    fine_per_day = int(settings["fine_per_day"])
    enriched_all = enrich_transactions_status(transactions, fine_per_day)
    pending_cnt = int((enriched_all["status"] == "Menunggu Persetujuan").sum()) if len(enriched_all) else 0
    pay_verify_cnt = (
        int(
            (
                (~enriched_all["status"].isin(["Menunggu Persetujuan", "Ditolak"]))
                & (enriched_all["status_bayar"] == "Menunggu Konfirmasi")
            ).sum()
        )
        if len(enriched_all)
        else 0
    )
    active_cnt = int((enriched_all["status"] == "Dipinjam").sum()) if len(enriched_all) else 0
    overdue_cnt = int(((enriched_all["status"] == "Dipinjam") & (enriched_all["hari_terlambat"] > 0)).sum()) if len(enriched_all) else 0
    attention_cnt = pending_cnt + pay_verify_cnt

    with st.container(border=True):
        a_left, a_mid, a_right = st.columns([2.0, 2.5, 1.8], vertical_alignment="center")
        with a_left:
            st.badge("Akses Administrator Aktif", icon=":material/verified_user:", color="green")
        with a_mid:
            st.caption(
                f"Antrean: **{pending_cnt}** pengajuan baru · **{pay_verify_cnt}** bukti bayar · **{overdue_cnt}** terlambat"
            )
        with a_right:
            b_prev, b_lock = st.columns(2)
            if b_prev.button("Mode User", icon=":material/visibility:", width="stretch", key="admin_preview_user_btn"):
                go_to("Beranda")
                st.rerun()
            if b_lock.button("Kunci Akses", icon=":material/lock:", width="stretch", key="admin_logout_btn"):
                logout_session()
                st.rerun()

    render_arch_kpi_strip([
        ("PERLU VERIFIKASI", attention_cnt, f"{pending_cnt} pengajuan · {pay_verify_cnt} bukti bayar"),
        ("AKTIF DIPINJAM", active_cnt, f"{overdue_cnt} melewati tenggat"),
        ("UNIT SIAP PINJAM", int(inventory["stok"].sum()) if len(inventory) else 0, "Total stok tersedia"),
        ("KOLEKSI", f"{len(inventory)}+", f"{len(categories)} kategori terdaftar"),
    ])
    st.markdown("")

    ver_tab_label = f":material/verified: Verifikasi ({attention_cnt})" if attention_cnt > 0 else ":material/verified: Verifikasi"
    tab_ver, tab_trx, tab_inv, tab_rep, tab_cfg = st.tabs([
        ver_tab_label,
        ":material/receipt_long: Semua Transaksi",
        ":material/inventory_2: Kelola Fasilitas",
        ":material/analytics: Laporan & Analitik",
        ":material/tune: Pengaturan & Akses",
    ])
    with tab_ver:
        _render_verification_tab(enriched_all, inventory)
    with tab_trx:
        _render_transactions_tab(enriched_all, fine_per_day)
    with tab_inv:
        _render_inventory_tab(inventory, categories, settings)
    with tab_rep:
        _render_reports_tab(inventory, transactions, categories, settings)
    with tab_cfg:
        _render_settings_tab(categories, settings, transactions)
