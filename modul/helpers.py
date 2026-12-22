import hashlib
import io
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from PIL import Image, ImageDraw
import streamlit as st

from modul.logic import (
    cancel_transaction,
    create_auth_session,
    delete_auth_session,
    delete_category,
    delete_item,
    delete_user_account,
    get_auth_session,
    money,
    reset_demo_data,
)

# =============================================================================
# 1. PATH & KONSTANTA HALAMAN
# =============================================================================
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA = ROOT_DIR
ASSETS = ROOT_DIR / "assets"
UPLOADS = ASSETS / "uploads"

USER_PAGES = ["Beranda", "Katalog", "Ajukan Pinjam", "Pengembalian"]
ADMIN_PAGES = ["Beranda", "Katalog", "Ajukan Pinjam", "Pengembalian", "Admin"]
IMAGE_PRESETS = {
    "library": "photo_library.jpg",
    "lab": "photo_lab.jpg",
    "facility": "photo_facility.jpg",
}


# =============================================================================
# 2. NAVIGASI & SESI LOGIN PERSISTEN (100% PYTHON)
# =============================================================================
def get_accessible_pages():
    if st.session_state.get("auth_role") == "admin":
        return ADMIN_PAGES
    return USER_PAGES


def go_to(page, kode=None, category=None, search=None, avail=None):
    st.session_state.page = page
    if kode is not None:
        st.session_state.selected_kode = kode
    if category is not None:
        st.session_state.catalog_category = category
        st.session_state["cat_filter_box"] = category
    if search is not None:
        st.session_state.catalog_search = search
        st.session_state["cat_search_box"] = search
    if avail is not None:
        st.session_state.catalog_avail = avail
        st.session_state["cat_avail_box"] = avail


def reset_catalog_filters():
    """Kembalikan seluruh filter katalog ke nilai awal."""
    st.session_state.catalog_search = ""
    st.session_state.catalog_category = "Semua"
    st.session_state.catalog_avail = "Semua Item"
    st.session_state["cat_search_box"] = ""
    st.session_state["cat_filter_box"] = "Semua"
    st.session_state["cat_avail_box"] = "Semua Item"
    st.session_state["cat_sort_box"] = "Stok Terbanyak"


def login_session(role, user=None, page="Beranda"):
    sid = create_auth_session(DATA, role, user, page=page)
    st.session_state.auth_role = role
    st.session_state.auth_user = user
    st.session_state.admin_ok = (role == "admin")
    st.session_state.auth_sid = sid
    st.session_state.page = page
    st.query_params["sid"] = sid


def restore_session_from_url():
    if st.session_state.get("auth_role") is not None:
        return
    qp_sid = st.query_params.get("sid")
    if not qp_sid:
        return

    entry = get_auth_session(DATA, qp_sid)
    if not entry or entry.get("role") not in ("user", "admin"):
        st.query_params.pop("sid", None)
        return

    role = entry["role"]
    st.session_state.auth_role = role
    st.session_state.auth_user = entry.get("user")
    st.session_state.admin_ok = (role == "admin")
    st.session_state.auth_sid = qp_sid
    allowed = ADMIN_PAGES if role == "admin" else USER_PAGES
    if entry.get("page") in allowed:
        st.session_state.page = entry["page"]
    if entry.get("selected_kode"):
        st.session_state.selected_kode = entry["selected_kode"]


def logout_session():
    sid = st.session_state.get("auth_sid") or st.query_params.get("sid")
    delete_auth_session(DATA, sid)
    st.query_params.pop("sid", None)
    st.session_state.auth_role = None
    st.session_state.auth_user = None
    st.session_state.admin_ok = False
    st.session_state.auth_sid = None
    st.session_state.page = "Beranda"
    st.session_state.last_receipt = None


# =============================================================================
# 3. GAMBAR, UNGGAHAN & FORMAT TANGGAL
# =============================================================================
def _build_placeholder_png(preset_key="facility", width=640, height=360):
    """Bangun gambar cadangan PNG murni Python (Pillow) tanpa file SVG/XML."""
    palettes = {
        "hero": ((234, 229, 220), (125, 88, 50), (35, 33, 30)),
        "library": ((238, 232, 222), (142, 99, 52), (48, 42, 36)),
        "lab": ((230, 233, 229), (90, 107, 92), (35, 33, 30)),
        "facility": ((235, 229, 220), (140, 123, 107), (35, 33, 30)),
    }
    bg, accent, ink = palettes.get(preset_key, palettes["facility"])
    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((28, 28, width - 28, height - 28), radius=24, outline=accent, width=3)
    draw.rounded_rectangle((56, 56, 176, 84), radius=12, fill=ink)
    draw.rounded_rectangle((56, height - 96, width - 56, height - 56), radius=14, fill=accent)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _preset_path(preset_key):
    fname = IMAGE_PRESETS.get(preset_key, "photo_facility.jpg")
    fpath = ASSETS / fname
    if fpath.exists():
        return str(fpath)
    return _build_placeholder_png(preset_key)


def hero_photo_path():
    hero_photo = ASSETS / "hero_campus_photo.jpg"
    if hero_photo.exists():
        return str(hero_photo)
    return _build_placeholder_png("hero", width=960, height=540)


def resolve_item_image_path(gambar, kategori):
    """Kembalikan path file gambar atau URL untuk st.image()."""
    val = str(gambar or "").strip()
    if val.startswith(("http://", "https://", "data:")):
        return val
    if val in IMAGE_PRESETS:
        return _preset_path(val)
    if val:
        norm_val = val.replace("\\", "/")
        for candidate in (DATA / norm_val, UPLOADS / norm_val):
            if candidate.exists():
                return str(candidate)
    k_low = str(kategori).lower()
    if "buku" in k_low or "pustaka" in k_low:
        return _preset_path("library")
    if "lab" in k_low or "alat" in k_low:
        return _preset_path("lab")
    return _preset_path("facility")


def save_uploaded_image(uploaded_file, kode):
    UPLOADS.mkdir(parents=True, exist_ok=True)
    ext = Path(uploaded_file.name).suffix.lower() or ".png"
    safe_code = "".join(ch for ch in str(kode).upper() if ch.isalnum() or ch in ("-", "_")) or "ITEM"
    target = UPLOADS / f"{safe_code}{ext}"
    target.write_bytes(uploaded_file.getbuffer())
    return str(target.relative_to(DATA)).replace("\\", "/")


def resolve_form_image(uploaded, preset, url_text, kode, fallback=""):
    if uploaded is not None:
        return save_uploaded_image(uploaded, kode)
    if preset in ("URL gambar kustom", "URL kustom"):
        return url_text.strip()
    if preset in IMAGE_PRESETS:
        return preset
    return fallback


def save_payment_proof(uploaded_file, tag="BUKTI"):
    """Simpan file bukti transfer/QRIS ke assets/uploads dan kembalikan path relatif."""
    UPLOADS.mkdir(parents=True, exist_ok=True)
    ext = Path(uploaded_file.name).suffix.lower() or ".png"
    safe_tag = "".join(ch for ch in str(tag).upper() if ch.isalnum() or ch in ("-", "_")) or "BUKTI"
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    target = UPLOADS / f"bukti_{safe_tag}_{stamp}{ext}"
    target.write_bytes(uploaded_file.getbuffer())
    return str(target.relative_to(DATA)).replace("\\", "/")


def render_payment_proof_preview(bukti_val, key_prefix="proof"):
    """Tampilkan pratinjau bukti transfer/QRIS (gambar, PDF, atau catatan referensi)."""
    val = str(bukti_val or "").strip()
    if not val:
        st.warning("User belum mengunggah bukti pembayaran / referensi transfer.", icon=":material/receipt:")
        return

    parts = [p.strip() for p in val.split("|", 1)]
    primary = parts[0]
    note = parts[1] if len(parts) > 1 else ""
    norm_path = primary.replace("\\", "/")
    candidate = DATA / norm_path

    if norm_path.startswith("assets/uploads/") and candidate.exists():
        if candidate.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            st.image(str(candidate), caption="Bukti pembayaran yang diunggah", width=280)
        else:
            st.download_button(
                f"Unduh bukti ({candidate.name})",
                data=candidate.read_bytes(),
                file_name=candidate.name,
                icon=":material/download:",
                key=f"dl_{key_prefix}_{candidate.name}",
            )
        if note:
            st.caption(f"Catatan referensi: **{note}**")
    else:
        st.info(f"Referensi / Bukti Pembayaran: **{val}**", icon=":material/receipt_long:")


def time_greeting():
    offset_mins = getattr(st.context, "timezone_offset", None)
    if isinstance(offset_mins, (int, float)):
        now = datetime.now(timezone.utc) - timedelta(minutes=int(offset_mins))
    else:
        now = datetime.now()
    hour = now.hour
    if hour < 11:
        return "Selamat pagi"
    if hour < 15:
        return "Selamat siang"
    if hour < 18:
        return "Selamat sore"
    return "Selamat malam"


def format_id_date(iso_str):
    months = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
    try:
        dt = date.fromisoformat(str(iso_str)[:10])
        return f"{dt.day} {months[dt.month - 1]} {dt.year}"
    except ValueError:
        return str(iso_str)


# =============================================================================
# 4. KOMPONEN TAMPILAN BERSAMA (100% PYTHON + NATIVE STREAMLIT)
# =============================================================================
def date_range_calendar(key, start_date, end_date, min_date=None, max_days=14, booked_map=None):
    """Pemilih rentang tanggal interaktif murni Python dengan tombol durasi cepat."""
    min_d = min_date or date.today()
    safe_start = max(min_d, start_date)
    safe_end = max(safe_start, end_date)
    if (safe_end - safe_start).days > max_days:
        safe_end = safe_start + timedelta(days=max_days)

    with st.container(border=True):
        st.subheader(":material/calendar_month: Jadwal & Rentang Tanggal Pinjam")
        st.caption(f"Pilih tanggal mulai dan selesai pada kalender di bawah (maksimal **{int(max_days)} hari**).")

        preset_days = sorted({1, 3, 7, int(max_days)})
        p_cols = st.columns(len(preset_days))
        for p_col, d_cnt in zip(p_cols, preset_days):
            if p_col.button(f"{d_cnt} hari", key=f"{key}_preset_{d_cnt}", width="stretch"):
                safe_end = safe_start + timedelta(days=d_cnt)
                st.session_state.cal_start = safe_start
                st.session_state.cal_end = safe_end
                st.session_state[f"{key}_picker"] = (safe_start, safe_end)
                st.rerun()

        if f"{key}_picker" not in st.session_state:
            st.session_state[f"{key}_picker"] = (safe_start, safe_end)

        picked = st.date_input(
            "Rentang tanggal pinjam (Mulai – Selesai)",
            min_value=min_d,
            max_value=min_d + timedelta(days=365),
            format="DD/MM/YYYY",
            key=f"{key}_picker",
        )

        if isinstance(picked, tuple) and len(picked) == 2:
            s, e = picked
        elif isinstance(picked, tuple) and len(picked) == 1:
            s, e = picked[0], picked[0]
        else:
            s, e = safe_start, safe_end

        if e < s:
            s, e = e, s
        if (e - s).days > max_days:
            e = s + timedelta(days=max_days)
            st.warning(f"Durasi disesuaikan ke batas maksimal **{int(max_days)} hari**.", icon=":material/info:")

        dur = (e - s).days
        dur_text = "1 hari (hari yang sama)" if dur == 0 else f"{dur} hari"
        m1, m2, m3 = st.columns(3)
        m1.metric("Tanggal Mulai", format_id_date(s.isoformat()))
        m2.metric("Tanggal Selesai", format_id_date(e.isoformat()))
        m3.metric("Durasi Pinjam", dur_text)

        if booked_map:
            busy = sorted(k for k in booked_map.keys() if k >= min_d.isoformat())
            if busy:
                sample = ", ".join(format_id_date(d) for d in busy[:5])
                extra = f" (+{len(busy) - 5} tanggal lain)" if len(busy) > 5 else ""
                st.caption(f"Tanggal dengan peminjaman aktif lainnya: {sample}{extra}")

    return s, e


def render_brand_logo():
    st.markdown("### **RK · RUANG KAMPUS**")


def render_user_chip(display_name, role_tag, is_admin):
    first_name = display_name.split()[0] if display_name.split() else display_name
    label = f"{first_name} · {role_tag}"
    st.badge(label, icon=":material/verified_user:" if is_admin else ":material/person:", color="orange" if is_admin else "gray")


def render_footer(settings):
    st.divider()
    c1, c2 = st.columns([1.2, 1])
    c1.caption(f"RUANGKAMPUS · {settings['campus_name']}")
    c2.caption(f"{settings['unit_name']} · Sistem Layanan & Peminjaman Kampus (100% Python)")


def section_header(title, subtitle="", eyebrow="RUANGKAMPUS"):
    if eyebrow:
        st.caption(eyebrow)
    st.subheader(title)
    if subtitle:
        st.caption(subtitle)


def render_flow_steps(steps, current_idx=0):
    """Tampilkan indikator alur langkah secara horizontal murni dengan widget native."""
    cols = st.columns(max(1, len(steps)))
    for i, (col, label) in enumerate(zip(cols, steps)):
        if i < current_idx:
            col.badge(f"{i + 1}. {label}", icon=":material/check_circle:", color="green")
        elif i == current_idx:
            col.badge(f"{i + 1}. {label}", icon=":material/radio_button_checked:", color="orange")
        else:
            col.badge(f"{i + 1}. {label}", icon=":material/radio_button_unchecked:", color="gray")


def render_arch_kpi_strip(items):
    """Tampilkan ringkasan KPI secara horizontal memakai st.metric native."""
    cols = st.columns(max(1, len(items)))
    for col, (title, value, sub) in zip(cols, items):
        col.metric(str(title), str(value), help=str(sub), border=True)


def render_item_spotlight(sel_row):
    img_path = resolve_item_image_path(sel_row["gambar"], sel_row["kategori"])
    with st.container(border=True):
        c_img, c_info = st.columns([1, 3.2], vertical_alignment="center")
        with c_img:
            if img_path:
                st.image(img_path, width="stretch")
        with c_info:
            b1, b2 = st.columns([1, 2.5])
            b1.badge(str(sel_row["kategori"]), color="gray")
            b2.badge(f"{int(sel_row['stok'])} unit siap · {sel_row['kode']}", color="green" if int(sel_row["stok"]) > 0 else "red")
            st.markdown(f"#### {sel_row['nama']}")
            st.caption(f"{sel_row['lokasi'] or 'Kampus'} · Maksimal pinjam {int(sel_row['maks_hari'])} hari · {sel_row['keterangan'] or 'Tersedia untuk kegiatan akademik.'}")


def _qr_matrix(text):
    """Bangun matriks QR Code standar ISO/IEC 18004 (Version 4-L, 33x33) murni dengan Python."""
    raw = str(text).encode("utf-8")[:78]
    size = 33

    bits = [0, 1, 0, 0]
    for b in range(7, -1, -1):
        bits.append((len(raw) >> b) & 1)
    for byte in raw:
        for b in range(7, -1, -1):
            bits.append((byte >> b) & 1)
    for _ in range(min(4, 80 * 8 - len(bits))):
        bits.append(0)
    while len(bits) % 8 != 0:
        bits.append(0)
    data_cw = [sum(bits[i + b] << (7 - b) for b in range(8)) for i in range(0, len(bits), 8)]
    pad_bytes = [0xEC, 0x11]
    while len(data_cw) < 80:
        data_cw.append(pad_bytes[len(data_cw) % 2])

    exp = [1] * 512
    log = [0] * 256
    val = 1
    for i in range(1, 256):
        val <<= 1
        if val & 0x100:
            val ^= 0x11D
        exp[i] = val
        log[val] = i
    for i in range(255, 512):
        exp[i] = exp[i - 255]

    def gf_mul(a, b):
        return 0 if (a == 0 or b == 0) else exp[log[a] + log[b]]

    gen = [1]
    for i in range(20):
        nxt = [0] * (len(gen) + 1)
        for j, g in enumerate(gen):
            nxt[j] ^= g
            nxt[j + 1] ^= gf_mul(g, exp[i])
        gen = nxt

    rem = list(data_cw) + [0] * 20
    for i in range(80):
        coef = rem[i]
        if coef != 0:
            for j, g in enumerate(gen):
                rem[i + j] ^= gf_mul(g, coef)
    codewords = data_cw + rem[80:]

    grid = [[None] * size for _ in range(size)]
    fixed = [[False] * size for _ in range(size)]

    def set_mod(x, y, dark, is_fixed=True):
        grid[y][x] = dark
        fixed[y][x] = is_fixed

    def draw_finder(ox, oy):
        for dy in range(-1, 8):
            for dx in range(-1, 8):
                xx, yy = ox + dx, oy + dy
                if 0 <= xx < size and 0 <= yy < size:
                    in_sep = dx in (-1, 7) or dy in (-1, 7)
                    dark = (not in_sep) and (dx in (0, 6) or dy in (0, 6) or (2 <= dx <= 4 and 2 <= dy <= 4))
                    set_mod(xx, yy, dark)

    draw_finder(0, 0)
    draw_finder(size - 7, 0)
    draw_finder(0, size - 7)

    for dy in range(-2, 3):
        for dx in range(-2, 3):
            dark = max(abs(dx), abs(dy)) in (0, 2)
            set_mod(26 + dx, 26 + dy, dark)

    for i in range(8, size - 8):
        if not fixed[6][i]:
            set_mod(i, 6, i % 2 == 0)
        if not fixed[i][6]:
            set_mod(6, i, i % 2 == 0)
    set_mod(8, size - 8, True)

    for i in range(9):
        if not fixed[8][i]:
            set_mod(i, 8, False)
        if not fixed[i][8]:
            set_mod(8, i, False)
    for i in range(8):
        set_mod(size - 1 - i, 8, False)
        if i < 7:
            set_mod(8, size - 1 - i, False)

    bitstream = [(cw >> b) & 1 for cw in codewords for b in range(7, -1, -1)]
    idx = 0
    up = True
    x = size - 1
    while x > 0:
        if x == 6:
            x -= 1
        ys = range(size - 1, -1, -1) if up else range(size)
        for y in ys:
            for dx in (0, -1):
                xx = x + dx
                if not fixed[y][xx]:
                    bit = bitstream[idx] if idx < len(bitstream) else 0
                    idx += 1
                    grid[y][xx] = bool(bit ^ (((xx + y) % 2) == 0))
        up = not up
        x -= 2

    fmt = 0x77C4
    fmt_bits = [(fmt >> i) & 1 for i in range(14, -1, -1)]
    tl_coords = [(0, 8), (1, 8), (2, 8), (3, 8), (4, 8), (5, 8), (7, 8), (8, 8), (8, 7), (8, 5), (8, 4), (8, 3), (8, 2), (8, 1), (8, 0)]
    for k, (cx, cy) in enumerate(tl_coords):
        grid[cy][cx] = bool(fmt_bits[k])
    for k in range(7):
        grid[size - 1 - k][8] = bool(fmt_bits[k])
    for k in range(8):
        grid[8][size - 8 + k] = bool(fmt_bits[7 + k])

    return grid


def _qris_png_bytes(payload_text, scale=7):
    """Bangun byte PNG QR Code standar ISO/IEC 18004 dengan Pillow."""
    grid = _qr_matrix(payload_text)
    size = len(grid)
    quiet = 3
    dim = (size + quiet * 2) * scale
    img = Image.new("RGB", (dim, dim), (255, 255, 255))
    pixels = img.load()
    for y in range(size):
        for x in range(size):
            if grid[y][x]:
                px0 = (x + quiet) * scale
                py0 = (y + quiet) * scale
                for dy in range(scale):
                    for dx in range(scale):
                        pixels[px0 + dx, py0 + dy] = (17, 17, 17)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_qris_card(kode_ref, total_fee, campus_name="RuangKampus"):
    """Tampilkan standee QRIS Kampus siap scan secara native dengan st.image."""
    qr_payload = f"QRIS|{kode_ref}|RP{int(total_fee)}|{str(campus_name)[:20]}"
    qr_bytes = _qris_png_bytes(qr_payload)
    nmid_num = int(hashlib.md5(str(kode_ref).encode("utf-8")).hexdigest()[:9], 16) % 1000000000
    nmid_code = f"ID93600911{nmid_num:09d}"

    with st.container(border=True):
        h1, h2 = st.columns([2.2, 1])
        h1.markdown("**QRIS** · QR Code Standar Pembayaran Nasional")
        h2.badge("GPN", color="red")
        st.markdown(f"**RUANG KAMPUS · {str(campus_name).upper()}**")
        st.caption(f"NMID: `{nmid_code}` · Ref: `{kode_ref}` · Nominal: **{money(total_fee)}**")
        st.image(qr_bytes, width=210)
        st.caption("Mendukung: OVO · GoPay · DANA · LinkAja · ShopeePay · BCA · Mandiri · BRI · BNI")
        st.download_button(
            "Unduh QRIS (.png)",
            data=qr_bytes,
            file_name=f"{kode_ref}_qris.png",
            mime="image/png",
            icon=":material/download:",
            key=f"dl_qris_{abs(hash(qr_payload)) % 100000}",
        )


def render_payment_summary_box(item_name, qty, dur_display, bill_days, fee_rate, total_fee):
    with st.container(border=True):
        st.markdown(f"**{int(qty)}× {item_name}**")
        st.caption(f"Durasi: {dur_display} · Tarif ({bill_days}h × {money(fee_rate)})")
        st.metric("Total Pembayaran", money(total_fee))


def render_item_card(row, key_prefix, selected_kode=None, detailed=False):
    """Tampilkan kartu fasilitas murni Python dengan st.image, badge, progress, & tombol."""
    kode_r = str(row["kode"])
    stok_val = int(row["stok"])
    can_pick = stok_val > 0 and row["kondisi"] != "Maintenance"
    is_sel = detailed and selected_kode == kode_r
    img_path = resolve_item_image_path(row["gambar"], row["kategori"])

    pct = 0 if not can_pick else min(100, max(18, int(stok_val / 15 * 100)))
    cond_color = "red" if row["kondisi"] == "Maintenance" else ("orange" if row["kondisi"] == "Terbatas" else "green")

    with st.container(border=True, height="stretch"):
        if img_path:
            st.image(img_path, width="stretch")

        b1, b2 = st.columns(2)
        b1.badge(str(row["kategori"]), color="gray")
        b2.badge(str(row["kondisi"]), color=cond_color)

        title_suffix = " (Dipilih)" if is_sel else ""
        st.markdown(f"**{row['nama']}**{title_suffix}")
        st.caption(row["keterangan"] or "Fasilitas penunjang kegiatan akademik.")
        st.caption(f"{row['lokasi'] or 'Kampus'} · Maks {int(row['maks_hari'])} hari · **{stok_val} unit siap**")
        st.progress(pct / 100.0)

        if can_pick:
            btn_label = "Pinjam fasilitas ini" if detailed else "Pinjam sekarang"
        else:
            btn_label = "Tidak tersedia"
        btn_icon = ":material/arrow_forward:" if detailed else ":material/calendar_month:"
        btn_type = "primary" if (detailed and is_sel) else "secondary"

        return st.button(
            btn_label,
            key=f"{key_prefix}_{kode_r}",
            type=btn_type,
            disabled=not can_pick,
            icon=btn_icon,
            width="stretch",
        )


# =============================================================================
# 5. MODAL DIALOG & POPUP NOTIFIKASI
# =============================================================================
@st.dialog("Panduan peminjaman fasilitas", width="medium")
def show_guide_dialog(settings):
    st.markdown(
        f"""
        Ikuti alur singkat berikut untuk meminjam buku, perangkat lab, atau fasilitas di **{settings['campus_name']}**:

        1. **Cari & pilih fasilitas** di menu **Katalog** atau langsung lewat bilah pencarian cepat.
        2. **Pilih rentang tanggal** di halaman **Ajukan Pinjam** dan unggah bukti transfer/QRIS.
        3. **Tunggu persetujuan & konfirmasi pembayaran admin**, lalu pantau status atau tagihan di menu **Pengembalian**.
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


def set_popup(ok, title, message, detail=""):
    """Simpan notifikasi popup global agar tampil sebagai dialog modal pada rerun berikutnya."""
    st.session_state.app_popup = {
        "ok": bool(ok),
        "title": str(title),
        "message": str(message),
        "detail": str(detail or ""),
    }


def has_pending_confirm_dialog():
    """Cek apakah ada dialog konfirmasi Ya/Tidak yang sedang menunggu di halaman Admin."""
    return bool(
        st.session_state.get("confirm_delete_kode")
        or st.session_state.get("confirm_cancel_tid")
        or st.session_state.get("confirm_delete_user")
        or st.session_state.get("confirm_delete_category")
        or st.session_state.get("confirm_reset_demo")
    )


def _clear_app_popup():
    st.session_state.app_popup = None
    st.session_state.admin_feedback = None


@st.dialog("Notifikasi", width="small", on_dismiss=_clear_app_popup)
def show_app_popup_dialog(feedback):
    ok = bool(feedback.get("ok"))
    title = str(feedback.get("title") or ("Berhasil" if ok else "Gagal"))
    message = str(feedback.get("message") or "")
    detail = str(feedback.get("detail") or "")

    st.markdown(f"#### {title}")
    if ok:
        st.success(message, icon=":material/check_circle:")
    else:
        st.error(message, icon=":material/error:")
    if detail:
        st.caption(detail)
    if st.button("OK, Mengerti" if ok else "Tutup", type="primary", width="stretch", key="close_app_popup_btn"):
        _clear_app_popup()
        st.rerun()


show_admin_feedback_dialog = show_app_popup_dialog


def _clear_confirm_delete_kode():
    st.session_state.confirm_delete_kode = None


@st.dialog("Konfirmasi Hapus Fasilitas", width="small", on_dismiss=_clear_confirm_delete_kode)
def confirm_delete_dialog(kode, nama):
    st.warning(f"Apakah Anda yakin ingin menghapus permanen fasilitas **{kode} — {nama}** dari inventaris?", icon=":material/warning:")
    col_a, col_b = st.columns(2)
    if col_a.button("Tidak, Batal", width="stretch", key="cancel_del_modal"):
        st.session_state.confirm_delete_kode = None
        st.rerun()
    if col_b.button("Ya, Hapus", type="primary", icon=":material/delete:", width="stretch", key="confirm_del_modal"):
        try:
            delete_item(DATA, kode)
            st.session_state.confirm_delete_kode = None
            set_popup(
                True,
                "Fasilitas Berhasil Dihapus",
                f"Fasilitas **{kode} — {nama}** berhasil dihapus dari inventaris.",
            )
            st.rerun()
        except ValueError as err:
            st.session_state.confirm_delete_kode = None
            set_popup(False, "Fasilitas Tidak Berhasil Dihapus", str(err))
            st.rerun()


def _clear_confirm_cancel_tid():
    st.session_state.confirm_cancel_tid = None


@st.dialog("Konfirmasi Batalkan Transaksi", width="small", on_dismiss=_clear_confirm_cancel_tid)
def confirm_cancel_trx_dialog(tid, peminjam, item_name):
    st.warning(
        f"Apakah Anda yakin ingin membatalkan transaksi **{tid}** ({peminjam} — {item_name})? Jika berstatus *Dipinjam*, stok akan otomatis dikembalikan.",
        icon=":material/warning:",
    )
    col_a, col_b = st.columns(2)
    if col_a.button("Tidak, Batal", width="stretch", key="close_cancel_trx"):
        st.session_state.confirm_cancel_tid = None
        st.rerun()
    if col_b.button("Ya, Batalkan", type="primary", icon=":material/delete_forever:", width="stretch", key="exec_cancel_trx"):
        try:
            cancel_transaction(DATA, tid)
            st.session_state.confirm_cancel_tid = None
            set_popup(
                True,
                "Transaksi Berhasil Dibatalkan",
                f"Transaksi **{tid}** ({peminjam} — {item_name}) berhasil dibatalkan.",
            )
            st.rerun()
        except ValueError as err:
            st.session_state.confirm_cancel_tid = None
            set_popup(False, "Transaksi Tidak Berhasil Dibatalkan", str(err))
            st.rerun()


def _clear_confirm_delete_user():
    st.session_state.confirm_delete_user = None


@st.dialog("Konfirmasi Hapus Akun User", width="small", on_dismiss=_clear_confirm_delete_user)
def confirm_delete_user_dialog(username, nama, nim):
    st.warning(
        f"Apakah Anda yakin ingin menghapus akses akun user **{username}** ({nama} · NIM `{nim}`)?",
        icon=":material/warning:",
    )
    col_a, col_b = st.columns(2)
    if col_a.button("Tidak, Batal", width="stretch", key="cancel_del_user_modal"):
        st.session_state.confirm_delete_user = None
        st.rerun()
    if col_b.button("Ya, Hapus Akun", type="primary", icon=":material/person_remove:", width="stretch", key="confirm_del_user_modal"):
        try:
            delete_user_account(DATA, username)
            st.session_state.confirm_delete_user = None
            set_popup(
                True,
                "Akun User Berhasil Dihapus",
                f"Akses akun **{username}** ({nama}) berhasil dihapus dari sistem.",
            )
            st.rerun()
        except ValueError as err:
            st.session_state.confirm_delete_user = None
            set_popup(False, "Akun User Tidak Berhasil Dihapus", str(err))
            st.rerun()


def _clear_confirm_delete_category():
    st.session_state.confirm_delete_category = None


@st.dialog("Konfirmasi Hapus Kategori", width="small", on_dismiss=_clear_confirm_delete_category)
def confirm_delete_category_dialog(category_name):
    st.warning(
        f"Apakah Anda yakin ingin menghapus kategori **{category_name}**?",
        icon=":material/warning:",
    )
    col_a, col_b = st.columns(2)
    if col_a.button("Tidak, Batal", width="stretch", key="cancel_del_cat_modal"):
        st.session_state.confirm_delete_category = None
        st.rerun()
    if col_b.button("Ya, Hapus Kategori", type="primary", icon=":material/delete:", width="stretch", key="confirm_del_cat_modal"):
        try:
            delete_category(DATA, category_name)
            st.session_state.confirm_delete_category = None
            set_popup(
                True,
                "Kategori Berhasil Dihapus",
                f"Kategori **{category_name}** berhasil dihapus.",
            )
            st.rerun()
        except ValueError as err:
            st.session_state.confirm_delete_category = None
            set_popup(False, "Kategori Tidak Berhasil Dihapus", str(err))
            st.rerun()


def _clear_confirm_reset_demo():
    st.session_state.confirm_reset_demo = None


@st.dialog("Konfirmasi Reset Data", width="small", on_dismiss=_clear_confirm_reset_demo)
def confirm_reset_demo_dialog(mode):
    is_empty = (mode == "empty")
    warn_msg = (
        "Apakah Anda yakin ingin **mengosongkan seluruh daftar transaksi** dan memulihkan stok ke awal?"
        if is_empty
        else "Apakah Anda yakin ingin **memuat ulang data contoh** (inventaris & transaksi akan kembali ke data awal demo)?"
    )
    st.warning(warn_msg, icon=":material/warning:")
    col_a, col_b = st.columns(2)
    if col_a.button("Tidak, Batal", width="stretch", key="cancel_reset_demo_modal"):
        st.session_state.confirm_reset_demo = None
        st.rerun()
    if col_b.button("Ya, Lanjutkan", type="primary", icon=":material/restart_alt:", width="stretch", key="confirm_reset_demo_modal"):
        reset_demo_data(DATA, clear_transactions=is_empty)
        st.session_state.confirm_reset_demo = None
        if is_empty:
            set_popup(True, "Transaksi Berhasil Dikosongkan", "Daftar transaksi telah dikosongkan dan stok inventaris dipulihkan.")
        else:
            set_popup(True, "Data Contoh Berhasil Dipulihkan", "Inventaris dan transaksi contoh berhasil dimuat ulang.")
        st.rerun()
