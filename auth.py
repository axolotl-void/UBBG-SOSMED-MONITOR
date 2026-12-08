"""Akun & sesi login — tanpa dependency baru.

Password TIDAK disimpan sebagai teks. Yang disimpan hanya hash scrypt
(werkzeug.security, sudah ikut Flask). Sesi ditandatangani secret_key.

Pemakaian:
    python3 auth.py tambah --user kaprodi --nama "Ketua Prodi"
    python3 auth.py daftar
    python3 auth.py hapus --user kaprodi
"""
import argparse
import getpass
import json
import os
import sqlite3
import sys
import time

from werkzeug.security import check_password_hash, generate_password_hash

HERE = os.path.dirname(os.path.abspath(__file__))
# Sama seperti summary.py: DB bisa diarahkan lewat env. Tanpa ini, menjalankan
# aplikasi dengan UBBG_DB menghasilkan login yang memakai DB BERBEDA dari data
# yang ditampilkan (auth jatuh ke ubbg.db bawaan) — membingungkan dan berbahaya
# saat uji/deploy.
DB = os.environ.get("UBBG_DB") or os.path.join(HERE, "ubbg.db")

# Batas percobaan gagal: kunci sementara supaya password tidak bisa ditebak
# berulang. Disimpan di memori proses — cukup untuk 1 server, hilang saat
# restart (itu perilaku yang diinginkan: bukan ban permanen).
_GAGAL = {}
BATAS_GAGAL = 5
JEDA_KUNCI = 300  # detik


def siapkan():
    with sqlite3.connect(DB) as konek:
        konek.execute("""
            CREATE TABLE IF NOT EXISTS pengguna(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user TEXT NOT NULL UNIQUE,
                nama TEXT NOT NULL,
                peran TEXT NOT NULL DEFAULT 'Ketua Program Studi',
                sandi_hash TEXT NOT NULL,
                dibuat REAL NOT NULL
            )""")


def tambah(user, nama, sandi, peran="Ketua Program Studi"):
    siapkan()
    with sqlite3.connect(DB) as konek:
        konek.execute(
            "INSERT INTO pengguna(user,nama,peran,sandi_hash,dibuat) VALUES(?,?,?,?,?)",
            (user.strip().lower(), nama.strip(), peran,
             generate_password_hash(sandi), time.time()))


def ganti_sandi(user, sandi):
    siapkan()
    with sqlite3.connect(DB) as konek:
        konek.execute("UPDATE pengguna SET sandi_hash=? WHERE user=?",
                      (generate_password_hash(sandi), user.strip().lower()))
        return konek.total_changes > 0


def daftar():
    siapkan()
    with sqlite3.connect(DB) as konek:
        return konek.execute(
            "SELECT user,nama,peran,dibuat FROM pengguna ORDER BY user").fetchall()


def daftar_lengkap():
    """Untuk halaman Pengaturan: id + jumlah, bukan hanya nama."""
    siapkan()
    with sqlite3.connect(DB) as konek:
        return konek.execute(
            "SELECT id,user,nama,peran,dibuat FROM pengguna ORDER BY user").fetchall()


def ambil(user):
    siapkan()
    with sqlite3.connect(DB) as konek:
        r = konek.execute(
            "SELECT id,user,nama,peran,dibuat FROM pengguna WHERE user=?",
            ((user or "").strip().lower(),)).fetchone()
        return r


def ubah(user, nama=None, peran=None):
    """Ubah nama/peran. Sandi tidak disentuh di sini."""
    siapkan()
    kini = ambil(user)
    if not kini:
        return False
    nama = (nama or kini[2]).strip() or kini[2]
    peran = (peran or kini[3]).strip() or kini[3]
    with sqlite3.connect(DB) as konek:
        konek.execute("UPDATE pengguna SET nama=?, peran=? WHERE user=?",
                      (nama, peran, user.strip().lower()))
        return konek.total_changes > 0


def jumlah():
    siapkan()
    with sqlite3.connect(DB) as konek:
        return konek.execute("SELECT COUNT(*) FROM pengguna").fetchone()[0]


USER_POLA = r"^[a-z0-9._-]{3,32}$"


def valid_user(user):
    import re
    return bool(re.match(USER_POLA, (user or "").strip().lower()))


def valid_sandi(sandi):
    """Aturan sandi: minimal 8 karakter. Tidak dipaksa simbol — sandi panjang
    lebih kuat daripada sandi pendek berjejal simbol, dan aturan berlebihan
    membuat orang menuliskan sandi di kertas."""
    return len(sandi or "") >= 8


def hapus(user):
    siapkan()
    with sqlite3.connect(DB) as konek:
        konek.execute("DELETE FROM pengguna WHERE user=?", (user.strip().lower(),))
        return konek.total_changes > 0


def cek(user, sandi):
    """-> (ok, nama, peran, sisa_jeda_detik)."""
    user = (user or "").strip().lower()
    sekarang = time.time()
    catatan = _GAGAL.get(user)
    if catatan and catatan["n"] >= BATAS_GAGAL:
        sisa = int(catatan["sampai"] - sekarang)
        if sisa > 0:
            return False, None, None, sisa
        _GAGAL.pop(user, None)

    siapkan()
    with sqlite3.connect(DB) as konek:
        baris = konek.execute(
            "SELECT nama, peran, sandi_hash FROM pengguna WHERE user=?",
            (user,)).fetchone()

    # Selalu jalankan check_password_hash walau user tidak ada, supaya waktu
    # respons tidak membocorkan apakah username terdaftar.
    samar = ("pbkdf2:sha256:600000$" + "0" * 16 + "$" + "0" * 64)
    hash_ = baris[2] if baris else samar
    cocok = check_password_hash(hash_, sandi or "")

    if not baris or not cocok:
        c = _GAGAL.setdefault(user, {"n": 0, "sampai": 0})
        c["n"] += 1
        if c["n"] >= BATAS_GAGAL:
            c["sampai"] = sekarang + JEDA_KUNCI
        return False, None, None, 0

    _GAGAL.pop(user, None)
    return True, baris[0], baris[1], 0


def main():
    p = argparse.ArgumentParser(description="Kelola akun login UBBG Monitoring")
    sub = p.add_subparsers(dest="aksi", required=True)

    t = sub.add_parser("tambah", help="buat akun baru")
    t.add_argument("--user", required=True)
    t.add_argument("--nama", required=True)
    t.add_argument("--peran", default="Ketua Program Studi")
    t.add_argument("--sandi", help="kalau kosong, ditanya interaktif (disarankan)")

    g = sub.add_parser("sandi", help="ganti sandi")
    g.add_argument("--user", required=True)
    g.add_argument("--sandi")

    h = sub.add_parser("hapus", help="hapus akun")
    h.add_argument("--user", required=True)

    sub.add_parser("daftar", help="lihat akun")

    a = p.parse_args()
    if a.aksi == "tambah":
        sandi = a.sandi or getpass.getpass("Sandi baru: ")
        if len(sandi) < 8:
            sys.exit("Sandi minimal 8 karakter.")
        tambah(a.user, a.nama, sandi, a.peran)
        print(f"Akun '{a.user}' dibuat.")
    elif a.aksi == "sandi":
        sandi = a.sandi or getpass.getpass("Sandi baru: ")
        if len(sandi) < 8:
            sys.exit("Sandi minimal 8 karakter.")
        print("Sandi diganti." if ganti_sandi(a.user, sandi) else "Akun tidak ada.")
    elif a.aksi == "hapus":
        print("Dihapus." if hapus(a.user) else "Akun tidak ada.")
    else:
        for u, n, r, d in daftar():
            print(f"{u:16s} {n:24s} {r:24s} {time.strftime('%Y-%m-%d', time.localtime(d))}")


if __name__ == "__main__":
    main()
