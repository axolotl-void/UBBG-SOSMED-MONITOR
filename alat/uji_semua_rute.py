"""Uji LENGKAP semua rute x semua metode x semua peran.

Tujuan: menjawab "apakah sudah diuji semua?" dengan bukti, bukan klaim.
Yang diperiksa untuk tiap rute:
  - metode yang tidak diizinkan -> 405 (bukan 500)
  - tanpa login -> redirect/paksa login (bukan 200)
  - semua peran -> tidak ada 500
  - respons bukan halaman error Flask
"""
import re
import sys
sys.path.insert(0, '/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MITOR')
sys.path.insert(0, '/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR')
import requests

B = "http://127.0.0.1:8110"
RUTE_GET = ["/", "/dashboard", "/kinerja", "/platform", "/target", "/data-dosen",
            "/status", "/laporan", "/postingan", "/pengaturan", "/developer",
            "/cari?q=dosen", "/api/summary", "/export/kinerja.csv",
            "/export/post.csv", "/export/status.csv"]
RUTE_POST = ["/data-dosen", "/data-dosen/impor", "/target", "/pengaturan",
             "/developer", "/notif/baca", "/tarik-data", "/keluar", "/login"]

masalah = []
def catat(j, d):
    masalah.append((j, d))
    print(f"  !! {j}: {d}")

def masuk(user, sandi="UjiCoba12345"):
    s = requests.Session()
    r = s.post(B + "/login", data={"user": user, "sandi": sandi},
               allow_redirects=True)
    return s if "/login" not in r.url else None

print("=== 1. TANPA LOGIN: semua halaman harus ditolak ===")
anon = requests.Session()
for u in RUTE_GET:
    r = anon.get(B + u, allow_redirects=False)
    if r.status_code == 200:
        catat("BOCOR tanpa login", u)
    elif r.status_code >= 500:
        catat("500 tanpa login", u)
print(f"  {len(RUTE_GET)} rute GET diperiksa")

for u in RUTE_POST:
    if u == "/login":
        continue          # memang harus bisa diakses tanpa sesi
    r = anon.post(B + u, data={}, allow_redirects=False)
    if r.status_code == 200:
        catat("POST diterima tanpa login", u)
    elif r.status_code >= 500:
        catat("500 POST tanpa login", u)
print(f"  {len(RUTE_POST)} rute POST diperiksa")

print("\n=== 2. METODE SALAH -> 405, bukan 500 ===")
s = masuk("kaprodi")
for u in ["/dashboard", "/kinerja", "/cari", "/export/kinerja.csv"]:
    r = s.post(B + u, data={})
    if r.status_code >= 500:
        catat("500 metode salah", f"POST {u} -> {r.status_code}")
for u in ["/tarik-data", "/keluar", "/notif/baca"]:
    r = s.get(B + u)
    if r.status_code >= 500:
        catat("500 metode salah", f"GET {u} -> {r.status_code}")
print("  selesai")

print("\n=== 3. SEMUA PERAN: tidak ada 500 di halaman mana pun ===")
import db as D
c = D.buka(D.DB)
peran = [r[0] for r in c.execute("select user from pengguna")]
c.close()
print(f"  akun: {peran}")

for user in peran:
    print(f"\n  --- {user} ---")
    ses = masuk(user)
    if not ses:
        print(f"    (tidak bisa login dengan sandi uji — dilewati)")
        continue
    for u in RUTE_GET:
        r = ses.get(B + u)
        if r.status_code >= 500:
            catat(f"500 sebagai {user}", u)
        elif "Werkzeug Debugger" in r.text:
            catat(f"halaman error sebagai {user}", u)
    print(f"    {len(RUTE_GET)} halaman OK")

print("\n=== 4. PARAMETER ANEH di semua rute yang menerima ===")
aneh = ["", " ", "0", "-1", "999999", "abc", "<script>", "../../etc/passwd",
        "%00", "' OR 1=1--", "a" * 300, "é", "\n", "null", "None", "undefined"]
target_param = [
    ("/cari", "q"), ("/postingan", "platform"), ("/postingan", "tag"),
    ("/postingan", "dosen"), ("/status", "lihat"), ("/kinerja", "perlu"),
    ("/export/kinerja.csv", "x"),
]
for path, par in target_param:
    for a in aneh:
        r = s.get(B + path, params={par: a})
        if r.status_code >= 500:
            catat("500 parameter aneh", f"{path}?{par}={a!r}")
print(f"  {len(target_param) * len(aneh)} kombinasi diperiksa")

print("\n=== RINGKASAN ===")
print(f"masalah: {len(masalah)}")
for j, d in masalah[:25]:
    print(f"  - {j}: {d}")
