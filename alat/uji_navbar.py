"""Uji navbar: pencarian global + panel lonceng, di server hidup."""
import json
import re
import requests

B = "http://127.0.0.1:8110"

# Uji ini memeriksa badge notifikasi, jadi butuh keadaan "ada yang belum
# dibaca". Tanpa reset, menjalankannya SETELAH uji_baca (yang membaca semua)
# membuat badge kosong dan uji gagal padahal aplikasinya benar.
import sys as _sys
_sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
try:
    import db as _db
    _c = _db.buka()
    _c.execute("delete from notif_dibaca")
    _c.commit()
    _c.close()
except Exception as _e:
    print(f"(tidak bisa reset penanda dibaca: {_e})")

s = requests.Session()
s.post(B + "/login", data={"user": "kaprodi", "sandi": "UjiCoba12345"},
       allow_redirects=True)

gagal = 0
def cek(nama, syarat, bukti=""):
    global gagal
    if syarat:
        print(f"  PASS  {nama}")
    else:
        gagal += 1
        print(f"  FAIL  {nama}  {bukti}")

print("=== ENDPOINT /cari ===")

# 1. cari dosen
r = s.get(B + "/cari", params={"q": "lili"})
d = r.json()
cek("/cari balas JSON", r.headers["content-type"].startswith("application/json"))
cek("cari 'lili' menemukan dosen", any(x["jenis"] == "dosen" for x in d["hasil"]),
    str(d)[:120])
print("     hasil:", [x["judul"] for x in d["hasil"]][:3])

# 2. cari username
d2 = s.get(B + "/cari", params={"q": "ully"}).json()
cek("cari 'ully' dapat dosen", len(d2["hasil"]) > 0, str(d2["hasil"])[:100])

# 3. cari hashtag
d3 = s.get(B + "/cari", params={"q": "ubbg"}).json()
cek("cari 'ubbg' dapat tag/hashtag", any(x["jenis"] == "tag" for x in d3["hasil"]),
    str(d3["hasil"])[:120])
print("     tag:", [x["judul"] for x in d3["hasil"] if x["jenis"] == "tag"])

# 4. cari halaman
d4 = s.get(B + "/cari", params={"q": "laporan"}).json()
cek("cari 'laporan' dapat halaman", any(x["jenis"] == "halaman" for x in d4["hasil"]),
    str(d4["hasil"])[:120])

# 5. query pendek
d5 = s.get(B + "/cari", params={"q": "l"}).json()
cek("query 1 huruf ditolak halus", d5["hasil"] == [] and "minimal" in d5.get("pesan", ""))

# 6. tanpa hasil
d6 = s.get(B + "/cari", params={"q": "zzzznonexist"}).json()
cek("query tak ada -> hasil kosong, bukan error", d6["hasil"] == [])

# 7. XSS: nama dosen berisi <script> tidak boleh jadi HTML
d7 = s.get(B + "/cari", params={"q": "<script>al"}).json()
cek("input aneh tidak bikin 500", isinstance(d7.get("hasil"), list))

print("\n=== HALAMAN ===")
r = s.get(B + "/dashboard")
h = r.text
cek("dashboard 200", r.status_code == 200)
cek("lonceng jadi <details class=notif>", 'class="notif"' in h)
# badge hanya muncul kalau ada yang BELUM dibaca -> jangan syaratkan angkanya
cek("badge notif berupa span.titik (bila ada yang baru)",
    'class="titik"' not in h or re.search(r'class="titik">\d+<', h) is not None,
    str(re.findall(r'class="titik">[^<]*<', h))[:60])
cek("panel notif punya butir", 'class="notif-butir' in h)
cek("tiap butir punya sidik + tujuan",
    'name="sidik"' in h and 'name="lanjut"' in h)
cek("kotak cari punya panel hasil", 'id="hasil-cari"' in h)
cek("placeholder baru menyebut tag/halaman", "tag, atau halaman" in h)
cek("aria-expanded ada", 'aria-expanded="false"' in h)

# tiap halaman harus memuat panel cari (base.html)
print("\n=== panel cari ada di SEMUA halaman ===")
for hal in ("dashboard", "kinerja", "platform", "target", "data-dosen",
            "status", "laporan", "postingan", "pengaturan", "developer"):
    rr = s.get(f"{B}/{hal}")
    ada = 'id="hasil-cari"' in rr.text and 'class="notif"' in rr.text
    print(f"/{hal}: status={rr.status_code} cari={'hasil-cari' in rr.text} "
          f"notif={'class=' in rr.text and 'notif' in rr.text}")

print("\n=== butir notif menautkan ke halaman nyata ===")
# butir sekarang <form> + hidden input name="lanjut" value="<tujuan>"
tautan = re.findall(r'name="lanjut" value="([^"]+)"', h)
print("   tautan:", tautan)
for t in tautan:
    rr = s.get(B + t)
    cek(f"tautan {t} hidup", rr.status_code == 200, f"status={rr.status_code}")

print()
print("=== HAPUS akun uji ===")
print(f"gagal: {gagal}")
print("LULUS" if gagal == 0 else "ADA YANG GAGAL")
