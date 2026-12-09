from views.admin import render_admin
from views.auth import render_auth_portal
from views.beranda import render_beranda
from views.katalog import render_katalog
from views.pengembalian import render_pengembalian
from views.pinjam import render_pinjam

__all__ = [
    "render_auth_portal",
    "render_beranda",
    "render_katalog",
    "render_pinjam",
    "render_pengembalian",
    "render_admin",
]
