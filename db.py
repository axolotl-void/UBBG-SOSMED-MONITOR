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
