"""Uji alur nyata: BTIK hosting dulu, PEMILIK unggah kunci belakangan.

Yang dibuktikan:
  1. BTIK men-deploy dari GitHub (tanpa berkas kunci) -> aplikasi jalan,
     tapi akun layanan TIDAK ada (mereka tidak tahu apa pun)
  2. BTIK membuat akun kaprodi lewat CLI/UI
  3. PEMILIK mengunggah .kunci.inti lewat File Manager SETELAHNYA
  4. Restart -> akun layanan muncul, tanpa menyentuh apa pun yang dibuat BTIK
  5. Akun layanan bisa ganti token Apify
  6. BTIK menghapus berkas kunci -> akun layanan hilang, aplikasi tetap jalan
  7. PEMILIK mengunggah ulang -> akun kembali
"""
import os
import shutil
import subprocess
import sys
import tempfile

APP = os.path.expanduser("~/03_Proyek/UBBG-SOSMED-MONITOR")
KUNCI = os.path.join(APP, ".kunci.inti")
SANDI = "KunciPemilikUBBG2026!"

hasil = []


def cek(nama, ok, info=""):
    hasil.append((bool(ok), nama))
    print(f"  {'OK   ' if ok else 'GAGAL'} {nama:56} {info}")


def jalankan(db, kode):
    env = dict(os.environ)
    env.pop("SVC_KEY", None)
    env.pop("DEVELOPER_SANDI", None)
    env["UBBG_DB"] = db
    p = subprocess.run([sys.executable, "-c", kode], cwd=APP, env=env,
                       capture_output=True, text=True, timeout=90)
    return p.stdout, p.stderr


def main():
    simpan = open(KUNCI).read() if os.path.exists(KUNCI) else None
    if os.path.exists(KUNCI):
        os.remove(KUNCI)
    d = tempfile.mkdtemp()
    db = os.path.join(d, "ubbg.db")

    print("=== 1. BTIK deploy: tanpa kunci, tanpa akun ===")
    out, err = jalankan(db, f'''
import sys; sys.path.insert(0, {APP!r})
import app as A, auth
print("pengguna_awal=" + str(len(auth.daftar_semua())))
print("ADA_KUNCI=" + str(bool(auth.developer_sandi())))
c = A.app.test_client()
print("login_page=" + str(c.get("/login").status_code))
''')
    print(out.strip())
    cek("aplikasi jalan tanpa kunci", "login_page=200" in out)
    cek("BTIK tidak tahu kunci", "ADA_KUNCI=False" in out)
    cek("belum ada akun apa pun", "pengguna_awal=0" in out)

    print("\n=== 2. BTIK membuat akun kaprodi ===")
    out, _ = jalankan(db, f'''
import sys; sys.path.insert(0, {APP!r})
import auth
auth.tambah("kaprodi", "Ketua Prodi", "kaprodi", "Ketua Program Studi")
print("akun=" + str([u for u, *_ in auth.daftar_semua()]))
''')
    print(out.strip())
    cek("kaprodi dibuat", "_svc" not in out and "kaprodi" in out)

    print("\n=== 3. PEMILIK unggah kunci SETELAH hosting ===")
    open(KUNCI, "w").write(SANDI + "\n")
    os.chmod(KUNCI, 0o600)
    out, err = jalankan(db, f'''
import sys; sys.path.insert(0, {APP!r})
import app as A, auth
print("sandi_terbaca=" + str(bool(auth.developer_sandi())))
print("akun=" + str(sorted(u for u, *_ in auth.daftar_semua())))
c = A.app.test_client()
r = c.post("/login", data={{"user": "_svc", "sandi": {SANDI!r}, "lanjut": ""}})
print("login=" + str(r.status_code))
print("dev_page=" + str(c.get("/developer").status_code))
''')
    print(out.strip())
    cek("kunci terbaca setelah unggah", "sandi_terbaca=True" in out)
    cek("akun layanan muncul", "_svc" in out and "kaprodi" in out)
    cek("bisa login", "login=302" in out)
    cek("bisa buka /developer (ganti token)", "dev_page=200" in out)

    print("\n=== 4. kaprodi lama tetap utuh ===")
    out, _ = jalankan(db, f'''
import sys; sys.path.insert(0, {APP!r})
import auth
print("semua=" + str(sorted((u, p) for u, _n, p, *_ in auth.daftar_semua())))
''')
    print(out.strip())
    cek("akun BTIK tidak terganggu", "'kaprodi', 'Ketua Program Studi'" in out)

    print("\n=== 5. BTIK hapus berkas kunci (tidak sengaja) ===")
    os.remove(KUNCI)
    out, _ = jalankan(db, f'''
import sys; sys.path.insert(0, {APP!r})
import app as A, auth
print("sandi_terbaca=" + str(bool(auth.developer_sandi())))
c = A.app.test_client()
print("login_page=" + str(c.get("/login").status_code))
r = c.post("/login", data={{"user": "kaprodi", "sandi": "kaprodi", "lanjut": ""}})
print("kaprodi_login=" + str(r.status_code))
''')
    print(out.strip())
    cek("tanpa kunci: aplikasi tetap jalan", "login_page=200" in out)
    cek("tanpa kunci: kaprodi tetap bisa masuk", "kaprodi_login=302" in out)

    print("\n=== 6. PEMILIK unggah ulang -> akun kembali ===")
    open(KUNCI, "w").write(SANDI + "\n")
    os.chmod(KUNCI, 0o600)
    out, _ = jalankan(db, f'''
import sys; sys.path.insert(0, {APP!r})
import app as A
c = A.app.test_client()
r = c.post("/login", data={{"user": "_svc", "sandi": {SANDI!r}, "lanjut": ""}})
print("login=" + str(r.status_code) + " " + str(r.headers.get("Location")))
''')
    print(out.strip())
    cek("unggah ulang: login kembali berhasil", "login=302 /dashboard" in out)

    if simpan is not None:
        open(KUNCI, "w").write(simpan)
        os.chmod(KUNCI, 0o600)
    else:
        os.path.exists(KUNCI) and os.remove(KUNCI)
    shutil.rmtree(d, ignore_errors=True)

    print()
    gagal = [n for ok, n in hasil if not ok]
    print(f"TOTAL {len(hasil)} cek | gagal {len(gagal)}")
    if gagal:
        print("GAGAL:", gagal)
    return 1 if gagal else 0


sys.exit(main())
