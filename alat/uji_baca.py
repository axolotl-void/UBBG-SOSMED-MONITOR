"""Uji: klik notif -> badge turun, butir meredup, masalah baru muncul lagi."""
import re
import sys
import requests

B = "http://127.0.0.1:8110"

# uji ini mengubah status "dibaca", jadi harus mulai dari keadaan bersih
# supaya bisa dijalankan berkali-kali (dulu gagal pada run kedua).
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import db as _db
_c = _db.buka()
_c.execute("delete from notif_dibaca")
_c.commit()
_c.close()

s = requests.Session()
s.post(B + "/login", data={"user": "kaprodi", "sandi": "UjiCoba12345"},
       allow_redirects=True)

gagal = 0
def cek(nama, ok, bukti=""):
    global gagal
    print(("  PASS  " if ok else "  FAIL  ") + nama + ("" if ok else f"  {bukti}"))
    if not ok: gagal += 1

def badge(html):
    m = re.search(r'class="titik">(\d+)<', html)
    return int(m.group(1)) if m else 0

def butir(html):
    return re.findall(r'name="sidik" value="([^"]+)".*?name="lanjut" value="([^"]+)"',
                      html, re.S)

h = s.get(B + "/dashboard").text
b0 = badge(h)
n0 = len(butir(h))
print(f"=== AWAL ===\n  badge={b0}  butir={n0}")
cek("badge sama dengan jumlah butir", b0 == n0, f"{b0} vs {n0}")

# --- klik butir pertama ---
sid, tujuan = butir(h)[0]
print(f"\n=== KLIK BUTIR 1 ===\n  sidik={sid} tujuan={tujuan}")
r = s.post(B + "/notif/baca", data={"sidik": sid, "lanjut": tujuan},
           allow_redirects=True)
cek("diarahkan ke tujuan", r.url.endswith(tujuan) or tujuan.replace("#","") in r.url,
    r.url)
cek("halaman tujuan 200", r.status_code == 200, str(r.status_code))

h2 = s.get(B + "/dashboard").text
b1 = badge(h2)
print(f"  badge sekarang={b1}")
cek("badge turun 1", b1 == b0 - 1, f"{b0} -> {b1}")
cek("butir tetap ada (masalah belum beres)", len(butir(h2)) == n0,
    f"{len(butir(h2))} vs {n0}")
cek("butir ditandai sudah dibaca", 'notif-butir sudah' in h2)

# --- klik lagi butir yang sama: badge tidak turun lagi ---
r = s.post(B + "/notif/baca", data={"sidik": sid, "lanjut": tujuan})
h3 = s.get(B + "/dashboard").text
cek("klik ulang tidak menurunkan badge lagi", badge(h3) == b1, f"{badge(h3)}")

# --- baca semua, badge harus 0 ---
for sd, tj in butir(h3):
    s.post(B + "/notif/baca", data={"sidik": sd, "lanjut": tj})
h4 = s.get(B + "/dashboard").text
cek("semua dibaca -> badge hilang", badge(h4) == 0, f"badge={badge(h4)}")
# .titik juga dipakai legenda chart, jadi cari badge lonceng saja
cek("lonceng tidak menampilkan angka", badge(h4) == 0 and '<span class="titik">' not in h4,
    "masih ada badge angka")

# --- masalah BARU harus muncul lagi ---
print("\n=== MASALAH BARU (sidik beda) MUNCUL LAGI ===")
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import notif as N
import app as A
s2 = N.sidik({"jenis": "tag", "teks": "12 post tanpa hashtag resmi",
              "detail": "belum masuk hitungan skor"})
s1 = N.sidik({"jenis": "tag", "teks": "11 post tanpa hashtag resmi",
              "detail": "belum masuk hitungan skor"})
cek("angka berubah -> sidik berubah", s1 != s2, f"{s1} == {s2}")
cek("sidik stabil untuk isi sama",
    N.sidik({"jenis": "tag", "teks": "11 post", "detail": "x"}) ==
    N.sidik({"jenis": "tag", "teks": "11 post", "detail": "x"}))

# --- per pengguna: user lain tetap melihat badge penuh ---
print("\n=== PER PENGGUNA ===")
db_dibaca = N.dibaca(A.DB, "kaprodi")
cek("kaprodi punya catatan dibaca", len(db_dibaca) > 0, str(len(db_dibaca)))
cek("pengguna lain tidak ikut", len(N.dibaca(A.DB, "penguji")) == 0,
    str(len(N.dibaca(A.DB, "penguji"))))

print(f"\ngagal: {gagal}")
print("LULUS" if gagal == 0 else "ADA YANG GAGAL")
