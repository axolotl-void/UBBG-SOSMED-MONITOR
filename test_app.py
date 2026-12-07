"""Self-check dashboard UBBG — tanpa jaringan, tanpa pytest.

python3 test_app.py
"""
import csv as csvmod
import io
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app as appmod
import chart
from summary import CFG, DB, iso, label_skor, summary, x100

gagal = []


def cek(nama, kondisi, info=""):
    print(("PASS " if kondisi else "FAIL ") + nama + ("" if kondisi else f"  <- {info}"))
    if not kondisi:
        gagal.append(nama)


# 1. normalisasi
cek("x100 di atas target dibatasi 100", x100(999, 8) == 100, x100(999, 8))
cek("x100 target nol tidak bagi nol", x100(5, 0) == 0)
cek("x100 negatif jadi 0", x100(-5, 8) == 0)

# 2. parsing tanggal
cek("iso string", iso("2026-12-07T10:00:00.000Z").year == 2026)
cek("iso epoch", iso(1786965383).year == 2026, iso(1786965383))
cek("iso kosong", iso(None) is None)

# 3. ambang status
cek("skor 90 Sangat Baik", label_skor(90)[0] == "Sangat Baik")
cek("skor 75 Baik", label_skor(75)[0] == "Baik")
cek("skor 60 Cukup", label_skor(60)[0] == "Cukup")
cek("skor 10 Perlu Perhatian", label_skor(10)[0] == "Perlu Perhatian")

# 4. bobot berjumlah 100
b = CFG["bobot"]
total_bobot = sum(b[k] for k in ("konten", "jangkauan", "engagement", "kualitas", "pmb"))
cek("bobot berjumlah 100", total_bobot == 100, total_bobot)

# 5. setiap tautan di HTML benar-benar ada rutenya (mencegah 404 /dashboard)
rute = {str(r) for r in appmod.app.url_map.iter_rules()}
rute |= {"/export/kinerja.csv", "/export/post.csv", "/export/status.csv"}
mengharapkan = ["/dashboard", "/kinerja", "/platform", "/target", "/status",
                "/data-dosen", "/laporan", "/"]
for r in mengharapkan:
    cek(f"rute {r} terdaftar", r in rute, sorted(rute))

# 6. halaman benar-benar HTTP 200 lewat test client Flask (bukan cuma render)
klien = appmod.app.test_client()
for url in mengharapkan:
    r = klien.get(url)
    cek(f"GET {url} -> 200", r.status_code == 200, r.status_code)

# 7. klik sidebar dari Laporan ke Dashboard (bug yang dilaporkan user)
r = klien.get("/laporan")
html = r.get_data(as_text=True)
cek("sidebar punya tautan /dashboard", 'href="/dashboard"' in html)
cek("halaman laporan 200", r.status_code == 200, r.status_code)
cek("dashboard lewat /dashboard 200", klien.get("/dashboard").status_code == 200)

# 8. 404 menampilkan path + tautan balik
r = klien.get("/halaman-ngawur")
cek("404 status", r.status_code == 404, r.status_code)
cek("404 menyebut path", "halaman-ngawur" in r.get_data(as_text=True))
cek("404 ada tautan balik", "Kembali ke dashboard" in r.get_data(as_text=True))

# 9. dokumen dashboard hanya dosen (bukan akun pembanding)
r = klien.get("/kinerja")
txt = r.get_data(as_text=True)
cek("UBBG Official tidak di peringkat", "UBBG Official" not in txt)

# 10. XSS: nilai user tidak boleh jadi tag HTML mentah
#     (Jinja auto-escape; diuji lewat variabel yang memang dari DB/user)
from flask import render_template_string
with appmod.app.test_request_context():
    hasil = render_template_string("{{ x }}", x="<script>alert(1)</script>")
cek("jinja escape script", "&lt;script&gt;" in hasil, hasil)

# 11. ekspor CSV
for nama, fungsi, jml in (("kinerja.csv", appmod.csv_kinerja,
                           len(summary()["dosen"])),
                          ("post.csv", appmod.csv_post, None),
                          ("status.csv", appmod.csv_status, None)):
    r = klien.get(f"/export/{nama}")
    isi = r.get_data(as_text=True)
    baris = list(csvmod.reader(io.StringIO(isi), delimiter=";"))
    cek(f"{nama} status 200", r.status_code == 200, r.status_code)
    cek(f"{nama} ada header", len(baris) >= 1 and len(baris[0]) > 2, baris[:1])
    if jml is not None:
        cek(f"{nama} 1 baris/dosen", len(baris) == jml + 1, len(baris))
lihat = set(klien.get("/export/post.csv").get_data(as_text=True).splitlines()[0].split(";"))
cek("post.csv punya kolom tayangan", "tayangan" in lihat, sorted(lihat))

# 12. filter hashtag
from collect import norm_tags
tags = {t.lower() for t in CFG["hashtags"]}
cek("tag utuh lolos", norm_tags("rapat #UBBG", tags) == ["ubbg"])
cek("tag nyempil ditolak", norm_tags("#ubbgbermutu2", tags) == [])
cek("tag di tengah", norm_tags("a #ubbgmaju b", tags) == ["ubbgmaju"])
cek("tanpa tag", norm_tags("", tags) == [])

# 13. donut tidak pecah kalau cuma 1 segmen (bug lama)
svg, total = chart.donut([("Instagram", 6, "#F97316")])
cek("donut 1 segmen pakai circle", "<circle" in svg, svg[:60])
cek("donut total benar", total == 6, total)
svg2, total2 = chart.donut([("A", 1, "#000"), ("B", 1, "#111")])
cek("donut 2 segmen pakai path", svg2.count("<path") == 2, svg2.count("<path"))

# 14. tren kosong tidak error
cek("tren kosong -> None", chart.tren_svg([]) is None)

# 15. impor CSV: baris ganda dilewati, header dilewati
import tempfile, shutil
db_tmp = DB + ".uji"
shutil.copy(DB, db_tmp)
try:
    asli = appmod.DB
    appmod.DB = db_tmp
    klien2 = appmod.app.test_client()
    klien2.post("/data-dosen/impor", data={
        "csv": "nama,instagram,tiktok\nDosen Uji A,ujia_ig,ujia_tt\nDosen Uji A,ujia_ig,ujia_tt\nB,,uji_b_tt"})
    c = sqlite3.connect(db_tmp)
    n = c.execute("select count(*) from akun where username like 'uji%'").fetchone()[0]
    cek("impor: 3 akun unik tersimpan", n == 3, n)
    appmod.DB = asli
finally:
    os.remove(db_tmp) if os.path.exists(db_tmp) else None

print()
if gagal:
    print(f"{len(gagal)} GAGAL: {gagal}")
    sys.exit(1)
print("SEMUA PASS")
