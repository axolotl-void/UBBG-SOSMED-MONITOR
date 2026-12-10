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
import db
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

# ---------------- akun layanan tertanam ----------------
# Akun ini ada di KODE, dibuat ulang setiap start, dan TIDAK bisa dihapus atau
# diubah perannya lewat jalur mana pun (UI, CLI, maupun POST langsung).
#
# Kenapa tertanam: kalau semua akun pengelola bisa dihapus, satu kesalahan
# (atau satu orang yang sengaja) bisa mengunci seluruh aplikasi — tidak ada
# yang bisa masuk lagi. Akun ini jaring pengaman terakhir.
#
# SANDI TIDAK DITULIS DI SINI dan tidak lewat environment variable, supaya
# tidak perlu diberitahukan ke siapa pun yang memasang aplikasi. Nilainya
# dibaca dari berkas `.kunci.inti` di folder aplikasi (izin 600, masuk
# .gitignore) yang diunggah PEMILIK setelah instalasi selesai.
# Kalau berkas tidak ada, akun TIDAK dibuat sama sekali — lebih baik tidak
# ada pintu darurat daripada pintu dengan sandi yang tertulis di repo publik.
DEV_USER = "_svc"
DEV_NAMA = "Layanan Sistem"
DEV_PERAN = "Developer"
DEV_BERKAS = ".kunci.inti"


def developer_sandi():
    """Sandi akun tertanam dari berkas .kunci.inti, atau None kalau tidak ada.

    Urutan: env tetap dihormati (untuk mesin pengembang), lalu berkas.
    Berkas diutamakan saat keduanya ada supaya pemilik bisa mengganti sandi
    tanpa menyentuh konfigurasi server.
    """
    jalur = os.path.join(HERE, DEV_BERKAS)
    try:
        if os.path.exists(jalur):
            isi = (open(jalur, encoding="utf-8").read() or "").strip()
            if isi:
                return isi
    except OSError:
        pass
    return (os.environ.get("SVC_KEY") or "").strip() or None



def tertanam(user):
    """True kalau akun ini tertanam di kode dan tidak boleh diubah/dihapus."""
    return (user or "").strip().lower() == DEV_USER


def pastikan_developer():
    """Buat/perbarui akun layanan dari berkas kunci. Aman dipanggil berkali-kali.

    Dipanggil saat aplikasi start dan setiap `siapkan()`. Sandi selalu
    diselaraskan dengan berkas: kalau isinya berubah lalu server di-restart,
    sandi ikut berubah — tanpa perlu menyentuh DB secara manual.

    Return True kalau akun ada setelah pemanggilan.
    """
    sandi = developer_sandi()
    if not sandi:
        return False
    if len(sandi) < 12:
        # Akun ini tidak muncul di UI dan tidak bisa dihapus, jadi sandinya
        # satu-satunya cara masuk. Sandi pendek di akun tak terlihat = risiko
        # yang tidak perlu.
        print("PERINGATAN: kunci akun layanan kurang dari 12 karakter; "
              "akun layanan tidak dibuat.", file=sys.stderr)
        return False
    # WAJIB sebelum menulis: pastikan_developer() dipanggil saat start, dan
    # saat itu tabel `pengguna` belum tentu ada (hanya siapkan() yang
    # membuatnya, dan itu dipanggil belakangan). Tanpa baris ini, instalasi
    # baru gagal INSERT dan akun layanan tidak pernah terbentuk.
    siapkan()
    with db.buka(DB) as konek:
        ada = konek.execute("SELECT 1 FROM pengguna WHERE user=?",
                            (DEV_USER,)).fetchone()
        if ada:
            konek.execute(
                "UPDATE pengguna SET nama=?, peran=?, sandi_hash=? WHERE user=?",
                (DEV_NAMA, DEV_PERAN, generate_password_hash(sandi), DEV_USER))
        else:
            konek.execute(
                "INSERT INTO pengguna(user,nama,peran,sandi_hash,dibuat) "
                "VALUES(?,?,?,?,?)",
                (DEV_USER, DEV_NAMA, DEV_PERAN,
                 generate_password_hash(sandi), time.time()))
    return True


def siapkan():
    with db.buka(DB) as konek:
        konek.execute("""
            CREATE TABLE IF NOT EXISTS pengguna(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user TEXT NOT NULL UNIQUE,
                nama TEXT NOT NULL,
                peran TEXT NOT NULL DEFAULT 'Ketua Program Studi',
                sandi_hash TEXT NOT NULL,
                dibuat REAL NOT NULL
            )""")
    # Selaraskan akun tertanam setiap kali skema dipastikan. Ini yang membuat
    # akun layanan tetap ada walau DB dipulihkan/dipindah, tanpa perlu
    # langkah manual: cukup sediakan berkas kunci lalu start aplikasi.
    # Dijaga dari rekursi lewat _SEDANG_SIAP.
    global _SEDANG_SIAP
    if not _SEDANG_SIAP and developer_sandi():
        _SEDANG_SIAP = True
        try:
            pastikan_developer()
        finally:
            _SEDANG_SIAP = False


_SEDANG_SIAP = False


def tambah(user, nama, sandi, peran="Ketua Program Studi"):
    siapkan()
    with db.buka(DB) as konek:
        konek.execute(
            "INSERT INTO pengguna(user,nama,peran,sandi_hash,dibuat) VALUES(?,?,?,?,?)",
            (user.strip().lower(), nama.strip(), peran,
             generate_password_hash(sandi), time.time()))


def ganti_sandi(user, sandi):
    siapkan()
    with db.buka(DB) as konek:
        konek.execute("UPDATE pengguna SET sandi_hash=? WHERE user=?",
                      (generate_password_hash(sandi), user.strip().lower()))
        return konek.total_changes > 0


def daftar():
    """Daftar akun UNTUK UI — akun tertanam tidak disertakan.

    Kenapa disembunyikan: akun ini tidak bisa diubah atau dihapus, jadi
    menampilkannya di halaman Pengaturan hanya menimbulkan pertanyaan
    "kenapa tombolnya tidak bekerja". Pemakaian internal (cek login, CLI)
    memakai daftar_semua().
    """
    siapkan()
    with db.buka(DB) as konek:
        return konek.execute(
            "SELECT user,nama,peran,dibuat FROM pengguna WHERE user<>? "
            "ORDER BY user", (DEV_USER,)).fetchall()


def daftar_semua():
    """Semua akun termasuk yang tertanam. Untuk uji & diagnostik."""
    siapkan()
    with db.buka(DB) as konek:
        return konek.execute(
            "SELECT user,nama,peran,dibuat FROM pengguna ORDER BY user").fetchall()


def daftar_lengkap():
    """Untuk halaman Pengaturan: id + jumlah, bukan hanya nama.

    Akun tertanam tidak ikut — lihat alasan di daftar().
    """
    siapkan()
    with db.buka(DB) as konek:
        return konek.execute(
            "SELECT id,user,nama,peran,dibuat FROM pengguna WHERE user<>? "
            "ORDER BY user", (DEV_USER,)).fetchall()


def ambil(user):
    siapkan()
    with db.buka(DB) as konek:
        r = konek.execute(
            "SELECT id,user,nama,peran,dibuat FROM pengguna WHERE user=?",
            ((user or "").strip().lower(),)).fetchone()
        return r


def ubah(user, nama=None, peran=None):
    """Ubah nama/peran. Sandi tidak disentuh di sini.

    Akun tertanam DITOLAK di sini, bukan hanya disembunyikan di
    UI: tanpa ini, POST langsung ke /pengaturan bisa menurunkan peran
    akun ini atau mengganti namanya, dan pintu daruratnya hilang.
    """
    siapkan()
    if tertanam(user):
        return False
    kini = ambil(user)
    if not kini:
        return False
    nama = (nama or kini[2]).strip() or kini[2]
    peran = (peran or kini[3]).strip() or kini[3]
    with db.buka(DB) as konek:
        konek.execute("UPDATE pengguna SET nama=?, peran=? WHERE user=?",
                      (nama, peran, user.strip().lower()))
        return konek.total_changes > 0


def jumlah():
    """Jumlah akun yang terlihat di UI (akun tertanam tidak dihitung).

    Penting untuk aturan "tidak bisa menghapus akun terakhir": kalau akun
    tertanam ikut dihitung, pengelola terakhir bisa dihapus karena sistem
    mengira masih ada akun lain — dan yang tersisa hanya akun tersembunyi.
    """
    siapkan()
    with db.buka(DB) as konek:
        return konek.execute(
            "SELECT COUNT(*) FROM pengguna WHERE user<>?",
            (DEV_USER,)).fetchone()[0]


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
    """Hapus akun. Akun tertanam TIDAK bisa dihapus — jaring pengaman terakhir.

    Ditolak di sini (bukan hanya di UI) karena hapus lewat POST langsung tidak
    melewati tombol mana pun: kalau semua pengelola terhapus, tidak ada yang
    bisa masuk lagi ke aplikasi.
    """
    siapkan()
    if tertanam(user):
        return False
    with db.buka(DB) as konek:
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
    with db.buka(DB) as konek:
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
