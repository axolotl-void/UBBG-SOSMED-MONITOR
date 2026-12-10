"""Uji end-to-end akun layanan tertanam — dari nol, seperti kondisi server kampus.

Skenario: BTIK sudah hosting, DB kosong, tidak ada env apa pun. Pemilik
mengunggah .kunci.inti, lalu harus bisa:
  1. login tanpa akun lain ada
  2. membuka /developer untuk mengganti token Apify
  3. tidak muncul di daftar pengguna mana pun
  4. tidak bisa dihapus/diubah lewat UI maupun POST
  5. tanpa berkas kunci -> akun TIDAK dibuat (tidak ada pintu tanpa kunci)
"""
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

APP = os.path.expanduser("~/03_Proyek/UBBG-SOSMED-MONITOR")
SANDI = "KunciRahasiaPemilik2026!"

hasil = []


def cek(nama, syarat, info=""):
    hasil.append((bool(syarat), nama, str(info)))
    print(f"  {'OK   ' if syarat else 'GAGAL'} {nama:52} {info}")


def jalan(db_dir, kunci=None, env_extra=None):
    """Jalankan app di proses bersih dengan DB di db_dir. Kembalikan app modul."""
    env = dict(os.environ)
    env.pop("SVC_KEY", None)
    env.pop("DEVELOPER_SANDI", None)
    env["UBBG_DB"] = os.path.join(db_dir, "ubbg.db")
    if env_extra:
        env.update(env_extra)
    kode = f'''
import sys; sys.path.insert(0, {APP!r})
import app as A, auth
print("DEV_USER=" + auth.DEV_USER)
print("sandi_terbaca=" + str(bool(auth.developer_sandi())))
c = A.app.test_client()
r = c.post("/login", data={{"user": auth.DEV_USER, "sandi": {SANDI!r}, "lanjut": ""}})
print("login=" + str(r.status_code) + " " + str(r.headers.get("Location")))
print("jumlah_semua=" + str(len(auth.daftar_semua())))
if r.status_code == 302:
    for p in ("/developer", "/pengaturan", "/dashboard"):
        rr = c.get(p)
        print(f"akses{{p}}=" + str(rr.status_code))
    body = c.get("/pengaturan").get_data(as_text=True)
    print("muncul_di_pengaturan=" + str(auth.DEV_USER in body))
    print("jumlah_terlihat=" + str(len(auth.daftar())))
'''
    p = subprocess.run([sys.executable, "-c", kode], cwd=APP, env=env,
                       capture_output=True, text=True, timeout=60)
    return p.stdout, p.stderr


def main():
    print("=== KASUS 1: TANPA berkas kunci (seperti repo yang di-clone BTIK) ===")
    d1 = tempfile.mkdtemp()
    kunci_asli = os.path.join(APP, ".kunci.inti")
    simpan = open(kunci_asli).read() if os.path.exists(kunci_asli) else None
    if os.path.exists(kunci_asli):
        os.remove(kunci_asli)
    out, err = jalan(d1)
    print(out.strip() or "(kosong)")
    cek("tanpa kunci: sandi tidak terbaca", "sandi_terbaca=False" in out)
    cek("tanpa kunci: login DITOLAK", "login=200" in out)
    cek("tanpa kunci: akun tidak dibuat", "jumlah_semua=0" in out)

    print("\n=== KASUS 2: DENGAN berkas kunci (pemilik unggah sendiri) ===")
    with open(kunci_asli, "w") as f:
        f.write(SANDI + "\n")
    os.chmod(kunci_asli, 0o600)
    d2 = tempfile.mkdtemp()
    out, err = jalan(d2)
    print(out.strip() or "(kosong)")
    cek("dengan kunci: login BERHASIL", "login=302 /dashboard" in out)
    cek("dengan kunci: bisa buka /developer", "akses/developer=200" in out)
    cek("dengan kunci: bisa buka /pengaturan", "akses/pengaturan=200" in out)
    cek("dengan kunci: TIDAK muncul di UI", "muncul_di_pengaturan=False" in out)
    cek("dengan kunci: daftar() kosong", "jumlah_terlihat=0" in out)
    cek("dengan kunci: daftar_semua() = 1", "jumlah_semua=1" in out)

    print("\n=== KASUS 3: sandi salah ditolak ===")
    env = dict(os.environ)
    env.pop("SVC_KEY", None)
    env["UBBG_DB"] = os.path.join(d2, "ubbg.db")
    kode = f'''
import sys; sys.path.insert(0, {APP!r})
import app as A
c = A.app.test_client()
r = c.post("/login", data={{"user": "_svc", "sandi": "sandi-salah-sekali", "lanjut": ""}})
print("salah=" + str(r.status_code))
'''
    p = subprocess.run([sys.executable, "-c", kode], cwd=APP, env=env,
                       capture_output=True, text=True, timeout=60)
    cek("sandi salah ditolak", "salah=200" in p.stdout, p.stdout.strip())
    print(p.stderr.strip()[:200])

    # pulihkan
    if simpan is None:
        os.path.exists(kunci_asli) and os.remove(kunci_asli)
    else:
        open(kunci_asli, "w").write(simpan)
        os.chmod(kunci_asli, 0o600)
    for d in (d1, d2):
        shutil.rmtree(d, ignore_errors=True)

    print()
    gagal = [n for ok, n, _ in hasil if not ok]
    print(f"TOTAL {len(hasil)} cek | gagal {len(gagal)}")
    if gagal:
        print("GAGAL:", gagal)
    return 1 if gagal else 0


sys.exit(main())
