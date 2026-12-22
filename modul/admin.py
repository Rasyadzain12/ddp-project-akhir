from datetime import date, timedelta
import os
import pandas as pd
import streamlit as st

from modul.helpers import (
    DATA,
    confirm_cancel_trx_dialog,
    confirm_delete_dialog,
    go_to,
    login_session,
    logout_session,
    render_arch_kpi_strip,
    render_payment_proof_preview,
    resolve_form_image,
    section_header,
    show_admin_feedback_dialog,
)
from modul.logic import (
    DEFAULT_CONDITIONS,
    PAYMENT_METHODS,
    add_category,
    add_item,
    approve_loan,
    delete_category,
    delete_user_account,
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
    reset_demo_data,
    reset_user_password,
    return_loan,
    save_inventory,
    save_settings,
    set_admin_password,
    set_payment_status,
    update_item,
    verify_admin_password,
)


def _set_feedback(ok, title, message, detail=""):
    st.session_state.admin_feedback = {"ok": ok, "title": title, "message": message, "detail": detail}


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
                        st.toast("Akses Administrator berhasil dibuka.", icon=":material/verified_user:")
                        st.rerun()
                    st.error("Kata sandi tidak sesuai.")
            st.caption("Kata sandi awal demo: `admin123` (dapat diganti di tab Pengaturan & Akses atau lewat env `CAMPUSHUB_ADMIN_PASSWORD`).")

    with col_info:
        with st.container(border=True):
            st.subheader(":material/admin_panel_settings: Hak akses administrator")
            st.markdown(
                "- **Kelola fasilitas lengkap**: cari & filter inventaris, tambah item, ubah detail/foto, serta edit massal lewat tabel.\n"
                "- **Persetujuan & pembayaran**: setujui/tolak pengajuan, verifikasi bukti transfer/QRIS, perpanjang tenggat, atau batalkan transaksi.\n"
                "- **Laporan & analitik**: filter periode/status/bayar, grafik interaktif, utilisasi stok, dan ekspor CSV/TXT.\n"
                "- **Pengaturan & kontrol akses**: kelola kategori, tarif layanan/denda, sandi admin, dan akun user terdaftar."
            )


def _render_bulk_editor(inventory, categories):
    st.caption("Edit stok, nama, kategori, lokasi, kondisi, dan keterangan banyak item sekaligus pada tabel di bawah ini.")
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
    with st.expander("Tambah fasilitas atau item baru", icon=":material/add_circle:", expanded=False):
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


def _render_edit_form(inventory):
    section_header("Ubah detail fasilitas apapun", "Pilih item untuk mengubah kode, nama, kategori, stok, lokasi, kondisi, foto, atau keterangannya.")

    label_edit = {}
    for _, row in inventory.iterrows():
        label_edit[row["kode"]] = f"{row['kode']} — {row['nama']}"

    sel_edit_code = st.selectbox(
        "Pilih item untuk diubah",
        inventory["kode"].tolist(),
        format_func=label_edit.get,
        key="admin_edit_select",
    )
    row_edit = inventory.loc[inventory["kode"] == sel_edit_code].iloc[0]

    with st.container(border=True):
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

            save_col, _ = st.columns([1.5, 2.5])
            if save_col.form_submit_button("Simpan semua perubahan", type="primary", icon=":material/save:", width="stretch"):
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

        if st.button("Hapus fasilitas ini", type="secondary", icon=":material/delete:", key="admin_open_del_btn"):
            st.session_state.confirm_delete_kode = sel_edit_code
            st.rerun()


def _reset_admin_inv_filters():
    st.session_state["adm_inv_q"] = ""
    st.session_state["adm_inv_cat"] = "Semua"
    st.session_state["adm_inv_cond"] = "Semua"
    st.session_state["adm_inv_stock"] = "Semua Stok"


def _reset_admin_trx_filters():
    st.session_state["adm_trx_status"] = "Semua"
    st.session_state["adm_trx_pay"] = "Semua"
    st.session_state["adm_trx_method"] = "Semua"
    st.session_state["adm_trx_query"] = ""


def _reset_report_filters(min_d, max_d):
    st.session_state["rep_date_range"] = (min_d, max_d)
    st.session_state["rep_cat_filter"] = "Semua"
    st.session_state["rep_status_filter"] = "Semua"
    st.session_state["rep_pay_filter"] = "Semua"
    st.session_state["rep_search_filter"] = ""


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
        f1, f2, f3, f4, f5 = st.columns([2.2, 1.35, 1.25, 1.25, 0.85], vertical_alignment="bottom")
        q = f1.text_input("Cari kode, nama, atau lokasi", placeholder="Contoh: BK-001, Lab, Gedung A...", key="adm_inv_q")
        cat = f2.selectbox("Kategori", cat_opts, key="adm_inv_cat")
        cond = f3.selectbox("Kondisi", cond_opts, key="adm_inv_cond")
        stock_f = f4.selectbox("Status stok", stock_opts, key="adm_inv_stock")
        f5.button("Reset", icon=":material/restart_alt:", width="stretch", key="adm_inv_reset_btn", on_click=_reset_admin_inv_filters)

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


def _render_inventory_tab(inventory, categories, settings):
    edit_mode = st.radio(
        "Mode pengelolaan",
        ["Form detail (Tambah & Ubah)", "Editor tabel cepat (Bulk)"],
        horizontal=True,
        key="admin_inv_mode",
    )

    if edit_mode != "Form detail (Tambah & Ubah)":
        _render_bulk_editor(inventory, categories)
        return

    _render_add_form(categories, settings)
    inventory = load_inventory(DATA)
    if inventory.empty:
        st.info("Belum ada fasilitas terdaftar.", icon=":material/inventory_2:")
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


def _render_approval_and_payment_queue(enriched_trx):
    pending_adm = enriched_trx[enriched_trx["status"] == "Menunggu Persetujuan"] if len(enriched_trx) else enriched_trx
    pay_verify_adm = (
        enriched_trx[(enriched_trx["status"] == "Dipinjam") & (enriched_trx["status_bayar"] == "Menunggu Konfirmasi")]
        if len(enriched_trx)
        else enriched_trx
    )

    if len(pending_adm):
        with st.container(border=True):
            st.warning(
                f"Ada **{len(pending_adm)}** pengajuan peminjaman baru menunggu persetujuan & verifikasi pembayaran admin.",
                icon=":material/pending_actions:",
            )
            pend_labels = {
                r["id_transaksi"]: f"{r['id_transaksi']} — {r['nama']} · {r['nama_item']} ({r['jumlah']} unit · {money(r['biaya_pinjam'])})"
                for _, r in pending_adm.iterrows()
            }
            sel_pend = st.selectbox(
                "Pilih pengajuan yang akan dikonfirmasi",
                pending_adm["id_transaksi"].tolist(),
                format_func=pend_labels.get,
                key="adm_pending_select",
            )
            p_row = pending_adm.loc[pending_adm["id_transaksi"] == sel_pend].iloc[0]
            st.caption(
                f"Periode: **{p_row['tanggal_pinjam']} s/d {p_row['jatuh_tempo']}** · "
                f"Metode: **{p_row['metode_bayar']}** · Status Bayar: **{p_row['status_bayar']}** · "
                f"Keperluan: *{p_row['keperluan'] or '-'}*"
            )
            render_payment_proof_preview(p_row.get("bukti_bayar", ""))
            pa1, pa2, pa3 = st.columns(3)
            if pa1.button("Setujui + Tandai Lunas", type="primary", icon=":material/verified:", width="stretch", key="adm_app_paid"):
                try:
                    approve_loan(DATA, sel_pend, mark_paid=True)
                    st.toast(f"{sel_pend} disetujui & pembayaran ditandai Lunas.", icon=":material/check_circle:")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))
            if pa2.button("Setujui (Belum Lunas)", icon=":material/check_circle:", width="stretch", key="adm_app_unpaid"):
                try:
                    approve_loan(DATA, sel_pend, mark_paid=False)
                    st.toast(f"{sel_pend} disetujui (tagihan pelunasan aktif di akun user).", icon=":material/check_circle:")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))
            if pa3.button("Tolak (Belum Lunas)", icon=":material/cancel:", width="stretch", key="adm_reject_btn"):
                try:
                    reject_loan(DATA, sel_pend)
                    st.toast(f"Pengajuan {sel_pend} ditolak (Belum Lunas).", icon=":material/info:")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))

    if len(pay_verify_adm):
        with st.container(border=True):
            st.info(
                f"Ada **{len(pay_verify_adm)}** bukti pelunasan transaksi aktif menunggu verifikasi pembayaran.",
                icon=":material/payments:",
            )
            pv_labels = {
                r["id_transaksi"]: f"{r['id_transaksi']} — {r['nama']} · {r['nama_item']} ({money(r['biaya_pinjam'])} · {r['metode_bayar']})"
                for _, r in pay_verify_adm.iterrows()
            }
            sel_pv = st.selectbox(
                "Pilih bukti pelunasan untuk diverifikasi",
                pay_verify_adm["id_transaksi"].tolist(),
                format_func=pv_labels.get,
                key="adm_pay_verify_select",
            )
            pv_row = pay_verify_adm.loc[pay_verify_adm["id_transaksi"] == sel_pv].iloc[0]
            render_payment_proof_preview(pv_row.get("bukti_bayar", ""))
            pv1, pv2 = st.columns(2)
            if pv1.button("Konfirmasi Lunas", type="primary", icon=":material/verified:", width="stretch", key="adm_pv_lunas_btn"):
                set_payment_status(DATA, sel_pv, paid=True)
                st.toast(f"Pembayaran {sel_pv} dikonfirmasi Lunas.", icon=":material/check_circle:")
                st.rerun()
            if pv2.button("Tolak (Tetap Belum Lunas)", icon=":material/money_off:", width="stretch", key="adm_pv_unpaid_btn"):
                set_payment_status(DATA, sel_pv, paid=False)
                st.toast(f"Pembayaran {sel_pv} dikembalikan ke status Belum Lunas.", icon=":material/info:")
                st.rerun()


def _render_transactions_tab(transactions, fine_per_day):
    enriched_trx = enrich_transactions_status(transactions, fine_per_day)
    _render_approval_and_payment_queue(enriched_trx)

    status_opts = ["Semua", "Menunggu Persetujuan", "Dipinjam", "Terlambat", "Dikembalikan", "Ditolak"]
    pay_opts = ["Semua", "Menunggu Konfirmasi", "Belum Lunas (Semua)", "Belum Lunas", "Belum Lunas (Loket)", "Lunas"]
    method_opts = ["Semua"] + PAYMENT_METHODS

    if "adm_trx_status" not in st.session_state or st.session_state["adm_trx_status"] not in status_opts:
        st.session_state["adm_trx_status"] = "Semua"
    if "adm_trx_pay" not in st.session_state or st.session_state["adm_trx_pay"] not in pay_opts:
        st.session_state["adm_trx_pay"] = "Semua"
    if "adm_trx_method" not in st.session_state or st.session_state["adm_trx_method"] not in method_opts:
        st.session_state["adm_trx_method"] = "Semua"
    if "adm_trx_query" not in st.session_state:
        st.session_state["adm_trx_query"] = ""

    with st.container(border=True):
        t_f1, t_f2, t_f3, t_f4, t_f5 = st.columns([1.3, 1.4, 1.2, 1.8, 0.85], vertical_alignment="bottom")
        t_status = t_f1.selectbox("Status pinjam", status_opts, key="adm_trx_status")
        t_pay = t_f2.selectbox("Status bayar", pay_opts, key="adm_trx_pay")
        t_method = t_f3.selectbox("Metode bayar", method_opts, key="adm_trx_method")
        t_query = t_f4.text_input("Cari nama, NIM, ID, atau barang", placeholder="Ketik kata kunci...", key="adm_trx_query")
        t_f5.button("Reset", icon=":material/restart_alt:", width="stretch", key="adm_trx_reset_btn", on_click=_reset_admin_trx_filters)

    shown_trx = filter_transactions(
        enriched_trx,
        status=t_status,
        query=t_query,
        payment_status=t_pay,
        payment_method=t_method,
    )
    st.caption(f"Menampilkan **{len(shown_trx)}** dari **{len(enriched_trx)}** transaksi.")
    if len(shown_trx):
        st.dataframe(
            shown_trx[["id_transaksi", "nama", "nim", "kode_barang", "nama_item", "jumlah", "tanggal_pinjam", "jatuh_tempo", "status", "biaya_pinjam", "metode_bayar", "status_bayar", "hari_terlambat", "estimasi_denda"]],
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
                "biaya_pinjam": st.column_config.NumberColumn("Biaya", format="Rp%d"),
                "metode_bayar": st.column_config.TextColumn("Metode"),
                "status_bayar": st.column_config.TextColumn("Bayar"),
                "hari_terlambat": st.column_config.NumberColumn("Telat (H)"),
                "estimasi_denda": st.column_config.NumberColumn("Denda", format="Rp%d"),
            },
        )
    else:
        st.info("Tidak ada transaksi sesuai filter.", icon=":material/receipt_long:")

    active_adm = enriched_trx[enriched_trx["status"] == "Dipinjam"] if len(enriched_trx) else enriched_trx
    if active_adm.empty:
        return

    label_ret = {}
    label_mod = {}
    for _, row in active_adm.iterrows():
        tid = row["id_transaksi"]
        label_ret[tid] = f"{tid} — {row['nama']} / {row['nama_item']}"
        label_mod[tid] = f"{tid} — {row['nama']} (Tempo {row['jatuh_tempo']})"

    section_header("Tindakan transaksi aktif", "Proses pengembalian, perpanjang tenggat, atau batalkan transaksi.")
    act_c1, act_c2 = st.columns(2, gap="medium")

    with act_c1:
        with st.container(border=True):
            st.markdown("**Proses pengembalian**")
            with st.form("adm_return_form", border=False):
                tid_ret = st.selectbox("ID transaksi aktif", active_adm["id_transaksi"].tolist(), format_func=label_ret.get)
                ret_dt = st.date_input("Tanggal kembali", value=date.today(), format="DD/MM/YYYY")
                if st.form_submit_button("Konfirmasi kembali", type="primary", icon=":material/assignment_return:"):
                    try:
                        late, fee = return_loan(DATA, tid_ret, ret_dt)
                        st.toast(f"{tid_ret} selesai · Telat {late} hari · Denda {money(fee)}", icon=":material/check_circle:")
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))

    with act_c2:
        with st.container(border=True):
            st.markdown("**Perpanjang tenggat / batalkan**")
            tid_mod = st.selectbox("Pilih transaksi", active_adm["id_transaksi"].tolist(), format_func=label_mod.get, key="adm_mod_tid")
            cur_due = date.fromisoformat(str(active_adm.loc[active_adm["id_transaksi"] == tid_mod, "jatuh_tempo"].iloc[0])[:10])
            new_due = st.date_input("Tenggat baru", value=max(date.today(), cur_due) + timedelta(days=3), format="DD/MM/YYYY", key="adm_new_due")
            b_ext, b_can = st.columns(2)
            if b_ext.button("Perpanjang", icon=":material/update:", width="stretch", key="adm_extend_btn"):
                try:
                    extend_loan(DATA, tid_mod, new_due)
                    st.toast(f"Tenggat {tid_mod} diperpanjang ke {new_due.isoformat()}.", icon=":material/check_circle:")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))
            if b_can.button("Batalkan", icon=":material/delete_forever:", width="stretch", key="adm_cancel_trx_btn"):
                st.session_state.confirm_cancel_tid = tid_mod
                st.rerun()

            sel_pay_row = active_adm.loc[active_adm["id_transaksi"] == tid_mod].iloc[0]
            st.caption(f"Status pembayaran saat ini: **{sel_pay_row.get('status_bayar', 'Belum Lunas')}**")
            render_payment_proof_preview(sel_pay_row.get("bukti_bayar", ""))
            bp1, bp2 = st.columns(2)
            if bp1.button("Tandai Lunas", type="primary", icon=":material/payments:", width="stretch", key="adm_mark_paid_btn"):
                set_payment_status(DATA, tid_mod, paid=True)
                st.toast(f"Pembayaran {tid_mod} ditandai Lunas.", icon=":material/check_circle:")
                st.rerun()
            if bp2.button("Tandai Belum Lunas", icon=":material/money_off:", width="stretch", key="adm_mark_unpaid_btn"):
                set_payment_status(DATA, tid_mod, paid=False)
                st.toast(f"Pembayaran {tid_mod} ditandai Belum Lunas.", icon=":material/info:")
                st.rerun()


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
    section_header("Laporan operasional & analitik", "Filter periode, analisis tren peminjaman, dan unduh laporan.")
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
        rf1, rf2, rf3, rf4, rf5, rf6 = st.columns([1.6, 1.15, 1.25, 1.25, 1.4, 0.85], vertical_alignment="bottom")
        rep_range = rf1.date_input("Periode tanggal pinjam", format="DD/MM/YYYY", key="rep_date_range")
        rep_cat = rf2.selectbox("Kategori", rep_cat_opts, key="rep_cat_filter")
        rep_status = rf3.selectbox("Status pinjam", rep_status_opts, key="rep_status_filter")
        rep_pay = rf4.selectbox("Status bayar", rep_pay_opts, key="rep_pay_filter")
        rep_query = rf5.text_input("Cari nama / NIM / ID", placeholder="Filter bebas...", key="rep_search_filter")
        rf6.button("Reset", icon=":material/restart_alt:", width="stretch", key="rep_reset_btn", on_click=_reset_report_filters, args=(min_d, max_d))

    date_tuple = rep_range if isinstance(rep_range, tuple) and len(rep_range) == 2 else None
    rep_df = filter_transactions(
        enriched_rep,
        status=rep_status,
        query=rep_query,
        category=rep_cat,
        date_range=date_tuple,
        payment_status=rep_pay,
    )

    total_loan_fee = int(pd.to_numeric(rep_df["biaya_pinjam"], errors="coerce").fillna(0).sum())
    total_fine = int(pd.to_numeric(rep_df["denda"], errors="coerce").fillna(0).sum())
    render_arch_kpi_strip([
        ("TRANSAKSI", len(rep_df), "Sesuai filter aktif"),
        ("DIPINJAM", int((rep_df["status"] == "Dipinjam").sum()), "Masih berjalan"),
        ("BIAYA LAYANAN", money(total_loan_fee), "Total tarif pinjam"),
        ("AKUMULASI DENDA", money(total_fine), "Denda tercatat"),
    ])
    st.markdown("")

    if len(rep_df):
        _render_report_charts(rep_df, inventory, transactions)

    st.dataframe(
        rep_df[["id_transaksi", "nama", "nim", "kategori", "nama_item", "jumlah", "tanggal_pinjam", "jatuh_tempo", "status", "biaya_pinjam", "status_bayar", "hari_terlambat", "denda"]],
        hide_index=True,
    )

    summary_txt = (
        f"LAPORAN OPERASIONAL RUANGKAMPUS - {settings['campus_name']}\n"
        f"Tanggal Cetak  : {date.today().isoformat()}\n"
        f"Total Transaksi: {len(rep_df)}\n"
        f"Aktif Dipinjam : {int((rep_df['status'] == 'Dipinjam').sum())}\n"
        f"Dikembalikan   : {int((rep_df['status'] == 'Dikembalikan').sum())}\n"
        f"Total Denda    : {money(total_fine)}\n\n"
        + rep_df[["id_transaksi", "nama", "nama_item", "jumlah", "tanggal_pinjam", "jatuh_tempo", "status", "denda"]].to_string(index=False)
    )
    dl1, dl2, dl3 = st.columns(3)
    dl1.download_button("Unduh laporan transaksi (CSV)", rep_df.to_csv(index=False).encode("utf-8-sig"), "laporan_transaksi_ruangkampus.csv", "text/csv", type="primary", icon=":material/download:", width="stretch", key="dl_trx_csv")
    dl2.download_button("Unduh data inventaris (CSV)", inventory.to_csv(index=False).encode("utf-8-sig"), "inventaris_ruangkampus.csv", "text/csv", icon=":material/inventory:", width="stretch", key="dl_inv_csv")
    dl3.download_button("Unduh ringkasan laporan (TXT)", summary_txt.encode("utf-8"), "ringkasan_laporan_ruangkampus.txt", "text/plain", icon=":material/description:", width="stretch", key="dl_summary_txt")


def _render_user_access_panel(transactions):
    with st.container(border=True):
        st.subheader(":material/manage_accounts: Manajemen akses akun user")
        users_df = load_users(DATA)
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

            u_q = st.text_input(
                "Filter akun user",
                placeholder="Cari username, nama, NIM, atau prodi...",
                key="adm_user_search",
            )
            q_low = u_q.strip().lower()
            if q_low:
                mask = [
                    q_low in f"{r['username']} {r['nama']} {r['nim']} {r['prodi']}".lower()
                    for _, r in users_view.iterrows()
                ]
                users_view = users_view[mask]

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
                u_labels = {
                    r["username"]: f"{r['username']} — {r['nama']} ({r['nim']})"
                    for _, r in users_view.iterrows()
                }
                ua1, ua2 = st.columns([1.4, 1.0], gap="medium", vertical_alignment="bottom")
                sel_u = ua1.selectbox(
                    "Pilih akun untuk atur ulang sandi atau hapus akses",
                    users_view["username"].tolist(),
                    format_func=u_labels.get,
                    key="adm_manage_user_sel",
                )
                new_u_pw = ua2.text_input("Sandi baru user", type="password", placeholder="Minimal 4 karakter", key="adm_reset_user_pw")
                ub1, ub2 = st.columns(2)
                if ub1.button("Atur ulang sandi user", icon=":material/key:", width="stretch", key="adm_reset_user_pw_btn"):
                    try:
                        reset_user_password(DATA, sel_u, new_u_pw)
                        st.toast(f"Kata sandi akun '{sel_u}' berhasil diatur ulang.", icon=":material/check_circle:")
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))
                if ub2.button("Hapus akses akun user", icon=":material/person_remove:", width="stretch", key="adm_del_user_btn"):
                    try:
                        delete_user_account(DATA, sel_u)
                        st.toast(f"Akun '{sel_u}' berhasil dihapus.", icon=":material/check_circle:")
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))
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
                        st.toast(f"Akun user '{prof['username']}' berhasil dibuat.", icon=":material/check_circle:")
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))


def _render_settings_tab(categories, settings, transactions):
    section_header("Pengaturan sistem & manajemen akses", "Kelola kategori fasilitas, aturan layanan & denda, keamanan admin, dan akses akun user.")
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
                        st.toast(f"Kategori '{new_cat_name}' ditambahkan.", icon=":material/check_circle:")
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))

            with st.form("rename_cat_form", border=False):
                rc1, rc2 = st.columns(2)
                old_cat = rc1.selectbox("Kategori lama", categories, key="old_cat_sel")
                ren_cat = rc2.text_input("Nama kategori baru", placeholder="Nama pengganti...")
                if st.form_submit_button("Ubah nama kategori", icon=":material/edit:"):
                    try:
                        rename_category(DATA, old_cat, ren_cat)
                        st.toast(f"Kategori '{old_cat}' diubah menjadi '{ren_cat}'.", icon=":material/check_circle:")
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))

            with st.form("del_cat_form", border=False):
                dc1, dc2 = st.columns([2.2, 1], vertical_alignment="bottom")
                del_cat_target = dc1.selectbox("Hapus kategori kosong", categories, key="del_cat_sel")
                if dc2.form_submit_button("Hapus", width="stretch"):
                    try:
                        delete_category(DATA, del_cat_target)
                        st.toast(f"Kategori '{del_cat_target}' dihapus.", icon=":material/check_circle:")
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))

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
                    st.toast("Pengaturan kampus diperbarui!", icon=":material/check_circle:")
                    st.rerun()

        with st.container(border=True):
            st.markdown("**Keamanan akses admin & data contoh**")
            pw_source = "Environment / Secrets (`CAMPUSHUB_ADMIN_PASSWORD`)" if os.getenv("CAMPUSHUB_ADMIN_PASSWORD") else "Lokal (`settings.json` · SHA-256)"
            st.caption(f"Sumber autentikasi admin aktif: **{pw_source}**")
            with st.form("change_pw_form", border=False, clear_on_submit=True):
                pw_a, pw_b = st.columns([2.2, 1], vertical_alignment="bottom")
                new_pw = pw_a.text_input("Kata sandi admin baru", type="password", placeholder="Minimal 4 karakter")
                if pw_b.form_submit_button("Ganti sandi", width="stretch"):
                    try:
                        set_admin_password(DATA, new_pw)
                        st.toast("Kata sandi admin diperbarui.", icon=":material/lock:")
                    except ValueError as err:
                        st.error(str(err))

            d_b1, d_b2 = st.columns(2)
            if d_b1.button("Muat ulang data demo", icon=":material/restart_alt:", width="stretch", key="reset_demo_full"):
                reset_demo_data(DATA, clear_transactions=False)
                st.toast("Data contoh berhasil dipulihkan.", icon=":material/check_circle:")
                st.rerun()
            if d_b2.button("Kosongkan transaksi", icon=":material/cleaning_services:", width="stretch", key="reset_demo_empty"):
                reset_demo_data(DATA, clear_transactions=True)
                st.toast("Daftar transaksi dikosongkan dan stok dipulihkan.", icon=":material/check_circle:")
                st.rerun()

    _render_user_access_panel(transactions)


def render_admin(inventory, transactions, categories, settings):
    """Halaman utama Panel Administrator."""
    section_header("Panel administrator", "Kelola fasilitas, setujui peminjaman & pembayaran, pantau analitik, dan atur akses pengguna.")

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
    elif st.session_state.get("admin_feedback"):
        show_admin_feedback_dialog(st.session_state.admin_feedback)

    enriched_all = enrich_transactions_status(transactions, int(settings["fine_per_day"]))
    pending_cnt = int((enriched_all["status"] == "Menunggu Persetujuan").sum()) if len(enriched_all) else 0
    pay_verify_cnt = (
        int(((enriched_all["status"] == "Dipinjam") & (enriched_all["status_bayar"] == "Menunggu Konfirmasi")).sum())
        if len(enriched_all)
        else 0
    )
    active_cnt = int((enriched_all["status"] == "Dipinjam").sum()) if len(enriched_all) else 0
    overdue_cnt = int(((enriched_all["status"] == "Dipinjam") & (enriched_all["hari_terlambat"] > 0)).sum()) if len(enriched_all) else 0
    attention_cnt = pending_cnt + pay_verify_cnt

    with st.container(border=True):
        a_left, a_mid, a_right = st.columns([2.1, 2.4, 1.8], vertical_alignment="center")
        with a_left:
            st.badge("Akses Administrator Aktif", icon=":material/verified_user:", color="green")
        with a_mid:
            st.caption(
                f"Antrean: **{pending_cnt}** persetujuan · **{pay_verify_cnt}** verifikasi bayar · **{overdue_cnt}** terlambat"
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
        ("KOLEKSI", f"{len(inventory)}+", f"{len(categories)} kategori terdaftar"),
        ("UNIT SIAP", int(inventory["stok"].sum()) if len(inventory) else 0, "Total stok tersedia"),
        ("PERLU KONFIRMASI", attention_cnt, f"{pending_cnt} pengajuan · {pay_verify_cnt} bayar"),
        ("TRANSAKSI AKTIF", active_cnt, f"{overdue_cnt} melewati tenggat"),
    ])
    st.markdown("")

    trx_tab_label = f":material/receipt_long: Transaksi & Persetujuan ({attention_cnt})" if attention_cnt > 0 else ":material/receipt_long: Transaksi & Persetujuan"
    tab_inv, tab_trx, tab_rep, tab_cfg = st.tabs([
        ":material/inventory_2: Kelola fasilitas",
        trx_tab_label,
        ":material/analytics: Laporan & analitik",
        ":material/tune: Pengaturan & akses",
    ])
    with tab_inv:
        _render_inventory_tab(inventory, categories, settings)
    with tab_trx:
        _render_transactions_tab(transactions, int(settings["fine_per_day"]))
    with tab_rep:
        _render_reports_tab(inventory, transactions, categories, settings)
    with tab_cfg:
        _render_settings_tab(categories, settings, transactions)
