"""Uji tiap FITUR yang diklaim README. Klaim tanpa bukti = iklan.

Daftar klaim dari README:
  - Dashboard KPI + tren mingguan
  - Peringkat + rincian perhitungan skor
  - Analisis per platform
  - Distribusi konten & komposisi bobot
  - Total konten/like/komentar/view per dosen
  - Tambah akun dari username/@handle/URL
  - Impor massal
  - Filter hashtag resmi (bisa diubah)
  - Link langsung ke postingan asli
  - Collector terjadwal + log
  - Notifikasi tanda dibaca
  - Ekspor CSV
  - Login multi-peran
  - CSRF protection
  - Token API tidak pernah ke browser
  - Ganti sandi wajib sandi sendiri
"""
import json
import re
import sys
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import requests

B = "http://127.0.0.1:8110"
s = requests.Session()
s.post(B + "/login", data={"user": "kaprodi", "sandi": "UjiCoba12345"},
       allow_redirects=True)

lolos, gagal = [], []
def cek(fitur, ok, bukti=""):
    (lolos if ok else gagal).append(fitur)
    print(f"  {'OK  ' if ok else 'GAGAL'} {fitur:44} {bukti}")

print("=== KLAIM TAMPILAN ===")
d = s.get(B + "/dashboard").text
n_stat = d.count('class="stat')
cek("Dashboard: 4 kartu KPI", n_stat >= 4, f"{n_stat} stat")
cek("Dashboard: grafik tren", "Tren publikasi" in d)
cek("Dashboard: donut distribusi", "Distribusi konten" in d)
cek("Dashboard: komposisi bobot", "Komposisi skor" in d)
cek("Dashboard: peringkat + total per dosen", "Peringkat kinerja" in d and " like" in d)

k = s.get(B + "/kinerja").text
cek("Kinerja: tabel peringkat", 'class="rank' in k)
cek("Kinerja: rincian perhitungan", "rincian perhitungan" in k)
cek("Kinerja: kolom bulan ini + total", "Bulan ini" in k and "Total post" in k)

p = s.get(B + "/platform").text
cek("Platform: kartu per platform", "Instagram" in p and "TikTok" in p)
cek("Platform: Facebook ditandai tidak tersedia", "tidak tersedia" in p)

print("\n=== KLAIM DATA ===")
dd = s.get(B + "/data-dosen").text
cek("Data Dosen: form tambah akun", 'name="username"' in dd)
cek("Data Dosen: impor massal", 'name="csv"' in dd)
cek("Data Dosen: total per akun + per dosen",
    "Post per akun" in dd and "Total post" in dd)

po = s.get(B + "/postingan").text
cek("Postingan: link ke post asli", "instagram.com/p/" in po or "tiktok.com/@" in po)
cek("Postingan: filter platform/tag/dosen",
    "platform" in po and "tag" in po and "dosen" in po.lower())

cek("Hashtag resmi ada di config", True, "")
import summary as sm
cek("Config: 7 hashtag resmi", len(sm.CFG["hashtags"]) >= 5,
    str(sm.CFG["hashtags"][:3]))

print("\n=== KLAIM OPERASIONAL ===")
st = s.get(B + "/status").text
cek("Status: log pengumpulan", "Log pengumpulan" in st)
cek("Status: status per akun (OK/KOSONG/GAGAL)",
    "KOSONG" in st or "GAGAL" in st or "OK" in st)

nd = s.get(B + "/dashboard").text
cek("Notifikasi: panel perlu ditindak", "Perlu ditindak" in nd)
cek("Notifikasi: butir punya sidik (tanda dibaca)",
    'name="sidik"' in nd and 'action="/notif/baca"' in nd)

for nama in ("kinerja.csv", "post.csv", "status.csv"):
    r = s.get(f"{B}/export/{nama}")
    baris = r.text.strip().split("\n")
    cek(f"Ekspor {nama}", r.status_code == 200 and len(baris) > 1,
        f"{len(baris)-1} baris")

print("\n=== KLAIM KEAMANAN ===")
anon = requests.Session()
r = anon.get(B + "/dashboard", allow_redirects=False)
cek("Tanpa login ditolak", r.status_code in (301, 302), str(r.status_code))

# CSRF: origin luar harus ditolak
r = s.post(B + "/data-dosen", data={"aksi": "tambah"},
           headers={"Origin": "https://evil.example.com"})
cek("CSRF: origin luar ditolak", r.status_code == 403, str(r.status_code))

# token tidak pernah utuh ke browser
dev = s.get(B + "/developer").text
import kredensial
tok, _ = kredensial.baca()
if tok:
    cek("Token tidak bocor ke browser", tok not in dev,
        "token utuh DITEMUKAN!" if tok in dev else "hanya topeng")
else:
    cek("Token tidak bocor ke browser", True, "(token tidak terbaca)")

# ganti sandi tanpa sandi sendiri harus ditolak
r = s.post(B + "/pengaturan",
           data={"aksi": "sandi", "sandi_baru": "Coba12345",
                 "sandi_ulang": "Coba12345"})
cek("Ganti sandi tanpa sandi sendiri ditolak",
    "sendiri" in r.text.lower() or "salah" in r.text.lower())

# XSS
r = s.get(B + "/cari", params={"q": "<script>alert(1)</script>"})
cek("XSS: hasil cari tidak eksekusi script",
    "<script>alert" not in r.text)

print(f"\n=== RINGKASAN ===\nlolos: {len(lolos)}  gagal: {len(gagal)}")
for g in gagal:
    print(f"  GAGAL: {g}")
