from __future__ import annotations

import base64
import html
from datetime import date, datetime
from pathlib import Path
import streamlit as st

from logic import (
    cancel_transaction,
    create_auth_session,
    delete_auth_session,
    delete_item,
    get_auth_session,
    money,
    update_auth_session_state,
)

DATA = Path(__file__).parent
ASSETS = DATA / "assets"
UPLOADS = ASSETS / "uploads"

USER_PAGES = ["Beranda", "Katalog", "Ajukan Pinjam", "Pengembalian"]
ADMIN_PAGES = ["Beranda", "Katalog", "Ajukan Pinjam", "Pengembalian", "Admin"]
IMAGE_PRESETS = {
    "library": "card_library.svg",
    "lab": "card_lab.svg",
    "facility": "card_facility.svg",
}
_SESSION_COOKIE = st.components.v1.declare_component(
    "rk_session_cookie",
    path=str(ASSETS / "session_cookie"),
)


def sync_auth_cookie(sid: str = "") -> None:
    _SESSION_COOKIE(sid=sid, key="rk_session_cookie_sync", default=None)


# ── Navigasi & Sesi ──────────────────────────────────────────────────────────
def get_accessible_pages() -> list[str]:
    return ADMIN_PAGES if st.session_state.get("auth_role") == "admin" else USER_PAGES


def go_to(
    page: str,
    *,
    kode: str | None = None,
    category: str | None = None,
    search: str | None = None,
    avail: str | None = None,
) -> None:
    st.session_state.page = page
    if kode is not None:
        st.session_state.selected_kode = kode
    if category is not None:
        st.session_state.catalog_category = category
    if search is not None:
        st.session_state.catalog_search = search
    if avail is not None:
        st.session_state.catalog_avail = avail
    update_auth_session_state(
        DATA,
        st.session_state.get("auth_sid"),
        page=page,
        selected_kode=kode,
    )


def login_session(role: str, user: dict | None = None, page: str = "Beranda") -> None:
    sid = create_auth_session(DATA, role, user, page=page)
    st.session_state.auth_role = role
    st.session_state.auth_user = user
    st.session_state.admin_ok = role == "admin"
    st.session_state.auth_sid = sid
    st.session_state.page = page
    st.query_params["sid"] = sid


def restore_session_from_url() -> None:
    if st.session_state.get("auth_role") is not None:
        return
    qp_sid = st.query_params.get("sid")
    cookie_sid = st.context.cookies.get("rk_sid")

    sid = None
    entry = None
    for candidate in (qp_sid, cookie_sid):
        if candidate:
            found = get_auth_session(DATA, candidate)
            if found and found.get("role") in ("user", "admin"):
                sid = candidate
                entry = found
                break

    if not entry:
        if "sid" in st.query_params:
            st.query_params.pop("sid", None)
        return

    role = entry["role"]
    st.session_state.auth_role = role
    st.session_state.auth_user = entry.get("user")
    st.session_state.admin_ok = role == "admin"
    st.session_state.auth_sid = sid
    allowed = ADMIN_PAGES if role == "admin" else USER_PAGES
    saved_page = entry.get("page")
    if saved_page in allowed:
        st.session_state.page = saved_page
    if entry.get("selected_kode"):
        st.session_state.selected_kode = entry.get("selected_kode")


def logout_session() -> None:
    sid = st.session_state.get("auth_sid") or st.query_params.get("sid") or st.context.cookies.get("rk_sid")
    delete_auth_session(DATA, sid)
    st.query_params.pop("sid", None)
    st.session_state.auth_role = None
    st.session_state.auth_user = None
    st.session_state.admin_ok = False
    st.session_state.auth_sid = None
    st.session_state.page = "Beranda"
    st.session_state.last_receipt = None


# ── Aset, Gambar & Tema ──────────────────────────────────────────────────────
@st.cache_data(ttl=3600)
def read_data_uri(file_path: str) -> str:
    path = Path(file_path)
    if not path.exists():
        return ""
    mime = {
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }.get(path.suffix.lower(), "application/octet-stream")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def load_styles() -> None:
    css = (ASSETS / "style.css").read_text(encoding="utf-8")
    css = css.replace("{{HERO_URI}}", read_data_uri(str(ASSETS / "hero_campus.svg")))
    css = css.replace("{{STORY_URI}}", read_data_uri(str(ASSETS / "card_story.svg")))
    st.html(f"<style>{css}</style>")


def resolve_item_image_uri(gambar: str, kategori: str) -> str:
    val = str(gambar or "").strip()
    if val.startswith(("http://", "https://", "data:")):
        return val
    if val in IMAGE_PRESETS:
        return read_data_uri(str(ASSETS / IMAGE_PRESETS[val]))
    for candidate in (DATA / val, UPLOADS / val) if val else ():
        if candidate.exists():
            return read_data_uri(str(candidate))
    k_low = str(kategori).lower()
    if "buku" in k_low or "pustaka" in k_low:
        return read_data_uri(str(ASSETS / "card_library.svg"))
    if "lab" in k_low or "alat" in k_low:
        return read_data_uri(str(ASSETS / "card_lab.svg"))
    return read_data_uri(str(ASSETS / "card_facility.svg"))


def save_uploaded_image(uploaded_file, kode: str) -> str:
    UPLOADS.mkdir(parents=True, exist_ok=True)
    ext = Path(uploaded_file.name).suffix.lower() or ".png"
    safe_code = "".join(ch for ch in str(kode).upper() if ch.isalnum() or ch in ("-", "_")) or "ITEM"
    target = UPLOADS / f"{safe_code}{ext}"
    target.write_bytes(uploaded_file.getbuffer())
    return str(target.relative_to(DATA)).replace("\\", "/")


def resolve_form_image(uploaded, preset: str, url_text: str, kode: str, fallback: str = "") -> str:
    if uploaded is not None:
        return save_uploaded_image(uploaded, kode)
    if preset in ("URL gambar kustom", "URL kustom"):
        return url_text.strip()
    if preset in IMAGE_PRESETS:
        return preset
    return fallback


# ── Komponen Tampilan Kecil ──────────────────────────────────────────────────
def time_greeting() -> str:
    hour = datetime.now().hour
    if hour < 11:
        return "Selamat pagi"
    if hour < 15:
        return "Selamat siang"
    if hour < 18:
        return "Selamat sore"
    return "Selamat malam"


def category_badge_style(kategori: str) -> tuple[str, str]:
    k_low = str(kategori).lower()
    if "buku" in k_low or "pustaka" in k_low:
        return "#ECE7F6", "#4A3478"
    if "lab" in k_low or "alat" in k_low:
        return "#E2EDF4", "#183442"
    return "#F6ECDC", "#7C5221"


def condition_badge(kondisi: str) -> tuple[str, str]:
    if kondisi == "Maintenance":
        return "#FDECEC", "#A62828"
    if kondisi == "Terbatas":
        return "#FEF5E4", "#8D5B14"
    return "#E5F2EB", "#1F5B3D"


def format_id_date(iso_str: str) -> str:
    months = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
    try:
        dt = date.fromisoformat(str(iso_str)[:10])
        return f"{dt.day} {months[dt.month - 1]} {dt.year}"
    except ValueError:
        return str(iso_str)


def section_header(title: str, subtitle: str = "") -> None:
    sub_html = f"<p>{html.escape(subtitle)}</p>" if subtitle else ""
    st.html(f'<div class="rk-section-head"><h3>{html.escape(title)}</h3>{sub_html}</div>')


def render_item_card(row, *, key_prefix: str, selected_kode: str | None = None, detailed: bool = False) -> bool:
    """Render kartu fasilitas modern dengan indikator stok visual. Mengembalikan True bila tombol diklik."""
    kode_r = str(row["kode"])
    stok_val = int(row["stok"])
    can_pick = stok_val > 0 and row["kondisi"] != "Maintenance"
    is_sel = detailed and selected_kode == kode_r
    badge_bg, badge_fg = category_badge_style(row["kategori"])
    cond_bg, cond_fg = condition_badge(row["kondisi"])
    img_uri = resolve_item_image_uri(row["gambar"], row["kategori"])

    pct = 0 if not can_pick else min(100, max(18, int(stok_val / 15 * 100)))
    fill_cls = "is-out" if not can_pick else ("is-low" if stok_val <= 2 else "")
    sel_tag = '<span class="rk-badge" style="background:#183442;color:#fff;">Dipilih</span>' if is_sel else ""

    with st.container(border=True, height="stretch"):
        st.html(
            f"""
            <div class="rk-card-media">
                <img src="{img_uri}" alt="{html.escape(row['nama'])}" style="height:{'126px' if detailed else '114px'};">
                <span class="rk-card-chip">{html.escape(kode_r if detailed else f"Maks {int(row['maks_hari'])}h")}</span>
            </div>
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:6px;">
                <span class="rk-badge" style="background:{badge_bg};color:{badge_fg};">{html.escape(row['kategori'])}</span>
                <span class="rk-badge" style="background:{cond_bg};color:{cond_fg};">{html.escape(row['kondisi'])}</span>
            </div>
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:4px;">
                <div style="font-size:{'15.5px' if detailed else '14.5px'};font-weight:700;color:#171C20;line-height:1.25;">{html.escape(row['nama'])}</div>
                {sel_tag}
            </div>
            <div style="font-size:12px;color:#656E75;line-height:1.42;min-height:34px;margin-bottom:8px;">
                {html.escape(row['keterangan'] or 'Fasilitas penunjang kegiatan akademik.')}
            </div>
            <div style="font-size:11.5px;color:#3E4850;display:flex;justify-content:space-between;align-items:center;">
                <span>{html.escape(row['lokasi'] or 'Kampus')}</span>
                <b style="color:#183442;">{stok_val} unit siap</b>
            </div>
            <div class="rk-stock-track"><div class="rk-stock-fill {fill_cls}" style="width:{pct}%;"></div></div>
            """
        )
        st.write("")
        if detailed:
            btn_label = "Pinjam fasilitas ini" if can_pick else "Tidak tersedia"
            btn_icon = ":material/arrow_forward:"
            btn_type = "primary" if is_sel else "secondary"
        else:
            btn_label = "Pinjam sekarang" if can_pick else "Tidak tersedia"
            btn_icon = ":material/calendar_month:"
            btn_type = "secondary"

        return st.button(
            btn_label,
            key=f"{key_prefix}_{kode_r}",
            type=btn_type,
            disabled=not can_pick,
            icon=btn_icon,
            width="stretch",
        )


# ── Modal Dialogs ────────────────────────────────────────────────────────────
@st.dialog("Panduan peminjaman fasilitas", width="medium")
def show_guide_dialog(settings: dict) -> None:
    st.markdown(
        f"""
        Ikuti alur singkat berikut untuk meminjam buku, perangkat lab, atau fasilitas di **{settings['campus_name']}**:

        1. **Cari & pilih fasilitas** di menu **Katalog** atau langsung lewat bilah pencarian cepat.
        2. **Pilih rentang tanggal** di halaman **Ajukan Pinjam** dengan mengklik atau menggeser (*swipe*) kalender interaktif.
        3. **Pilih metode pembayaran sederhana** (`QRIS Kampus`, `Transfer Bank`, atau `Tunai di Loket`) dan simpan nomor transaksi (`TRX-XXXX`).
        """
    )
    with st.container(border=True):
        c1, c2 = st.columns(2)
        c1.metric("Tarif denda keterlambatan", f"{money(settings['fine_per_day'])} / hari")
        c2.metric("Batas durasi standar", f"{settings['default_max_days']} hari")
    st.markdown("")
    if st.button("Mulai pinjam sekarang", type="primary", icon=":material/arrow_forward:", width="stretch", key="dialog_start_loan"):
        go_to("Katalog")
        st.rerun()


def _clear_admin_feedback() -> None:
    st.session_state.admin_feedback = None


@st.dialog("Notifikasi Fasilitas", width="small", on_dismiss=_clear_admin_feedback)
def show_admin_feedback_dialog(feedback: dict) -> None:
    ok = bool(feedback.get("ok"))
    title = str(feedback.get("title") or ("Berhasil" if ok else "Gagal"))
    message = str(feedback.get("message") or "")
    detail = str(feedback.get("detail") or "")

    st.markdown(f"#### {html.escape(title)}")
    if ok:
        st.success(message, icon=":material/check_circle:")
    else:
        st.error(message, icon=":material/error:")
    if detail:
        st.caption(detail)
    if st.button("OK, Mengerti" if ok else "Tutup", type="primary", width="stretch", key="close_admin_feedback_btn"):
        st.session_state.admin_feedback = None
        st.rerun()


@st.dialog("Konfirmasi hapus inventaris", width="small")
def confirm_delete_dialog(kode: str, nama: str) -> None:
    st.warning(f"Item **{kode} — {nama}** akan dihapus permanen dari daftar inventaris.", icon=":material/warning:")
    col_a, col_b = st.columns(2)
    if col_a.button("Batal", width="stretch", key="cancel_del_modal"):
        st.session_state.confirm_delete_kode = None
        st.rerun()
    if col_b.button("Ya, hapus", type="primary", icon=":material/delete:", width="stretch", key="confirm_del_modal"):
        try:
            delete_item(DATA, kode)
            st.session_state.confirm_delete_kode = None
            st.session_state.admin_feedback = {
                "ok": True,
                "title": "Fasilitas Berhasil Dihapus",
                "message": f"Fasilitas **{kode} — {nama}** berhasil dihapus dari inventaris.",
            }
            st.rerun()
        except ValueError as err:
            st.session_state.confirm_delete_kode = None
            st.session_state.admin_feedback = {
                "ok": False,
                "title": "Tidak Berhasil Dihapus",
                "message": str(err),
            }
            st.rerun()


@st.dialog("Konfirmasi batalkan transaksi", width="small")
def confirm_cancel_trx_dialog(tid: str, peminjam: str, item_name: str) -> None:
    st.warning(
        f"Batalkan transaksi **{tid}** ({peminjam} — {item_name})? Jika berstatus *Dipinjam*, stok akan otomatis dikembalikan.",
        icon=":material/warning:",
    )
    col_a, col_b = st.columns(2)
    if col_a.button("Tutup", width="stretch", key="close_cancel_trx"):
        st.session_state.confirm_cancel_tid = None
        st.rerun()
    if col_b.button("Ya, batalkan", type="primary", icon=":material/delete_forever:", width="stretch", key="exec_cancel_trx"):
        try:
            cancel_transaction(DATA, tid)
            st.session_state.confirm_cancel_tid = None
            st.toast(f"Transaksi {tid} dibatalkan.", icon=":material/check_circle:")
            st.rerun()
        except ValueError as err:
            st.error(str(err))
