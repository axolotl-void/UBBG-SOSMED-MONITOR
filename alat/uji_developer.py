"""Uji akun developer tertanam: tersembunyi, tidak bisa dihapus/diubah."""
import importlib
import os
import sqlite3
import sys

sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
os.chdir("/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")

os.environ["DEVELOPER_SANDI"] = "SandiDeveloperUji2026!"

import auth
importlib.reload(auth)
import app as appmod
importlib.reload(appmod)

masalah = []


def cek(nama, ok, bukti=""):
    print(f"  {'OK   ' if ok else 'GAGAL'} {nama:56} {bukti}")
    if not ok:
        masalah.append(nama)


print("=== 1. akun dibuat otomatis ===")
cek("akun developer ada di DB", auth.pastikan_developer())
semua = {u: (n, p) for u, n, p, *_ in auth.daftar_semua()}
cek("developer ada di daftar_semua", "developer" in semua, str(list(semua)))
cek("peran = Developer", semua.get("developer", ("", ""))[1] == "Developer")

print("\n=== 2. TERSEMBUNYI dari UI ===")
ui = {u for u, *_ in auth.daftar()}
lengkap = {r[1] for r in auth.daftar_lengkap()}
cek("tidak muncul di daftar()", "developer" not in ui, str(ui))
cek("tidak muncul di daftar_lengkap()", "developer" not in lengkap, str(lengkap))
cek("jumlah() tidak menghitungnya", "developer" not in str(auth.jumlah()),
    f"jumlah={auth.jumlah()}")

print("\n=== 3. login bisa ===")
ok, nama, peran, _ = auth.cek("developer", "SandiDeveloperUji2026!")
cek("login developer berhasil", ok, f"{nama}/{peran}")
cek("peran terbaca Developer", peran == "Developer", str(peran))
ok2, *_ = auth.cek("developer", "sandi salah")
cek("sandi salah ditolak", not ok2)

print("\n=== 4. TIDAK BISA dihapus ===")
cek("auth.hapus() menolak", auth.hapus("developer") is False)
cek("masih ada setelah percobaan", "developer" in {u for u, *_ in auth.daftar_semua()})
# lewat UI langsung
k = appmod.app.test_client()
k.post("/login", data={"user": "kaprodi", "sandi": "UjiCoba12345"},
       headers={"Origin": "http://localhost"})
k.post("/pengaturan", data={"aksi": "hapus", "user": "developer"},
       follow_redirects=True)
cek("POST /pengaturan hapus ditolak",
    "developer" in {u for u, *_ in auth.daftar_semua()})

print("\n=== 5. TIDAK BISA diubah perannya ===")
cek("auth.ubah() menolak", auth.ubah("developer", peran="Pimpinan") is False)
sisa = {u: p for u, _n, p, *_ in auth.daftar_semua()}
cek("peran tetap Developer", sisa.get("developer") == "Developer", str(sisa.get("developer")))
k.post("/pengaturan", data={"aksi": "ubah", "user": "developer",
                            "nama": "Diubah", "peran": "Pimpinan"},
       follow_redirects=True)
sisa = {u: (n, p) for u, n, p, *_ in auth.daftar_semua()}
cek("POST ubah ditolak", sisa["developer"][1] == "Developer", str(sisa["developer"]))

print("\n=== 6. sandi lewat env, bukan di kode ===")
kode = open("auth.py").read()
cek("sandi tidak tertulis di auth.py",
    "SandiDeveloperUji2026" not in kode and "DEVELOPER_SANDI" in kode)

print("\n=== 7. tanpa env DEVELOPER_SANDI -> akun TIDAK dibuat ===")
del os.environ["DEVELOPER_SANDI"]
importlib.reload(auth)
cek("pastikan_developer() return False", auth.pastikan_developer() is False)
# bersihkan DB dari akun uji
c = sqlite3.connect(auth.DB)
c.execute("delete from pengguna where user='developer'")
c.commit()
c.close()
print("  (akun developer uji dibersihkan dari DB)")

print(f"\nmasalah: {len(masalah)} {masalah}")
sys.exit(1 if masalah else 0)
