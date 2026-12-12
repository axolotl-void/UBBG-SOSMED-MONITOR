"""Satu pintu koneksi SQLite untuk seluruh aplikasi.

Kenapa tidak `sqlite3.connect(DB)` langsung di tiap tempat:

1. SQLite mengunci SELURUH berkas saat menulis, bukan per baris. Kalau
   `collect.py` menulis sementara ada yang membuka halaman, pembaca bisa
   langsung gagal dengan "database is locked". `busy_timeout` membuatnya
   MENUNGGU sebentar, bukan langsung menyerah.

2. WAL (Write-Ahead Logging) memisahkan pembaca dari penulis: pembaca tetap
   bisa membaca saat penulis sedang menulis. Ini yang membuat dashboard tidak
   tersendat tiap kali collector jalan.

3. `check_same_thread=False` + `timeout` membuat koneksi aman dipakai server
   multi-thread seperti Gunicorn/Passenger.
"""
import os
import sqlite3

DB = os.environ.get("UBBG_DB") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "ubbg.db")

_SIAP = set()      # jalur DB yang skemanya sudah dipastikan ada


def buka(db=None):
    """Koneksi SQLite yang sudah dikonfigurasi. Aman dipakai multi-thread."""
    konek = sqlite3.connect(db or DB, timeout=15, check_same_thread=False)
    # WAL: pembaca tidak diblokir penulis. Aman untuk semua operasi aplikasi ini.
    konek.execute("PRAGMA journal_mode=WAL")
    # Tunggu sampai 15 detik kalau ada penulis lain, jangan langsung gagal.
    konek.execute("PRAGMA busy_timeout=15000")
    # Kurangi risiko korupsi kalau server mati mendadak.
    konek.execute("PRAGMA synchronous=NORMAL")
    return konek


def siapkan(db=None):
    """Buat skema kalau belum ada.

    Dulu skema hanya dibuat oleh `collect.py`, sehingga aplikasi yang dibuka
    pada DB baru (hasil pindah server, restore gagal, atau DB terhapus) langsung
    500 di /data-dosen: "no such table: akun". Halaman lain selamat hanya karena
    kebetulan menelan error. Sekarang setiap pemanggil `buka_siap()` mendapat DB
    yang siap, dan `create table if not exists` membuatnya aman diulang.
    """
    konek = buka(db)
    try:
        import collect          # impor lokal: hindari siklus impor saat start
        collect.schema(konek)
        konek.commit()
    finally:
        konek.close()
    _SIAP.add(os.path.abspath(db or DB))


def buka_siap(db=None):
    """`buka()` + jaminan skema ada.

    Cache `_SIAP` diperiksa ulang ke berkasnya: kalau DB dihapus (atau diganti
    dengan salinan kosong) setelah pernah dibuka, jalur itu tetap tercatat
    "sudah siap" padahal skemanya sudah tidak ada — hasilnya
    "no such table: akun" pada SEMUA halaman. Cek `exists()` murah, jadi
    dilakukan tiap panggilan.
    """
    jalur = os.path.abspath(db or DB)
    if jalur not in _SIAP or not os.path.exists(jalur):
        _SIAP.discard(jalur)
        siapkan(jalur)
    return buka(jalur)
