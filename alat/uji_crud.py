"""Uji alur CRUD nyata: tambah, ubah, hapus akun + validasi bobot target."""
import re
import sys
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import requests

B = "http://127.0.0.1:8110"
s = requests.Session()
s.post(B + "/login", data={"user": "kaprodi", "sandi": "UjiCoba12345"},
       allow_redirects=True)

masalah = []
def cek(nama, ok, bukti=""):
    print(("  PASS  " if ok else "  FAIL  ") + nama + ("" if ok else f"  {bukti}"))
    if not ok:
        masalah.append(nama)

print("=== 1. TAMBAH AKUN (username URL) ===")
r = s.post(B + "/data-dosen",
           data={"aksi": "tambah", "nama": "Uji CRUD", "platform": "instagram",
                 "username": "https://instagram.com/ujicrud_test/"})
print(f"  status {r.status_code}, url {r.url}")
import db as D
c = D.buka(D.DB)
row = c.execute("select id, nama, username from akun where nama='Uji CRUD'").fetchone()
cek("akun tersimpan", row is not None)
aid = None
if row:
    print(f"  tersimpan: {row}")
    cek("username dinormalkan (tanpa URL)", row[2] == "ujicrud_test", row[2])
    aid = row[0]

print("\n=== 2. TAMBAH DUPLIKAT (harus ditolak, tidak dobel) ===")
r = s.post(B + "/data-dosen",
           data={"aksi": "tambah", "nama": "Uji CRUD", "platform": "instagram",
                 "username": "ujicrud_test"})
n = c.execute("select count(*) from akun where username='ujicrud_test'").fetchone()[0]
cek("tidak dobel", n == 1, f"{n} baris")

print("\n=== 3. HAPUS AKUN ===")
if aid is None:
    print("  dilewati: akun uji tidak tersimpan")
if aid is not None:
    r = s.post(B + "/data-dosen", data={"aksi": "hapus", "id": aid})
    sisa = c.execute("select count(*) from akun where id=?", (aid,)).fetchone()[0]
    cek("akun terhapus", sisa == 0, f"sisa {sisa}")
    # pastikan post-nya ikut terhapus (tidak ada post yatim)
    yatim = c.execute("select count(*) from post p where not exists "
                      "(select 1 from akun a where a.id=p.akun_id)").fetchone()[0]
    cek("tidak ada post yatim", yatim == 0, f"{yatim} post")

print("\n=== 4. BOBOT TARGET: total != 100 harus ditolak ===")
r = s.post(B + "/target", data={"konten": "50", "jangkauan": "50", "engagement": "50",
                                "kualitas": "10", "pmb": "10"}, allow_redirects=True)
teks = r.text
cek("total 170 ditolak", "100" in teks and ("harus 100" in teks or "jumlah" in teks.lower()),
    teks[:200] if "harus" not in teks else "")
import json
cfg = json.load(open("/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR/config.json"))
# 'bobot' berisi kunci 'versi' (string) -> hanya jumlahkan angka
total = sum(v for k, v in cfg["bobot"].items() if isinstance(v, (int, float)))
cek("config.json tidak berubah", total == 100, f"total={total}")
print(f"  bobot sekarang: {cfg['bobot']}")

print("\n=== 5. TARGET: nilai negatif/aneh ===")
r = s.post(B + "/target", data={"konten": "-10", "jangkauan": "abc",
                                "engagement": "999", "kualitas": "1", "pmb": "1"},
           allow_redirects=True)
cfg2 = json.load(open("/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR/config.json"))
tot2 = sum(v for k, v in cfg2["bobot"].items() if isinstance(v, (int, float)))
cek("config tetap valid", tot2 == 100, str(cfg2["bobot"]))
cek("tidak crash", r.status_code in (200, 302), str(r.status_code))

print("\n=== 6. POSTINGAN: filter kombinasi ===")
kombi = [
    "/postingan?platform=tiktok&tag=tidak",
    "/postingan?platform=instagram&tag=ya",
    "/postingan?platform=ngawur",
    "/postingan?tag=ngawur",
    "/postingan?dosen=Tidak%20Ada",
]
for u in kombi:
    r = s.get(B + u)
    kosong = "belum ada" in r.text.lower() or "tidak ada" in r.text.lower()
    print(f"  {u:48} {r.status_code} kosong={kosong}")
    cek(f"{u} tidak 500", r.status_code == 200)

print("\n=== 7. TANDAI BENAR (verifikasi akun) ===")
c.execute("insert into akun(nama, platform, username, terverifikasi) "
          "values('Uji Verif','tiktok','uijverif',0)")
c.commit()
vid = c.execute("select id from akun where username='uijverif'").fetchone()[0]
r = s.post(B + "/data-dosen", data={"aksi": "verif", "username": "uijverif", "platform": "tiktok"})
v = c.execute("select terverifikasi from akun where id=?", (vid,)).fetchone()
cek("akun terverifikasi", v and v[0] == 1, str(v))
c.execute("delete from akun where id=?", (vid,))
c.commit()

# Tarik data memanggil Apify (bisa >4 menit karena timeout jaringan), jadi
# hanya dijalankan kalau diminta: UJI_TARIK=1 python3 alat/uji_crud.py
import os as _os
if _os.environ.get("UJI_TARIK") == "1":
    print("\n=== 8. TARIK DATA tanpa token (bisa lambat: memanggil API) ===")
    r = s.post(B + "/tarik-data", allow_redirects=True)
    cek("tarik tidak 500", r.status_code == 200, str(r.status_code))
else:
    print("\n=== 8. TARIK DATA: dilewati (set UJI_TARIK=1 untuk ikut) ===")

c.close()
print(f"\nmasalah: {len(masalah)}")
for m in masalah:
    print(f"  - {m}")
