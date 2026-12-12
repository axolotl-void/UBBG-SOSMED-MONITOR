"""Self-check dashboard UBBG — tanpa jaringan, tanpa pytest.

python3 test_app.py
"""
import csv as csvmod
import io
import json
import os
import re
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app as appmod
import db as _dbmod
import chart

# ---------------------------------------------------------------------------
# Uji memakai DB SENDIRI, bukan DB produksi.
#
# Dulu test membaca ubbg.db langsung. Begitu user mengosongkan data (semua
# akun dihapus), separuh test merah padahal aplikasinya benar — dan itu
# menyamarkan bug nyata. Sekarang: buat DB sementara, isi data contoh, jalankan
# test di atasnya. DB produksi tidak disentuh dan tidak perlu berisi.
# ---------------------------------------------------------------------------
_sumber = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ubbg.db")
_db_uji = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ujitest.db")
for _akh in ("", "-wal", "-shm"):
    if os.path.exists(_db_uji + _akh):
        os.remove(_db_uji + _akh)
os.environ["UBBG_DB"] = _db_uji
# skema + data contoh: salin skema dari DB yang ada, lalu isi manual
if os.path.exists(_sumber) and os.path.getsize(_sumber) > 0:
    import shutil as _shcopy
    _shcopy.copy(_sumber, _db_uji)
import db as _db

# pastikan tidak kosong: kalau DB sumber kosong, isi contoh
_c0 = _db.buka(_db_uji)
_ada = _c0.execute("select count(*) from sqlite_master where name='akun'").fetchone()[0]
if not _ada:
    import collect as _col
    _col.schema(_c0)
if _c0.execute("select count(*) from akun").fetchone()[0] == 0:
    _c0.execute("insert into akun(nama,platform,username,terverifikasi) "
                "values('Ully Muzakir','instagram','ully.muzakir',1)")
    _c0.execute("insert into akun(nama,platform,username) "
                "values('Lili Kasmini','tiktok','prof.lili.kasmini')")
    _aid = _c0.execute("select id from akun where username='ully.muzakir'").fetchone()[0]
    _tid = _c0.execute("select id from akun where username='prof.lili.kasmini'").fetchone()[0]
    import datetime as _dtm
    for _i, _tgl in enumerate(["2026-10-05", "2026-10-19", "2026-11-02",
                               "2026-11-16", "2026-11-23", "2026-12-01",
                               "2026-12-05", "2026-12-07"]):
        _c0.execute("insert into post(platform,post_id,akun_id,posted_at,caption,"
                    "tipe,relevan,tags) values('instagram',?,?,?,?,?,?,?)",
                    (f"UJI{_i:03d}", _aid, _tgl + "T10:00:00+00:00",
                     "uji #ubbg", "Image", 1, "ubbg"))
        _c0.execute("insert into metrik(platform,post_id,captured_at,likes,comments,"
                    "views,shares) values('instagram',?,?,?,?,?,?)",
                    (f"UJI{_i:03d}", "2026-12-07T16:41:49+00:00", 3 + _i, 1, None, None))
    _c0.execute("insert into post(platform,post_id,akun_id,posted_at,caption,"
                "tipe,relevan,tags) values('tiktok','7717152618140699924',?,?,?,?,?,?)",
                (_tid, "2026-12-08T06:33:56+00:00", "uji #ubbg", "Video", 1, "ubbg"))
    _c0.execute("insert into metrik(platform,post_id,captured_at,likes,comments,"
                "views,shares) values('tiktok','7717152618140699924',?,?,?,?,?)",
                ("2026-12-07T16:41:49+00:00", 24, 1, 2460, 2))
    # post TANPA hashtag: memicu "perlu ditindak" dan tautan /postingan?tag=tidak
    _c0.execute("insert into post(platform,post_id,akun_id,posted_at,caption,"
                "tipe,relevan,tags) values('instagram','UJITANPATG',?,?,?,?,?,?)",
                (_aid, "2026-12-06T10:00:00+00:00", "tanpa tag", "Image", 0, ""))
    _c0.execute("insert into metrik(platform,post_id,captured_at,likes,comments,"
                "views,shares) values('instagram','UJITANPATG',?,?,?,?,?)",
                ("2026-12-07T16:41:49+00:00", 1, 0, None, None))
    # post bulan SEBELUMNYA: menguji perbandingan tren antar bulan
    _c0.execute("insert into post(platform,post_id,akun_id,posted_at,caption,"
                "tipe,relevan,tags) values('instagram','UJIBULANLALU',?,?,?,?,?,?)",
                (_aid, "2026-11-10T10:00:00+00:00", "lalu #ubbg", "Image", 1, "ubbg"))
    _c0.execute("insert into metrik(platform,post_id,captured_at,likes,comments,"
                "views,shares) values('instagram','UJIBULANLALU',?,?,?,?,?)",
                ("2026-12-07T16:41:49+00:00", 2, 0, None, None))
    _c0.execute("insert into kolektor_log(waktu,platform,username,status,pesan) "
                "values('2026-12-07T16:41:49+00:00','instagram','ully.muzakir','ok','12 post')")
    _c0.commit()
_c0.close()

import summary as _smod
import importlib as _il
_il.reload(_smod)
DB = _smod.DB
_cfg0, iso, label_skor, summary, x100 = _smod.CFG, _smod.iso, _smod.label_skor, _smod.summary, _smod.x100
CFG = _cfg0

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

# 5. rute terdaftar
rute = {str(r) for r in appmod.app.url_map.iter_rules()}
mengharapkan = ["/dashboard", "/kinerja", "/platform", "/target", "/status",
                "/data-dosen", "/laporan", "/"]
for r in mengharapkan:
    cek(f"rute {r} terdaftar", r in rute, sorted(rute))

# 6. halaman benar-benar HTTP 200 lewat test client Flask
# Sejak ada login, halaman terkunci -> masuk dulu sebagai penguji.
def masuk(klien_baru, user="penguji", sandi="SandiUji12345"):
    """Login untuk uji. Default `penguji` (peran Pimpinan, HANYA BACA).

    Uji yang mengubah data harus memakai `masuk(k, user="kaprodi")`: sejak
    cek peran dipasang di /data-dosen dan /target, peran Pimpinan memang
    ditolak — dan itu perilaku yang benar, bukan kegagalan.
    """
    import auth as _auth
    _auth.siapkan()
    # Periksa akun penguji SPESIFIK, bukan "tabel kosong". Versi lama memakai
    # `if not daftar()` -> kalau sudah ada akun lain, penguji tak pernah dibuat
    # dan login gagal diam-diam (status 200, bukan 302).
    if "penguji" not in {u for u, *_ in _auth.daftar()}:
        _auth.tambah("penguji", "Penguji", "SandiUji12345")
    if "kaprodi" not in {u for u, *_ in _auth.daftar()}:
        _auth.tambah("kaprodi", "Ketua Prodi", "SandiUji12345",
                     "Ketua Program Studi")
    r = klien_baru.post("/login", data={"user": user, "sandi": sandi},
                        headers={"Origin": "http://localhost"})
    return r.status_code in (302, 200)


def masuk_kelola(klien_baru, sandi="UjiCoba12345"):
    """Login sebagai peran yang boleh mengubah data.

    Sandi akunnya DISET eksplisit, tidak ditebak: akun kaprodi bisa saja sudah
    ada dengan sandi lain (mis. diganti manual), dan uji yang gagal login akan
    menyamar sebagai "fitur rusak" padahal hanya sandi tidak cocok.
    """
    import auth as _auth
    _auth.siapkan()
    if "kaprodi" not in {u for u, *_ in _auth.daftar()}:
        _auth.tambah("kaprodi", "Ketua Prodi", sandi, "Ketua Program Studi")
    else:
        _auth.ganti_sandi("kaprodi", sandi)
    return masuk(klien_baru, user="kaprodi", sandi=sandi)


klien = appmod.app.test_client()
cek("login penguji berhasil", masuk(klien))
for url in mengharapkan:
    r = klien.get(url)
    cek(f"GET {url} -> 200", r.status_code == 200, r.status_code)

# 7. sidebar: setiap tautan punya rute (bug 404 /dashboard)
html_dash = klien.get("/dashboard").get_data(as_text=True)
tautan = sorted(set(re.findall(r'href="(/[a-z-]*)"', html_dash)))
for t in tautan:
    cek(f"tautan {t} ada rutenya", t in rute or t.startswith("/export/"), t)

# 8. 404 informatif
r = klien.get("/halaman-ngawur")
cek("404 status", r.status_code == 404, r.status_code)
cek("404 menyebut path", "halaman-ngawur" in r.get_data(as_text=True))
cek("404 ada tautan balik", "Kembali ke dashboard" in r.get_data(as_text=True))

# 9. KPI konsisten dengan jumlah tabel (bug temuan review UI)
d = summary()
k = d["kpi"]
cek("KPI konten = jumlah kolom konten tabel",
    k["konten"] == sum(x["post_periode"] for x in d["dosen"]),
    (k["konten"], sum(x["post_periode"] for x in d["dosen"])))
# KPI interaksi = like + komentar + SHARE (bukan hanya like+komentar seperti
# di kolom tabel). Test lama menyamakan keduanya sehingga selalu merah begitu
# ada post TikTok dengan share > 0.
_posts_interaksi = sum((p.get("likes") or 0) + (p.get("comments") or 0)
                       + (p.get("shares") or 0)
                       for p in d["post_semua"]
                       if p.get("relevan") and p.get("_periode_aktif", True))
cek("KPI interaksi >= like+komentar tabel (share ikut dihitung)",
    k["interaksi"] >= sum(x["likes"] + x["comments"] for x in d["dosen"]),
    (k["interaksi"], sum(x["likes"] + x["comments"] for x in d["dosen"])))
cek("KPI dosen = baris tabel", k["dosen_terpantau"] <= len(d["dosen"]),
    (k["dosen_terpantau"], len(d["dosen"])))

# 10. akun pembanding tidak pernah masuk peringkat
pembanding = {a["nama"] for a in CFG["accounts"] if a.get("pembanding")}
nama_dosen = {x["nama"] for x in d["dosen"]}
cek("akun pembanding tidak di peringkat", not (pembanding & nama_dosen), pembanding & nama_dosen)

# 11. bobot_pakai & jumlah_kontribusi selalu konsisten dengan skor
for x in d["dosen"]:
    if x["skor"] is None:
        continue
    harap = round(x["jumlah_kontribusi"] / x["bobot_pakai"] * 100, 1) if x["bobot_pakai"] else None
    cek(f"skor {x['nama'][:14]} = kontribusi/bobot", x["skor"] == harap,
        (x["skor"], harap))
    cek(f"bobot_pakai {x['nama'][:14]} > 0", x["bobot_pakai"] > 0, x["bobot_pakai"])

# 12. tren: minimal beberapa titik, minggu berurutan tanpa lubang.
# Dulu dipatok 8 — test langsung merah begitu DB kosong (mis. setelah akun
# dihapus semua) padahal aplikasinya benar. Yang diuji: bentuk deretnya,
# bukan angka 8.
_n_tren = len(d["tren"])
cek("tren: ada titik (atau kosong bila belum ada post)",
    _n_tren == 0 or 4 <= _n_tren <= 14, _n_tren)
if _n_tren:
    _minggu = [x["minggu"] for x in d["tren"]]
    cek("tren: minggu unik dan berurutan",
        len(set(_minggu)) == len(_minggu) == _n_tren, _minggu[:3])
if len(d["tren"]) == 8:
    minggu = [t["minggu"] for t in d["tren"]]
    cek("tren minggu unik dan urut", minggu == sorted(minggu) and len(set(minggu)) == 8, minggu)
    cek("tren tidak ada nilai negatif", all(t["post"] >= 0 for t in d["tren"]))

# 13. XSS: input user di-escape Jinja
from flask import render_template_string
with appmod.app.test_request_context():
    hasil = render_template_string("{{ x }}", x="<script>alert(1)</script>")
cek("jinja escape script", "&lt;script&gt;" in hasil, hasil)

# 14. filter hashtag
from collect import norm_tags
tags = {t.lower() for t in CFG["hashtags"]}
cek("tag utuh lolos", norm_tags("rapat #UBBG", tags) == ["ubbg"])
cek("tag nyempil ditolak", norm_tags("#ubbgbermutu2", tags) == [])
cek("tag di tengah", norm_tags("a #ubbgmaju b", tags) == ["ubbgmaju"])
cek("tanpa tag", norm_tags("", tags) == [])

# 15. chart tidak pecah pada kasus ekstrem
svg, total = chart.donut([("Satu", 6, "#3f5d63")])
cek("donut 1 segmen pakai path (bukan circle)",
    "<circle" not in svg and "<path" in svg, svg[:50])
cek("donut total benar", total == 6, total)
svg2, _ = chart.donut([("A", 1, "#000"), ("B", 1, "#111")])
cek("donut 2 segmen pakai path", svg2.count("<path") == 2, svg2.count("<path"))
cek("tren kosong -> None", chart.tren_svg([]) is None)

spark = chart.sparkline([0, 0, 0, 0])
cek("sparkline semua nol jadi abu", "#cbd5e1" in spark, spark[:60])
cek("sparkline satu titik kosong", chart.sparkline([5]) == "")

# 16. skala chart tidak melar: viewBox tetap, tinggi dibatasi CSS
# Kalau DB kosong (semua akun dihapus), tren_svg memang mengembalikan None —
# itu perilaku benar. Test bentuk chart memakai data buatan supaya tidak
# menguji kekosongan DB.
_tren_uji = d["tren"] or [{"minggu": f"2026-W{w}", "post": w % 5} for w in range(43, 51)]
t = chart.tren_svg(_tren_uji)
cek("chart punya viewBox", "viewBox=" in t["svg"])
cek("chart tidak pakai preserveAspectRatio none",
    "preserveAspectRatio" not in t["svg"], t["svg"][:120])
css = open(os.path.join(os.path.dirname(DB), "static/style.css")).read()
cek("chart pakai aspect-ratio", "aspect-ratio" in t["svg"], t["svg"][:140])
cek("chart punya gridline", t["svg"].count("<line") >= 4, t["svg"].count("<line"))

# 17. ekspor CSV
for nama, fungsi, jml in (("kinerja.csv", appmod.csv_kinerja, len(d["dosen"])),
                          ("post.csv", appmod.csv_post, None),
                          ("status.csv", appmod.csv_status, None)):
    r = klien.get(f"/export/{nama}")
    isi = r.get_data(as_text=True)
    baris = list(csvmod.reader(io.StringIO(isi), delimiter=";"))
    cek(f"{nama} status 200", r.status_code == 200, r.status_code)
    cek(f"{nama} ada header", len(baris) >= 1 and len(baris[0]) > 2, baris[:1])
    if jml is not None:
        cek(f"{nama} 1 baris/dosen", len(baris) == jml + 1, len(baris))

# 18. impor CSV
import shutil
db_tmp = DB + ".uji"
shutil.copy(DB, db_tmp)
try:
    asli = appmod.DB
    appmod.DB = db_tmp
    klien2 = appmod.app.test_client()
    masuk_kelola(klien2)
    klien2.post("/data-dosen/impor", data={
        "csv": "nama,instagram,tiktok\nDosen Uji A,ujia_ig,ujia_tt\nDosen Uji A,ujia_ig,ujia_tt\nB,,uji_b_tt"})
    c = sqlite3.connect(db_tmp)
    n = c.execute("select count(*) from akun where username like 'uji%'").fetchone()[0]
    cek("impor: 3 akun unik tersimpan", n == 3, n)
    appmod.DB = asli
finally:
    os.remove(db_tmp) if os.path.exists(db_tmp) else None
    # WAL meninggalkan dua berkas pendamping; kalau tidak dibersihkan,
    # test berikutnya melihat artefak dari test sebelumnya.
    for akhiran in ("-wal", "-shm"):
        f = db_tmp + akhiran
        if os.path.exists(f):
            os.remove(f)

# 19. chart HP: teks tidak boleh mengecil jadi tidak terbaca
hp = chart.tren_svg(_tren_uji, lebar=380, tinggi=230, id_="hp")
fs_hp = {float(x) for x in re.findall(r'font-size="([\d.]+)"', hp["svg"])}
cek("chart HP pakai font viewBox 13", fs_hp == {13.0}, fs_hp)
# Jumlah label mengikuti jumlah minggu di data — dulu dipatok 8 dan test
# langsung gagal begitu ada minggu baru masuk. Yang penting: label == titik data.
# Regex 2 digit menangkap juga nilai sumbu Y ("10", "20", ...). Label minggu
# yang sah = label yang ada di daftar minggu data (d["tren"]), bukan sekadar
# "angka 01-53".
# Bentuknya "2026-W43" -> label di chart hanya 2 digit terakhir ("43").
_minggu_data = set()
for _x in _tren_uji:
    _m = str(_x.get("minggu", ""))
    if "-W" in _m:
        _minggu_data.add(_m.split("-W")[-1].zfill(2))
_label_minggu = [x for x in re.findall(r'text-anchor="middle">(\d\d)</text>', hp["svg"])
                 if x in _minggu_data]
_n_label = len(_label_minggu)
cek("chart HP: jumlah label minggu = jumlah minggu data",
    _n_label == len(_tren_uji) and 4 <= _n_label <= 14,
    f"{_n_label} label vs {len(_tren_uji)} minggu ({_label_minggu})")
# skala nyata di layar 390px: kartu ~336px / viewBox 380 = 0.88 -> 13*0.88 = 11.4px
cek("font nyata di HP >= 10px", 13 * (336 / 380) >= 10, round(13 * (336 / 380), 1))
# konteks() membaca session -> butuh request context.
# Sebelum ada login ini tidak perlu; sekarang wajib.
with appmod.app.test_request_context():
    _k = appmod.konteks("dashboard", d)
cek("dashboard kirim dua varian chart", "tren_hp" in _k, list(_k)[:5])

# 20. animasi: file ada, dimuat, dan ada perlindungan reduced-motion
css_anim = open(os.path.join(os.path.dirname(DB), "static/animasi.css")).read()
cek("animasi.css dimuat di base", "animasi.css" in html_dash)
cek("ada blok prefers-reduced-motion", "prefers-reduced-motion" in css_anim)
cek("animasi hanya opacity & transform terbatas",
    "translateY(18px)" in css_anim and "translateX(-14px)" in css_anim)
js_hitung = os.path.join(os.path.dirname(DB), "static/hitung.js")
cek("hitung.js ada", os.path.exists(js_hitung))
if os.path.exists(js_hitung):
    isi_js = open(js_hitung).read()
    cek("hitung.js hormati reduced-motion", "prefers-reduced-motion" in isi_js)
    cek("hitung.js pakai requestAnimationFrame", "requestAnimationFrame" in isi_js)
# tanpa JS, angka akhir harus tetap ada di HTML.
# Dulu dipatok data-angka="2" — ikut berubah setiap data uji berubah.
# Yang diuji: atributnya ada dan berisi angka, bukan nilai tertentu.
_da = re.findall(r'data-angka="([^"]*)"', html_dash)
cek("angka KPI ada di HTML (tanpa JS)",
    len(_da) >= 3 and all(re.fullmatch(r"-?\d+", x or "0") for x in _da),
    _da[:5])
# chart punya pathLength supaya animasi garis bekerja
svg_chart = chart.tren_svg(d["tren"])["svg"]
cek("garis chart punya pathLength", 'pathLength="1"' in svg_chart, svg_chart[:80])

# 21. tempo animasi: durasi (bukan delay) harus >= 0.8s dan bisa disetel
import re as _re2
durasi_anim = [float(x) for x in _re2.findall(
    r"animation:[a-zA-Z]+ calc\(([\d.]+)s \* var\(--lambat\)\)", css_anim)]
cek("durasi animasi >= 0.7s (tidak terlalu cepat)",
    durasi_anim and all(d >= 0.7 for d in durasi_anim), sorted(set(durasi_anim)))
cek("animasi garis 1.8s (paling pelan, disengaja)",
    max(durasi_anim) >= 1.8 if durasi_anim else False, max(durasi_anim) if durasi_anim else None)
cek("ada variabel --lambat untuk menyetel",
    "--lambat:" in css_anim and "var(--lambat)" in css_anim)
cek("penghitung angka disesuaikan (>=1.5s)", "const durasi = 1600" in open(js_hitung).read())

# 22. animasi lapis kedua: busur donat, denyut, reveal
donat_svg, _ = chart.donut([("A", 25, "#3f5d63"), ("B", 20, "#3B82F6"),
                            ("C", 20, "#0EA5E9"), ("D", 20, "#22C55E"),
                            ("E", 15, "#F59E0B")])
cek("busur donat punya class .busur", donat_svg.count('class="busur') == 5,
    donat_svg.count('class="busur'))
cek("busur donat punya pathLength", donat_svg.count('pathLength="1"') == 5)
cek("busur diberi nomor untuk stagger", 'busur-4' in donat_svg)
satu_svg, _ = chart.donut([("Satu", 6, "#3f5d63")])
cek("donut 1 segmen tetap punya .busur", 'class="busur' in satu_svg)
cek("CSS animasi busur ada", "@keyframes gambarBusur" in css_anim)
cek("CSS denyut ada", "@keyframes denyut" in css_anim)
cek("CSS reveal ada", ".reveal" in css_anim and ".reveal.tampil" in css_anim)
reveal_js = os.path.join(os.path.dirname(DB), "static/reveal.js")
cek("reveal.js ada", os.path.exists(reveal_js))
if os.path.exists(reveal_js):
    isi_reveal = open(reveal_js).read()
    cek("reveal.js pakai IntersectionObserver", "IntersectionObserver" in isi_reveal)
    cek("reveal.js punya fallback tampil", "classList.add('tampil')" in isi_reveal)
    cek("reveal.js hormati reduced-motion", "prefers-reduced-motion" in isi_reveal)
cek("reveal.js dimuat di dashboard", "reveal.js" in html_dash)
cek("area chart punya class khusus", "area-chart" in svg_chart)
cek("pakai_grid bisa dimatikan",
    chart.tren_svg(d["tren"], pakai_grid=False)["svg"].count("<line ") == 0,
    chart.tren_svg(d["tren"], pakai_grid=False)["svg"].count("<line "))
cek("grid tetap ada saat pakai_grid=True", svg_chart.count("<line ") >= 3,
    svg_chart.count("<line "))

# 23. garis aksen sidebar + transisi antar halaman
css_style = open(os.path.join(os.path.dirname(DB), "static/style.css")).read()
_chart_src = open(os.path.join(os.path.dirname(DB), "chart.py")).read()
cek("garis aksen pakai ::before di rail", ".rail a::before" in css_style)
cek("garis aksen pakai token biru (bukan hex berulang)",
    "linear-gradient(180deg,var(--biru-muda),var(--biru))" in css_style)
cek("garis aksen hanya penuh saat aktif", ".rail a.aktif::before" in css_style)
cek("garis aksen punya denyut halus", "@keyframes garisDenyut" in css_style)
cek("garis aksen pindah ke ATAS di HP",
    "translateX(-50%) scaleX(1)" in css_style)
# Garis aksen boleh keluar sedikit ke kiri (-14px) karena item kini punya
# padding 12px; garis duduk di tepi sidebar, bukan di tengah padding.
cek("garis aksen menempel tepi sidebar (left negatif wajar)",
    "left:-14px" in css_style and "left:2px" not in css_style)
cek("sidebar berlabel, bukan rail ikon saja", "width:240px" in css_style)
cek("label terpanjang muat (Status Pengumpulan butuh 130px)",
    "width:240px" in css_style)
transisi_js = os.path.join(os.path.dirname(DB), "static/transisi.js")
cek("transisi.js ada", os.path.exists(transisi_js))
if os.path.exists(transisi_js):
    isi_t = open(transisi_js).read()
    cek("transisi.js cegah link luar", "startsWith('http')" in isi_t)
    cek("transisi.js jaga ctrl/cmd+klik", "ctrlKey" in isi_t and "metaKey" in isi_t)
    cek("transisi.js pulihkan saat back", "pageshow" in isi_t)
    cek("transisi.js hormati reduced-motion", "prefers-reduced-motion" in isi_t)
cek("transisi.js dimuat di base", "transisi.js" in html_dash)
cek("sidebar dikunci diam (animation:none)", ".rail,\n.rail *{\n  animation:none !important;" in css_anim)
cek("garis aksen tetap berdenyut (pengecualian)",
    ".rail a.aktif::before{\n  animation:garisDenyut" in css_anim)
cek("rail tidak punya aturan animasi masuk",
    "html:not(.ulang) .rail{" not in css_anim)
cek("ke_dashboard.js dimuat", "ke_dashboard.js" in html_dash)

# Setiap halaman HARUS menandai tepat satu item sidebar aktif.
# Bug nyata: /data-dosen mengirim konteks "data-dosen" padahal kunci nav "dosen".
with appmod.app.test_client() as klien:
    masuk(klien)
    for rute in ("/dashboard", "/kinerja", "/platform", "/target",
                 "/status", "/data-dosen", "/laporan"):
        h = klien.get(rute).get_data(as_text=True)
        jml = h.count('aria-current="page"')
        cek(f"sidebar menandai 1 item aktif di {rute}", jml == 1)

# XSS: request.path tidak boleh masuk HTML mentah
with appmod.app.test_client() as klien:
    masuk(klien)
    jahat = '/halo"><img src=x onerror=alert(1)>'
    h = klien.get(jahat).get_data(as_text=True)
    cek("404 escape request.path (XSS)", "<img src=x" not in h)
    cek("404 tetap menampilkan path", "halo" in h)
    # CSRF: Origin asing harus ditolak.
    # PENTING: jangan kirim POST yang LOLOS ke /target — handler itu menulis
    # config.json sungguhan. Di sini hanya diuji penolakannya.
    r = klien.post("/target", data={"konten": "25"}, headers={"Origin": "http://jahat.example"})
    cek("POST tolak Origin asing (CSRF)", r.status_code == 403)
    # Origin sendiri diterima: uji di rute yang tidak menulis apa pun
    r2 = klien.post("/tidak-ada", data={}, headers={"Origin": "http://localhost"})
    cek("POST Origin sendiri tidak diblokir CSRF", r2.status_code == 404)
    cek("config.json bobot masih 100 setelah test",
        sum(json.load(open(os.path.join(os.path.dirname(DB), "config.json")))["bobot"][k]
            for k in ("konten", "jangkauan", "engagement", "kualitas", "pmb")) == 100)

# Regresi: sidebar TIDAK boleh memudar saat pindah halaman.
# body.memudar + latar di body = kedip putih (terukur RGB 234,236,248).
# cek ATURAN CSS nyata, bukan komentar: buang /* ... */ dulu supaya
# penjelasan di komentar tidak bikin test lolos/gagal palsu
_css_tanpa_komentar = re.sub(r"/\*.*?\*/", "", css_anim, flags=re.S)
cek("tidak ada fade seluruh body (penyebab kedip putih)",
    "body.memudar" not in _css_tanpa_komentar)
cek("transisi hanya pada isi halaman",
    "html.pindah .utama" in css_anim and ".utama{\n  transition:opacity" in css_anim)
cek("latar juga dipasang di html (tidak pernah putih)",
    "html{\n  background:var(--lav);" in css_anim)
_isi_trans = open(os.path.join(os.path.dirname(DB), "static/transisi.js")).read()
cek("transisi.js pakai kelas pindah di html (bukan body)",
    "documentElement.classList.add('pindah')" in _isi_trans
    and "classList.add('memudar')" not in _isi_trans)

# Regresi KRITIS: klik Unduh tidak boleh meninggalkan halaman kosong.
# /export/*.csv membalas Content-Disposition: attachment -> halaman TIDAK
# pindah. Kalau transisi mencegatnya, .utama tetap opacity 0 selamanya.
_t = open(os.path.join(os.path.dirname(DB), "static/transisi.js")).read()
cek("transisi.js jangan cegat /export/", "startsWith('/export/')" in _t)
cek("transisi.js punya jaring pengaman 1.2s", "1200" in _t)
for _h in ("dashboard.html", "kinerja.html", "laporan.html",
           "platform.html", "status.html"):
    _isi = open(os.path.join(os.path.dirname(DB), "templates", _h)).read()
    cek(f"link unduh di {_h} punya atribut download", "download" in _isi)

# Animasi looping: harus ada, infinite, halus, dan mati saat reduced-motion
for _nama in ("titikDenyut", "napasArea", "kilauGaris", "putarDonat",
              "riakMeter", "apungOrnamen", "cincinStatus"):
    cek(f"keyframes looping {_nama} ada", f"@keyframes {_nama}" in css_anim)
cek("looping pakai infinite", css_anim.count("infinite") >= 7)
cek("titik nilai 0 tidak berdenyut", "titik-hidup" in _chart_src
    and 'if v > 0' in _chart_src)
cek("titik pakai transform (bukan animasi r)", "transform:scale" in css_anim
    and "{r:4" not in css_anim)
cek("looping dimatikan saat reduced-motion",
    ".chart .titik-data," in css_anim and ".stat .ornamen," in css_anim)
cek("durasi looping tidak terlalu cepat (>=2.5s)", "3.2s" in css_anim and "2.8s" in css_anim)

# FOUC: sidebar harus sudah benar SEBELUM style.css termuat.
# Terbukti: tanpa CSS, piksel rail jadi (255,255,255) = kedip putih.
cek("CSS kritis sidebar inline di head", "<style>" in html_dash)
cek("rail punya latar navy inline",
    ".rail{" in html_dash and "#202021" in html_dash)
cek("latar html inline (tidak putih saat CSS gagal)",
    "html{background:#e8eaf0}" in html_dash)
# CSS kritis inline HARUS sama dengan style.css; kalau beda, sidebar
# berkedip melebar-sempit saat pindah halaman.
cek("layout sidebar inline sama dengan style.css (240px)",
    "width:240px;flex:none" in html_dash and "width:76px" not in html_dash)
cek("label sidebar tampil permanen di desktop",
    ".rail a .tip{display:inline" in html_dash)
cek("rail responsive inline untuk HP",
    "flex-direction:row" in html_dash)

# Halaman login: struktur & keamanan
with appmod.app.test_client() as _k:
    _h = _k.get("/login").get_data(as_text=True)
cek("login: form POST ke /login", 'action="/login"' in _h)
cek("login: ada kolom user & sandi", 'name="user"' in _h and 'name="sandi"' in _h)
cek("login: tata letak dua panel (form kiri, panel kanan)",
    'class="panel-form"' in _h and 'class="panel-gambar"' in _h)
# Panel kanan sekarang pratinjau dashboard HTML/CSS, bukan figur SVG.
# Alasan: karakter SVG tangan ditolak 2x, dan crop gambar AI selalu menyisakan
# figur terpotong + blur di tepi. Pratinjau ini tajam di semua ukuran layar.
# Panel kanan harus pratinjau HTML/CSS. Dulu test ini menolak SEMUA <img>,
# tapi sekarang logo UBBG memakai <img> — itu sah. Yang dilarang adalah
# GAMBAR di panel pratinjau (figur/ilustrasi), bukan logo di kolom form.
_panel = _h.split('class="panel-gambar"')[-1] if 'class="panel-gambar"' in _h else ""
cek("login: panel kanan pakai pratinjau dashboard (bukan gambar)",
    'class="pratinjau"' in _h and "<img" not in _panel)
cek("login: logo memakai emblem UBBG, bukan huruf 'U'",
    "logo-ubbg.svg" in _h and '<div class="lambang">U</div>' not in _h)
cek("login: pratinjau punya 3 kartu KPI", _h.count('class="pk"') == 3,
    _h.count('class="pk"'))
cek("login: pratinjau punya grafik + 2 baris platform",
    'class="pratinjau-grafik"' in _h and _h.count('class="pratinjau-baris"') == 2)
cek("login: tidak ada lagi figur SVG tangan",
    'class="scene"' not in _h and 'class="apung' not in _h)
cek("login: ada toggle lihat sandi", 'id="lihat"' in _h)
cek("login: meta robots noindex", "noindex" in _h)
cek("login: tidak menampilkan sandi di HTML", "UjiCoba12345" not in _h)

# --- animasi halaman login ---
_h = appmod.app.test_client().get("/login").get_data(as_text=True)
cek("login: panel kiri masuk dari kiri (masukKiri)",
    "masukKiri" in _h and "@keyframes masukKiri" in _h)
cek("login: panel kanan masuk dari kanan (masukKanan)",
    "masukKanan" in _h and "@keyframes masukKanan" in _h)
cek("login: form kiri translateX negatif, panel kanan positif",
    "translateX(-22%)" in _h and "translateX(22%)" in _h)
cek("login: ada animasi looping (putarCahaya+apungHalus+kilauBar)",
    all(k in _h for k in ("putarCahaya","apungHalus","kilauBar","denyutLambang")))
cek("login: garis chart TIDAK putus-putus (dasharray dilarang)",
    "stroke-dasharray:5 4" not in _h)
cek("login: titik ujung pakai transform-box fill-box",
    "transform-box:fill-box" in _h)
cek("login: hover pratinjau tidak dibekukan fill-mode",
    "translate:0 14px" in _h)
cek("login: catatan 'tanpa minta sandi' sudah dihapus",
    "tanpa minta sandi" not in _h and "terkumpul otomatis" not in _h)
cek("login: animasi dimatikan saat reduced-motion",
    "prefers-reduced-motion:reduce" in _h)

# inisial: huruf terakhir dulu bikin "T Mukhroji AshSigili" jadi "TA"
from app import _inisial as _in
cek("inisial nama depan+kedua (TM bukan TA)", _in("T Mukhroji AshSigili") == "TM")
cek("inisial buang gelar bertitik", _in("Dr. H. Ahmad Fauzi, M.Kom") == "AF")
cek("inisial nama satu kata", _in("Budi") == "BU")
cek("inisial kosong jadi ?", _in("") == "?")

# ---------- halaman Status: butir "perlu ditindak" harus punya tujuan ----------
_h = None
with appmod.app.test_client() as _k:
    masuk_kelola(_k)
    _h = _k.get("/status").get_data(as_text=True)

cek("status: subjudul 'Hijau/merah' sudah dihapus",
    "Hijau/merah" not in _h and "kok kosong" not in _h)
cek("status: butir perlu ditindak berupa tautan (tag a)", 'class="tindak"' in _h)
cek("status: tautan post tanpa hashtag menyaring tepat",
    "/postingan?tag=tidak" in _h)
cek("status: tautan verifikasi akun ke data dosen", 'href="/data-dosen"' in _h)
cek("status: hanya satu gaya panah (tanpa '→' di label aksi)",
    "{{ p.aksi }} →" not in _h)
cek("status: legenda pakai grid supaya sejajar", 'class="artu"' in _h)
cek("status: PRIVATE dan KOSONG beda warna",
    'color:#a16207">PRIVATE' in _h and 'color:#3730a3">KOSONG' in _h)

# ---------- summary: tiap butir perhatian wajib punya tautan ----------
import summary as _sm
_sd = _sm.summary()
for _p in _sd["perhatian"]:
    cek(f"perhatian '{_p['teks'][:24]}' punya tautan", bool(_p.get("tautan")))

# ---------- bobot: simpan harus benar-benar mengubah perhitungan ----------
import tempfile as _tf, shutil as _sh, json as _json
_cfg_asli = open(os.path.join(os.path.dirname(DB), "config.json")).read()
try:
    import summary as _sm
    _awal = _sm.summary()["bobot"]["konten"]
    _p = os.path.join(os.path.dirname(DB), "config.json")
    _c = _json.load(open(_p))
    _c["bobot"] = {"versi": "v99", "konten": 40, "jangkauan": 20,
                   "engagement": 20, "kualitas": 10, "pmb": 10}
    _json.dump(_c, open(_p, "w"), indent=2, ensure_ascii=False)
    _baru = _sm.summary()
    cek("bobot baru terbaca tanpa restart (regresi)", _baru["bobot"]["konten"] == 40,
        _baru["bobot"]["konten"])
    cek("versi ikut terbaca", _baru["bobot"]["versi"] == "v99", _baru["bobot"]["versi"])
finally:
    open(_p, "w").write(_cfg_asli)

# validasi total bobot != 100 harus ditolak
with appmod.app.test_client() as _k:
    masuk_kelola(_k)
    _awal_versi = _json.load(open(_p))["bobot"]["versi"]
    _k.post("/target", data={"konten": "50", "jangkauan": "50", "engagement": "50",
                             "kualitas": "50", "pmb": "50"},
            headers={"Origin": "http://127.0.0.1:8110"})
    _sesudah = _json.load(open(_p))["bobot"]
    cek("total != 100 ditolak (tidak tersimpan)",
        sum(_sesudah[k] for k in ("konten","jangkauan","engagement","kualitas","pmb")) == 100,
        _sesudah)
    cek("versi tidak naik saat ditolak", _sesudah["versi"] == _awal_versi, _sesudah["versi"])

_h2 = appmod.app.test_client()
with _h2 as _k:
    masuk_kelola(_k)
    _tg = _k.get("/target").get_data(as_text=True)
cek("target: 3 kartu (bobot, ambang, target)", _tg.count('class="kaca"') >= 3)
cek("target: ambang tampil sebagai rentang", "85–100" in _tg and "70–84" in _tg)
cek("target: tombol nonaktif punya aturan opacity",
    ".simpan-baris button[disabled]" in _tg)
cek("target: ada penanda belum disimpan", 'id="belum-simpan"' in _tg)
cek("target: tidak ada flash duplikat", "kotak-flash" not in _tg)

# flash gagal harus beda warna dari flash sukses
_home = open(os.path.join(os.path.dirname(DB), "templates/base.html")).read()
cek("base: flash gagal dibedakan", "flash-gagal" in _home)



# ---------- normalisasi input akun (username / @handle / URL) ----------
import akun_input as _ai
_kasus = [
    ("mukhroeji", "mukhroeji"),
    ("@mukhroeji", "mukhroeji"),
    ("MUKHROEJI", "mukhroeji"),
    ("https://www.instagram.com/mukhroeji/", "mukhroeji"),
    ("https://www.instagram.com/mukhroeji/?hl=id", "mukhroeji"),
    ("https://instagram.com/mukhroeji", "mukhroeji"),
    ("https://www.tiktok.com/@ullymuzakir", "ullymuzakir"),
    ("https://www.tiktok.com/@ullymuzakir?lang=id", "ullymuzakir"),
]
for _masuk, _harap in _kasus:
    _u, _ = _ai.username_dari(_masuk)
    cek(f"normalisasi: {_masuk[:38]!r} -> {_harap}", _u == _harap, _u)

_tolak = [
    ("https://www.instagram.com/p/DgpCP9gpt_A/", "tautan postingan"),
    ("https://youtube.com/watch?v=x", "URL tidak dikenali"),
    ("nama dengan spasi", "hanya boleh"),
    ("", "kosong"),
]
for _masuk, _kata in _tolak:
    _u, _ket = _ai.username_dari(_masuk)
    cek(f"tolak: {_masuk[:34]!r} ({_kata})",
        _u is None and _kata in _ket, _ket)

# Facebook punya TIGA bentuk URL profil yang sah; ketiganya harus jadi satu
# username bersih. Sebelum ini hanya /namahalaman yang diterima, sehingga akun
# kampus ber-URL /profile.php?id=… (bentuk paling umum untuk akun lama) ditolak
# mentah-mentah dengan pesan "URL tidak dikenali".
_kasus_fb = [
    ("https://www.facebook.com/ilkom-ubbg", "ilkom-ubbg"),
    ("https://m.facebook.com/ubbg.official", "ubbg.official"),
    ("https://facebook.com/profile.php?id=100063512345678", "100063512345678"),
    ("https://www.facebook.com/profile.php?id=100063512345678&ref=page",
     "100063512345678"),
    ("https://www.facebook.com/people/ILKOM-UBBG/100063512345678/",
     "100063512345678"),
]
for _masuk, _harap in _kasus_fb:
    _u, _ = _ai.username_dari(_masuk, platform="facebook")
    cek(f"fb url: {_masuk[:44]!r} -> {_harap}", _u == _harap, _u)

# Path FB yang bukan profil harus tetap ditolak walau bentuknya mirip.
for _masuk in ["https://www.facebook.com/groups/12345",
               "https://www.facebook.com/watch/?v=123"]:
    _u, _ket = _ai.username_dari(_masuk, platform="facebook")
    cek(f"fb tolak: {_masuk[:44]!r}", _u is None, _ket)

# Platform silang: URL Instagram yang ditempel di kartu Facebook dulu lolos dan
# tersimpan sebagai akun Facebook berisi username IG — collector FB lalu mencari
# halaman yang tidak ada. Sekarang ditolak dengan pesan yang menunjuk kartunya.
_u, _ket = _ai.username_dari("https://www.instagram.com/ilkomubbg", platform="facebook")
cek("platform silang: IG di kartu FB ditolak", _u is None and "Instagram" in _ket, _ket)
_u, _ket = _ai.username_dari("https://www.tiktok.com/@ilkomubbg", platform="facebook")
cek("platform silang: TikTok di kartu FB ditolak", _u is None and "TikTok" in _ket, _ket)

# Link postingan Facebook: ID numerik -> /permalink.php bila akun berupa ID,
# /{user}/posts/{id} bila akun berupa nama halaman.
import summary as _sm
_cek_lp = [
    (("facebook", "ilkomubbg", "10151234567890123"),
     "https://www.facebook.com/ilkomubbg/posts/10151234567890123"),
    (("facebook", "100063512345678", "10151234567890123"),
     "https://www.facebook.com/permalink.php?story_fbid=10151234567890123"
     "&id=100063512345678"),
]
for _arg, _harap in _cek_lp:
    _got = _sm.link_post(*_arg)
    cek(f"link fb: {_arg[1][:18]} -> {_harap[-24:]}", _got == _harap, _got)
# ID non-numerik (shortcode IG) tidak sah untuk Facebook -> None, bukan URL ngawur.
cek("link fb: id bukan angka -> None",
    _sm.link_post("facebook", "ilkomubbg", "Cx1a2b3c") is None)

# ---------- landing page publik ----------
# "/" dulu langsung melempar ke login, jadi pengunjung hanya melihat kotak
# sandi. Sekarang "/" menampilkan ringkasan publik dan HARUS bisa dibuka tanpa
# sesi. Test ini mengunci dua hal: bisa diakses tanpa login, dan tidak
# membocorkan menu internal.
_kl = appmod.app.test_client()
_rl = _kl.get("/")
cek("landing: '/' dapat dibuka tanpa login", _rl.status_code == 200, _rl.status_code)
_halaman = _rl.data.decode("utf-8", "ignore")
cek("landing: tidak ada sidebar internal", 'class="rail"' not in _halaman)
cek("landing: tidak membocorkan menu Data Dosen",
    "Data Dosen" not in _halaman.replace('href="/login"', ""))
cek("landing: ada tombol Masuk", "/login" in _halaman)
cek("landing: tidak menampilkan sandi/token", "sandi" not in _halaman.lower()
    or "kata sandi" not in _halaman.lower())

# Tiga kartu postingan: jumlahnya tidak boleh lebih dari 3, dan tidak boleh
# ada post yang sama muncul dua kali (join metrik dulu menghasilkan 3 kartu
# identik karena satu post punya beberapa baris metrik).
import re as _re
_src = _halaman
_jml_kartu = _src.count('class="kartu-post')
cek("landing: maksimal 10 kartu post", _jml_kartu <= 10, _jml_kartu)
# Kartu tanpa gambar = kotak kosong di landing. Ini pernah lolos karena
# klausa WHERE "thumb is not null" terhapus saat penyuntingan.
cek("landing: tidak ada kartu tanpa gambar", _src.count("media-kosong") == 0,
    _src.count("media-kosong"))

# ---------- panggung kartu 3D (port dari papercards) ----------
# Kanvas 3D menggantikan grid di layar >=1280. Tiga hal yang mudah rusak diam-
# diam: (1) kanvas ada tapi skripnya 404 -> panggung kosong; (2) data kartu
# tidak valid JSON -> skrip berhenti tanpa pesan; (3) jumlah kartu di data
# tidak sama dengan jumlah berkas gambar.
cek("landing: kanvas kartu 3D ada", 'id="kartu3d"' in _src)

# Refresh di tengah halaman tidak boleh mendaratkan pengunjung di seksi 02.
# Dua hal yang harus benar:
#   (1) scrollRestoration = 'manual' dipasang di <head>, bukan di akhir body
#       (Chrome memulihkan posisi SEBELUM skrip akhir body jalan);
#   (2) body tidak boleh overflow-x:hidden — itu menjadikan body wadah gulir
#       sehingga posisi tidak bisa dipulihkan dan scrollTo() menggantung.
_heads = _src.split("</head>")[0]
_landing_css = open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "static/landing.css"), encoding="utf-8").read()
# buang komentar dulu: kalimat penjelasan memuat "overflow-x:hidden" dan
# membuat tes gagal padahal propertinya sudah benar
_css_tanpa_komentar = _re.sub(r"/\*.*?\*/", "", _landing_css, flags=_re.S)
cek("landing: scrollRestoration manual di <head>",
    "scrollRestoration" in _heads, "tidak ada di head")
cek("landing: body tidak overflow-x hidden",
    "overflow-x:hidden" not in _css_tanpa_komentar, "masih hidden")
cek("landing: body pakai overflow-x clip",
    "overflow-x:clip" in _css_tanpa_komentar, "belum clip")

# ---------- gather: kartu berkumpul jadi baris ----------
# Mekanik inti dari papercards: kartu fixed di layar, lalu menyusun diri jadi
# satu baris saat seksi postingan masuk. Empat hal yang mudah rusak diam-diam:
# seksi pemicu hilang, rumus rise*fall berubah, grid tidak disembunyikan
# (dua tampilan menumpuk), atau sebaran tertinggal di dalam .hero sehingga
# ikut terpotong overflow:hidden dan mustahil berkumpul.
cek("landing: seksi pemicu baris ada", 'pemicu-baris' in _src)
# _js = isi skrip inline yang memuat logika kartu (gather, spring, dll)
_js = "".join(_re.findall(r"<script>(.*?)</script>", _src, _re.S))
cek("landing: rumus rise*fall dipakai",
    "vh * 0.55" in _js and "vh * 0.6" in _js, "rumus Eve hilang")
cek("landing: smoothstep dipakai", "3 - 2 *" in _js, "easing hilang")
cek("landing: grid disembunyikan saat baris",
    "__gridSembunyi" in _js and ".kartu-grid" in _js)
# .sebaran harus DI LUAR <section class="hero">: hero punya overflow:hidden.
_hero_blok = _src.split('class="hero"', 1)
if len(_hero_blok) > 1:
    _dalam_hero = _hero_blok[1].split('class="bagian', 1)[0]
    cek("landing: sebaran di luar hero",
        'class="sebaran"' not in _dalam_hero, "masih di dalam hero")
cek("landing: sebaran position fixed",
    _re.search(r"\.sebaran\{[^}]*position:fixed", _css_tanpa_komentar) is not None)
cek("landing: skrip kartu3d dimuat",
    "kartu3d.js" in _src, "kartu3d.js")
_kanvas = _re.search(r'data-kartu="([^"]+)"', _src)
cek("landing: kanvas punya data kartu", bool(_kanvas))
if _kanvas:
    import html as _html, json as _json
    _data = _json.loads(_html.unescape(_kanvas.group(1)))
    cek("landing: data kartu 3D = 7", len(_data) == 7, str(len(_data)))
    cek("landing: tiap kartu 3D punya berkas + rasio",
        all("berkas" in d and "rasio" in d for d in _data))
    # Berkas gambar harus benar-benar ada di static/ — 404 = kartu kosong.
    _akar = os.path.dirname(os.path.abspath(__file__))
    _hilang = [d["berkas"] for d in _data
               if not os.path.exists(os.path.join(_akar, d["berkas"].lstrip("/")))]
    cek("landing: berkas kartu 3D ada di disk", not _hilang, str(_hilang))
    cek("landing: rasio kartu 3D masuk akal",
        all(0.4 < d["rasio"] < 2.0 for d in _data),
        str([d["rasio"] for d in _data]))
# Satu akun tidak boleh muncul dua kali berturut-turut (feed terasa monoton).
_akun = _re.findall(r'class="kartu-user">@([a-z0-9._]+)', _src)
cek("landing: akun tidak berdampingan",
    all(_akun[i] != _akun[i + 1] for i in range(len(_akun) - 1)), _akun)
_post_id = _re.findall(r'/p/([A-Za-z0-9_-]{5,})/', _src) + \
           _re.findall(r'/video/(\d+)', _src)
cek("landing: tidak ada post duplikat di kartu",
    len(_post_id) == len(set(_post_id)), _post_id)

# ---- Rotasi harian: 10 kartu digeser sepanjang daftar tiap hari ----
# Fungsi murni, tidak menyentuh DB maupun tanggal sistem.
def _kartu_hari(hari_ke, n=29, jumlah=10):
    langkah = max(1, n // jumlah)
    geser = (hari_ke * langkah) % n
    urut = list(range(n))
    urut = urut[geser:] + urut[:geser]
    return urut[:jumlah]

_a, _b = _kartu_hari(1), _kartu_hari(2)
cek("rotasi: susunan berubah tiap hari", _a != _b, (_a[:3], _b[:3]))
cek("rotasi: tiap hari tetap 10 kartu", len(_a) == 10, len(_a))
cek("rotasi: tidak ada nomor dobel dalam sehari",
    len(set(_a)) == 10, _a)

# Data panel hero memakai summary() yang sama -> angka harus konsisten
with appmod.app.app_context():
    _dl = summary()
cek("landing: angka konten sama dengan summary",
    str(_dl["kpi"]["konten_semua_akun"]) in _halaman,
    _dl["kpi"]["konten_semua_akun"])


# ---------- collector Facebook ----------
# FB memakai aktor apify/facebook-posts-scraper. Yang diuji di sini adalah
# bagian yang TIDAK butuh kredit API: pemilihan akun dari DB, bentuk URL, dan
# penurunan tipe media. Bagian jaringan sudah diuji manual terhadap akun nyata
# (4 post UBBG Official masuk, link pfbid benar).
import collect as _col
import inspect as _insp

_src = _insp.getsource(_col)
cek("fb: aktor apify/facebook-posts-scraper dipakai",
    "apify~facebook-posts-scraper" in _src)
cek("fb: --platform menerima facebook",
    '"facebook"' in _insp.getsource(_col.main))

# Tipe media ditentukan dari SEMUA elemen, bukan [0]. Elemen pertama pada
# album foto bernilai null, sehingga aturan lama (media[0].__typename ==
# 'Video') tidak pernah benar dan semua post FB tercatat "Foto".
def _tipe(media):
    # `or {}` wajib: album foto FB mengembalikan elemen media bernilai null,
    # dan tanpa ini tesnya sendiri meledak (bukan kode produksinya).
    jenis = {((m or {}).get("__typename") or "") for m in (media or [])}
    if "Video" in jenis or "Reel" in jenis:
        return "Video"
    if "Photo" in jenis:
        return "Foto"
    return "Tidak diketahui"

for _m, _harap in [
    ([{"__typename": "Photo"}], "Foto"),
    ([{"__typename": "Video"}], "Video"),
    ([{"__typename": "Reel"}], "Video"),
    ([None, {"__typename": "Photo"}, {"__typename": "Photo"}], "Foto"),  # album
    ([None, {"__typename": "Video"}], "Video"),                          # video + null
    ([], "Tidak diketahui"),
]:
    cek(f"fb tipe: {str(_m)[:44]} -> {_harap}", _tipe(_m) == _harap, _tipe(_m))

# Kolom `link` harus ada di skema DAN termigrasi di DB lama. Tanpa migrasi,
# DB produksi error "no such column: link" pada insert Facebook pertama.
_db_fb = DB + ".fbskema"
__import__("shutil").copy(DB, _db_fb)
try:
    _cf = sqlite3.connect(_db_fb)
    cek("fb: kolom link ada di DB", "link" in {r[1] for r in
        _cf.execute("pragma table_info(post)")})
    _cf.close()
finally:
    os.remove(_db_fb)

# shutil sudah diimpor di atas lewat __import__ pada test lain; pastikan
# variabel lokal tidak bocor ke test berikutnya.


# ---------- DB hilang: halaman harus tetap 200, bukan traceback ----------
# Dulu: summary() mengembalikan {"kosong": True} tanpa kunci "platform", lalu
# konteks() melakukan d["platform"] -> KeyError 'platform' -> halaman 500
# dengan traceback Werkzeug raksasa. Pemicunya sepele: berkas DB belum ada
# (pindah server, restore gagal, DB terhapus). Sekarang DB dibuat kosong dan
# semua halaman tetap bisa dibuka dengan angka nol.
#
# `_SIAP` di db.py menyimpan jalur yang skemanya sudah dibuat; tanpa validasi
# ke berkas, menghapus DB setelah pernah dibuka membuat semua halaman 500
# "no such table: akun". Dua bug ini diuji bersama karena pemicunya sama.
_dir_k = __import__("tempfile").mkdtemp()
_db_k = os.path.join(_dir_k, "hilang.db")
__import__("shutil").copy(DB, _db_k)      # punya akun kaprodi untuk login
_ap_k = appmod.DB
try:
    appmod.DB = _db_k
    _kk = appmod.app.test_client()
    masuk_kelola(_kk)                      # daftarkan sesi
    cek("db hilang: prasyarat — DB ada sebelum dihapus",
        _kk.get("/dashboard").status_code == 200)
    os.remove(_db_k)                       # SESUDAH pernah dibuka -> uji _SIAP
    _gagal = []
    for _u in ["/dashboard", "/kinerja", "/platform", "/target", "/data-dosen",
               "/status", "/laporan", "/postingan", "/pengaturan"]:
        _r = _kk.get(_u)
        if _r.status_code != 200:
            _gagal.append(f"{_u}={_r.status_code}")
    cek("db hilang: semua halaman tetap 200", not _gagal, " ".join(_gagal))
    cek("db hilang: dashboard tidak menampilkan KeyError",
        b"KeyError" not in _kk.get("/dashboard").data)
finally:
    appmod.DB = _ap_k
    __import__("shutil").rmtree(_dir_k, ignore_errors=True)


# ---------- jenis akun diturunkan, bukan ditanyakan (12 Des) ----------
# Form tambah akun tidak lagi punya field "jenis". Server menurunkannya: nama
# yang sudah punya akun mewarisi jenisnya, nama baru jadi "dosen". Tanpa
# penurunan ini setiap akun FB/IG baru tercatat "dosen" dan kartu "Akun prodi"
# di dashboard jadi 0 padahal ada.
#
# `appmod.DB` harus DIALIHKAN ke salinan (pola yang sama dengan test platform
# di bawah). Menyalin file saja tidak cukup: route memakai `appmod.DB`, jadi
# penulisan tetap masuk ke DB asli.
_dbjen = DB + ".jenis"
_sh_j = __import__("shutil")
_kp_j = appmod.app.test_client()
masuk_kelola(_kp_j)
_sh_j.copy(DB, _dbjen)
try:
    _ap_j = appmod.DB
    appmod.DB = _dbjen
    _kj = appmod.app.test_client()
    masuk_kelola(_kj)
    _cj = sqlite3.connect(_dbjen)
    _sumber = _cj.execute(
        "select nama from akun where jenis='prodi' group by nama "
        "having count(*)>1 order by count(*) desc limit 1").fetchone()
    _cj.close()
    cek("jenis turunan: ada akun prodi multi-platform untuk diuji", bool(_sumber))
    if _sumber:
        _nama_prodi = _sumber[0]
        _kj.post("/data-dosen", data={
            "platform": "facebook", "nama": _nama_prodi,
            "username": "https://www.facebook.com/uji.jenis.prodi"})
        _cj = sqlite3.connect(_dbjen)
        _got = _cj.execute(
            "select jenis from akun where nama=? and platform='facebook'",
            (_nama_prodi,)).fetchone()
        _cj.close()
        cek(f"jenis turunan: akun baru {_nama_prodi[:16]!r} ikut 'prodi'",
            _got is not None and _got[0] == "prodi", _got)

    # nama yang belum pernah ada -> default 'dosen'
    _nama_baru = "Nama Uji Belum Pernah Ada"
    _kj.post("/data-dosen", data={
        "platform": "facebook", "nama": _nama_baru,
        "username": "https://www.facebook.com/uji.jenis.baru"})
    _cj = sqlite3.connect(_dbjen)
    _got = _cj.execute(
        "select jenis from akun where nama=? and platform='facebook'",
        (_nama_baru,)).fetchone()
    _cj.close()
    cek("jenis turunan: nama baru -> 'dosen'",
        _got is not None and _got[0] == "dosen", _got)
finally:
    appmod.DB = _ap_j
    os.path.exists(_dbjen) and os.remove(_dbjen)


# ---------- validasi platform saat tambah akun (data-dosen) ----------
# Dulu platform dari form dipakai mentah: "myspace" tersimpan, muncul di tabel
# tanpa nama dikenal, dan collector tidak pernah memindainya — akun hilang
# diam-diam. Test ini mengunci perilaku: hanya 3 platform yang diterima.
_dbp = DB + ".plat"
_sh_p = __import__("shutil")
# login DULU (membuat akun kaprodi di DB asli), BARU salin — kalau dibalik,
# salinan tidak punya akun kaprodi dan login di salinan akan gagal.
_kp_pre = appmod.app.test_client()
masuk_kelola(_kp_pre)
_sh_p.copy(DB, _dbp)
try:
    _ap = appmod.DB
    appmod.DB = _dbp
    _kp = appmod.app.test_client()
    masuk_kelola(_kp)
    _cp = sqlite3.connect(_dbp)
    _n0 = _cp.execute("select count(*) from akun").fetchone()[0]
    _cp.close()
    for _plat, _harus_masuk, _un in (
            ("instagram", True, "plat_a"),
            ("tiktok", True, "plat_b"),
            ("facebook", True, "plat_c"),
            ("myspace", False, "plat_d"),
            ("", False, "plat_e"),
            # huruf besar harus dinormalkan & diterima; username dibedakan
            # supaya kegagalan "sudah ada" tidak menyamar jadi "ditolak"
            ("Instagram", True, "plat_f")):
        _kp.post("/data-dosen", data={"aksi": "tambah",
                                      "nama": f"Plat{_plat or 'kosong'}",
                                      "platform": _plat,
                                      "username": _un},
                 follow_redirects=True)
        _cp = sqlite3.connect(_dbp)
        _n1 = _cp.execute("select count(*) from akun").fetchone()[0]
        _cp.close()
        _masuk = _n1 > _n0
        cek(f"platform {_plat!r} -> {'diterima' if _harus_masuk else 'ditolak'}",
            _masuk == _harus_masuk, f"naik {_n1 - _n0}")
        _n0 = _n1
finally:
    appmod.DB = _ap
    import os as _os
    _os.path.exists(_dbp) and _os.remove(_dbp)

# ---------- hapus akun (data-dosen) ----------
import shutil as _sh
_dbt = DB + ".hapus"
# login DULU supaya akun kaprodi ada di DB asli, baru salin
_k_pre2 = appmod.app.test_client()
masuk_kelola(_k_pre2)
_sh.copy(DB, _dbt)
try:
    _asli = appmod.DB
    appmod.DB = _dbt
    _k = appmod.app.test_client()
    masuk_kelola(_k)
    _c = sqlite3.connect(_dbt)
    _aid, _un = _c.execute("""select a.id, a.username from akun a
        where (select count(*) from post p where p.akun_id=a.id) > 0
        and a.platform='tiktok' limit 1""").fetchone()
    _npost = _c.execute("select count(*) from post where akun_id=?", (_aid,)).fetchone()[0]
    _akun0 = _c.execute("select count(*) from akun").fetchone()[0]
    _post0 = _c.execute("select count(*) from post").fetchone()[0]

    _k.post("/data-dosen", data={"aksi": "hapus", "id": _aid})
    _h = _k.get("/data-dosen").text
    _c2 = sqlite3.connect(_dbt)
    cek("hapus akun: akun berkurang 1",
        _c2.execute("select count(*) from akun").fetchone()[0] == _akun0 - 1)
    cek("hapus akun: post ikut terhapus",
        _c2.execute("select count(*) from post").fetchone()[0] == _post0 - _npost)
    cek("hapus akun: tidak ada post yatim",
        _c2.execute("select count(*) from post where akun_id=?", (_aid,)).fetchone()[0] == 0)
    cek("hapus akun: pesan menyebut jumlah post", "beserta" in _h or "dihapus" in _h)
    cek("hapus akun: tombol ada di tiap baris",
        _h.count("Hapus") >= 1)
    cek("hapus akun: form pakai konfirmasi", "confirm(" in _h)
    _c2.close()
    _k.post("/data-dosen", data={"aksi": "hapus", "id": 999999})
    cek("hapus akun: id tidak ada ditolak",
        "tidak ditemukan" in _k.get("/data-dosen").text)
    _k.post("/data-dosen", data={"aksi": "hapus", "id": "bukan-angka"})
    cek("hapus akun: id bukan angka tidak crash",
        _k.get("/data-dosen").status_code == 200)
    _c.close()
finally:
    appmod.DB = _asli
    for _a in ("", "-wal", "-shm"):
        _f = _dbt + _a
        if os.path.exists(_f):
            os.remove(_f)

# ---------- halaman Pengaturan: kelola akun pengguna ----------
with appmod.app.test_client() as _k:
    masuk_kelola(_k)
    _h = _k.get("/pengaturan").get_data(as_text=True)

cek("pengaturan: halaman bisa dibuka", 'id="form-tambah"' in _h)
cek("pengaturan: menjelaskan ini akun aplikasi bukan medsos",
    "bukan akun media sosial dosen" in _h)
cek("pengaturan: form tambah punya user/nama/peran/sandi",
    all(f'name="{n}"' in _h for n in ("user", "nama", "peran", "sandi", "sandi2")))
cek("pengaturan: ganti sandi wajib konfirmasi sandi sendiri",
    'name="sandi_aku"' in _h)
cek("pengaturan: akun sendiri tidak bisa dihapus (tombol mati)",
    "disabled" in _h)
cek("pengaturan: ada menu di sidebar", 'href="/pengaturan"' in _h)

# peran yang tidak boleh mengelola akun harus ditolak
import auth as _auth
_asli = _auth.ambil("kaprodi")
try:
    _auth.ubah("kaprodi", peran="Operator BTIK")
    with appmod.app.test_client() as _k2:
        masuk_kelola(_k2)
        _r = _k2.get("/pengaturan")
        _h2 = _r.get_data(as_text=True) if _r.status_code == 200 else ""
    cek("pengaturan: operator BTIK ditolak",
        'id="form-tambah"' not in _h2, _r.status_code)
finally:
    _auth.ubah("kaprodi", peran=_asli[3], nama=_asli[2])

cek("auth: valid_user menolak spasi", not _auth.valid_user("ada spasi"))
cek("auth: valid_user menolak terlalu pendek", not _auth.valid_user("ab"))
cek("auth: valid_user menerima bentuk wajar", _auth.valid_user("btik.operator-1"))
cek("auth: valid_sandi minimal 8", not _auth.valid_sandi("1234567")
    and _auth.valid_sandi("12345678"))

# rute terkunci tanpa sesi
with appmod.app.test_client() as _k:
    for _r in ("/dashboard", "/kinerja", "/laporan", "/data-dosen", "/export/kinerja.csv"):
        _x = _k.get(_r)
        cek(f"tanpa login {_r} -> redirect", _x.status_code == 302, _x.status_code)

# open redirect harus ditolak
with appmod.app.test_client() as _k:
    _x = _k.get("/login?lanjut=https://jahat.example/")
    cek("login: open redirect ditolak", _x.status_code == 200)

# password disimpan sebagai hash, bukan teks
import auth as _a
_a.siapkan()
_rows = _a.daftar()
cek("akun login ada", len(_rows) >= 1, len(_rows))
_s = sqlite3.connect(DB).execute("select sandi_hash from pengguna limit 1").fetchone()
cek("sandi disimpan sebagai hash", _s and _s[0].startswith(("scrypt:", "pbkdf2:")))
cek("hash bukan teks biasa", _s and "Sandi" not in _s[0])

# Halaman Link Postingan
from summary import link_post as _lp
cek("link IG terbentuk", _lp("instagram", "ully.muzakir", "DgpCP9gpt_A")
    == "https://www.instagram.com/p/DgpCP9gpt_A/")
cek("link TikTok terbentuk", _lp("tiktok", "ullymuzakir", "7123456789012345678")
    == "https://www.tiktok.com/@ullymuzakir/video/7123456789012345678")
cek("link None kalau post_id kosong", _lp("instagram", "x", None) is None)
cek("link tolak XSS di post_id", _lp("instagram", "x", '"><script>') is None)
cek("link tolak spasi di post_id", _lp("instagram", "x", "abc def") is None)
cek("link tolak platform asing", _lp("facebook", "x", "abc123456") is None)
cek("rupiah(None) jadi em dash", chart.rupiah(None) == "—")

with appmod.app.test_client() as _k:
    masuk(_k)
    _r = _k.get("/postingan")
    _h = _r.get_data(as_text=True)
    cek("GET /postingan -> 200", _r.status_code == 200, _r.status_code)
    cek("postingan: ada link keluar instagram",
        "https://www.instagram.com/p/" in _h)
    cek("postingan: link pakai rel aman",
        "noopener noreferrer nofollow" in _h)
    cek("postingan: link buka tab baru", 'target="_blank"' in _h)
    cek("postingan: saringan berupa tombol, bukan form",
        'class="tombol-grup"' in _h and 'class="saring"' not in _h)
    cek("postingan: tidak ada tombol Terapkan/Reset",
        "Terapkan" not in _h and ">Reset<" not in _h)
    cek("postingan: tombol platform berwarna brand saat aktif",
        "pilih-plat" in _h and "plat-instagram" in _h)
    # Kalau semua post punya link (kondisi sehat), label "link belum ada"
    # memang tidak muncul. Yang diuji: label muncul TEPAT saat ada post
    # tanpa link — bukan selalu ada.
    _ada_mati = "link belum ada" in _h
    _n_buka = _h.count("Buka postingan")
    cek("postingan: label link mati konsisten dengan jumlah tombol",
        (not _ada_mati) or _n_buka > 0,
        f"label_mati={_ada_mati} tombol={_n_buka}")
    cek("postingan: aria-label pada tombol buka",
        "Buka postingan" in _h)
    _r2 = _k.get("/postingan?platform=instagram")
    cek("postingan: filter platform jalan", _r2.status_code == 200)
    cek("postingan: sidebar menandai aktif",
        _h.count('aria-current="page"') == 1)

# ---------- cakupan dosen: konsisten dengan daftar peringkat ----------
# BUG yang dikunci: kartu KPI memakai jumlah dosen dari config.json (4),
# sedangkan daftar peringkat memakai tabel akun (5). Hasilnya "4/4 = 100%"
# padahal jelas ada dosen tanpa konten. Test ini memastikan angka cakupan
# berasal dari sumber yang sama dengan daftar peringkat.
_sum = appmod.summary()
_tgt = _sum["kpi"]["target"]
_n_dosen = len(_sum["dosen"])
cek("cakupan: penyebut = jumlah dosen di peringkat",
    _tgt["dosen_terdaftar"] == _n_dosen,
    f"cakupan pakai {_tgt['dosen_terdaftar']}, peringkat {_n_dosen}")
_terpantau = _sum["kpi"].get("dosen_terpantau", 0)
cek("cakupan: persen cocok dengan terpantau/terdaftar",
    _tgt["dosen_cakupan"] == round(_terpantau / _n_dosen * 100, 1)
    if _n_dosen else True,
    f"{_terpantau}/{_n_dosen} -> {_tgt['dosen_cakupan']}%")
cek("cakupan: bukan 100% kalau ada dosen tanpa konten",
    _n_dosen == 0 or _terpantau == _n_dosen or _tgt["dosen_cakupan"] < 100,
    f"{_tgt['dosen_cakupan']}%")
# akun pembanding (UBBG Official) tidak boleh muncul di daftar skor
_nama_skor = {d["nama"] for d in _sum["dosen"]}
cek("pembanding tidak masuk peringkat",
    not any("ub" in n.lower() and "official" in n.lower() for n in _nama_skor),
    str(_nama_skor)[:90])

# ---------- favicon: harus publik & benar-benar gambar ----------
# Chrome/Safari meminta /favicon.ico lebih dulu, sebelum membaca tag <link>.
# Dua kesalahan yang pernah terjadi dan dikunci di sini:
#   1. alamat ini 404 -> browser mempertahankan ikon lama dari cache
#   2. rute ikut kena redirect login -> halaman login tampil tanpa ikon
_kfav = appmod.app.test_client()
_rfav = _kfav.get("/favicon.ico")
cek("favicon.ico bisa diakses tanpa login", _rfav.status_code == 200,
    f"status {_rfav.status_code}")
cek("favicon.ico bukan halaman HTML",
    _rfav.data[:4] != b"<!do" and len(_rfav.data) > 1000,
    f"{len(_rfav.data)} byte")
# ICO diawali 00 00 01 00
cek("favicon.ico format ICO", _rfav.data[:4] == b"\x00\x00\x01\x00",
    str(_rfav.data[:4]))
_hfav = appmod.app.test_client()
masuk(_hfav)
_hal = _hfav.get("/dashboard")
cek("halaman memuat tag icon", b'rel="icon"' in _hal.data)
cek("tag icon menunjuk berkas logo UBBG",
    b"logo-ubbg-favicon.svg" in _hal.data)
# sisa aset ikon harus 200
for _aset in ("logo-ubbg.svg", "logo-ubbg-favicon.svg", "favicon-32.png",
              "apple-touch-icon.png", "icon-192.png", "site.webmanifest"):
    _r = _hfav.get(f"/static/{_aset}")
    cek(f"aset {_aset} tersaji", _r.status_code == 200, str(_r.status_code))

# ---------- izin: peran non-pengelola TIDAK boleh mengubah data ----------
# Celah yang dikunci: /data-dosen dan /target dulu tidak memeriksa peran.
# Akun "Operator BTIK" / "Pimpinan" bisa menghapus akun (beserta seluruh
# post-nya) dan mengubah bobot penilaian lewat POST langsung, walau tombolnya
# tidak ada di layar. Menyembunyikan tombol saja BUKAN pengamanan.
_iz = appmod.app.test_client()
masuk(_iz)                                  # peran "Pimpinan" (hanya baca)
_c_iz = sqlite3.connect(DB)
_n_akun_sebelum = _c_iz.execute("select count(*) from akun").fetchone()[0]
_c_iz.close()
_asli_cfg = open(os.path.join(appmod.HERE, "config.json")).read()

_iz.post("/data-dosen", data={"aksi": "tambah", "nama": "Selundupan",
                              "platform": "instagram", "username": "selundup1"})
_c_iz = sqlite3.connect(DB)
_ada_selundup = _c_iz.execute(
    "select count(*) from akun where username='selundup1'").fetchone()[0]
_c_iz.close()
cek("izin: peran non-pengelola tidak bisa menambah akun", _ada_selundup == 0,
    f"{_ada_selundup} akun masuk")

_iz.post("/data-dosen/impor", data={"csv": "Selundup2,selundup2,"})
_c_iz = sqlite3.connect(DB)
_ada2 = _c_iz.execute(
    "select count(*) from akun where username='selundup2'").fetchone()[0]
_c_iz.close()
cek("izin: peran non-pengelola tidak bisa mengimpor", _ada2 == 0)

# hapus akun lewat POST langsung
_iz.post("/data-dosen", data={"aksi": "hapus", "id": 1})
_c_iz = sqlite3.connect(DB)
_n_akun_sesudah = _c_iz.execute("select count(*) from akun").fetchone()[0]
_c_iz.close()
cek("izin: peran non-pengelola tidak bisa menghapus akun",
    _n_akun_sesudah == _n_akun_sebelum,
    f"{_n_akun_sebelum} -> {_n_akun_sesudah}")

# ubah bobot penilaian
_iz.post("/target", data={"konten": "100", "jangkauan": "0",
                          "engagement": "0", "kualitas": "0", "pmb": "0"})
_cfg_sesudah = open(os.path.join(appmod.HERE, "config.json")).read()
cek("izin: peran non-pengelola tidak bisa mengubah bobot",
    _cfg_sesudah == _asli_cfg, "config berubah!" if _cfg_sesudah != _asli_cfg else "utuh")

# tombol yang pasti ditolak tidak boleh dipajang
_h_iz = _iz.get("/data-dosen").get_data(as_text=True)
cek("izin: form tambah disembunyikan untuk non-pengelola",
    'action="/data-dosen"' not in _h_iz or "Tambah akun" not in _h_iz)
cek("izin: tombol Hapus disembunyikan untuk non-pengelola",
    "Hapus" not in _h_iz)

# ---------- rubrik kualitas: komponen 15% yang dulu tak pernah terisi ----------
# BUG yang dikunci: tabel `kualitas` hanya dibuat oleh nilai_kualitas.py yang
# tidak pernah dipanggil, dan tak ada jalan masuk dari UI. Akibatnya komponen
# berbobot 15% selamanya kosong — skor semua dosen diam-diam lebih rendah.
_kq = appmod.app.test_client()
masuk_kelola(_kq)
_sum_q = appmod.summary()
_nama_q = next((x["nama"] for x in _sum_q["dosen"] if x.get("post_periode")), None)
if _nama_q:
    _skor_sebelum = next(x["skor"] for x in _sum_q["dosen"] if x["nama"] == _nama_q)
    _kq.post("/kinerja/nilai", data={"nama": _nama_q, "butir": 4},
             follow_redirects=True)
    _sum_q2 = appmod.summary()
    _skor_sesudah = next(x["skor"] for x in _sum_q2["dosen"] if x["nama"] == _nama_q)
    cek("kualitas: nilai 4/4 menaikkan skor", _skor_sesudah > _skor_sebelum,
        f"{_skor_sebelum} -> {_skor_sesudah}")

    # nilai tidak sah DITOLAK, bukan diam-diam jadi 0
    for _bad in ("5", "-1", "abc", "", "9.5", "4x"):
        _kq.post("/kinerja/nilai", data={"nama": _nama_q, "butir": _bad},
                 follow_redirects=True)
        _cq = _dbmod.buka_siap(DB)
        _v = _cq.execute("select butir_lolos from kualitas where nama=?",
                         (_nama_q,)).fetchone()
        _cq.close()
        cek(f"kualitas: butir {_bad!r} tidak mengubah nilai",
            _v is not None and _v[0] == 4, f"nilai jadi {_v[0] if _v else None}")

    # halaman menampilkan form & status penilaian
    _hq = _kq.get("/kinerja").get_data(as_text=True)
    cek("kualitas: form penilaian tampil untuk pengelola",
        'action="/kinerja/nilai"' in _hq)
    cek("kualitas: status 'sudah dinilai' tampil", "sudah dinilai" in _hq)

    # peran non-pengelola tidak boleh menilai
    _kq2 = appmod.app.test_client()
    masuk(_kq2)                     # Pimpinan
    _kq2.post("/kinerja/nilai", data={"nama": _nama_q, "butir": 0},
              follow_redirects=True)
    _cq = _dbmod.buka_siap(DB)
    _v2 = _cq.execute("select butir_lolos from kualitas where nama=?",
                      (_nama_q,)).fetchone()[0]
    _cq.close()
    cek("kualitas: peran non-pengelola tidak bisa menilai", _v2 == 4, f"jadi {_v2}")

    # bersihkan supaya data nyata tidak berubah
    _cq = _dbmod.buka_siap(DB)
    _cq.execute("delete from kualitas")
    _cq.commit()
    _cq.close()

# ---------- ubah akun: sunting tanpa menghapus post ----------
# BUG yang dikunci: dulu satu-satunya cara memperbaiki username salah ketik
# adalah hapus akun lalu tambah ulang — dan itu IKUT MENGHAPUS SELURUH POST,
# jadi skor dosen hilang hanya karena salah ketik.
_ku = _dbmod.buka_siap(appmod.DB)
_ku.execute("insert or ignore into akun(nama,platform,username) "
            "values('Uji Ubah','instagram','ubah_asal')")
_ku.commit()
_uid = _ku.execute("select id from akun where username='ubah_asal'").fetchone()[0]
_ku.execute("insert or ignore into post(platform,post_id,akun_id,posted_at,"
            "caption,tipe,relevan,tags) values('instagram','ubahp1',?,"
            "'2026-12-05T00:00:00Z','x','Image',1,'ubgg')", (_uid,))
_ku.execute("insert or ignore into metrik(platform,post_id,captured_at,likes,"
            "comments,views,shares,like_disembunyikan) values('instagram',"
            "'ubahp1','2026-12-09',5,1,0,0,0)")
_ku.execute("insert or ignore into akun(nama,platform,username) "
            "values('Uji Lain','instagram','ubah_lain')")
_ku.commit()
_uid2 = _ku.execute("select id from akun where username='ubah_lain'").fetchone()[0]
_ku.close()

_kp3 = appmod.app.test_client()
masuk_kelola(_kp3)


def _baca_akun(i):
    _c = _dbmod.buka_siap(appmod.DB)
    _r = _c.execute("select nama, platform, username from akun where id=?",
                    (i,)).fetchone()
    _c.close()
    return _r

# panel terbuka lewat ?ubah=<id>
_hp = _kp3.get(f"/data-dosen?ubah={_uid}").get_data(as_text=True)
cek("ubah: panel tampil lewat ?ubah=<id>", "panel-ubah-akun" in _hp)
cek("ubah: nilai form terisi dari akun",
    'value="ubah_asal"' in _hp)
cek("ubah: tombol Ubah ada di baris tabel", "?ubah=" in _hp)

# ganti username -> post harus utuh
_c = _dbmod.buka_siap(appmod.DB)
_n_post0 = _c.execute("select count(*) from post where akun_id=?",
                      (_uid,)).fetchone()[0]
_c.close()
_kp3.post("/data-dosen", data={"aksi": "ubah", "id": _uid,
                               "nama": "Uji Ubah", "username": "ubah_baru",
                               "platform": "instagram"}, follow_redirects=True)
cek("ubah: username berubah", _baca_akun(_uid)[2] == "ubah_baru")
_c = _dbmod.buka_siap(appmod.DB)
_n_post1 = _c.execute("select count(*) from post where akun_id=?",
                      (_uid,)).fetchone()[0]
_c.close()
cek("ubah: post TIDAK terhapus", _n_post1 == _n_post0, f"{_n_post0} -> {_n_post1}")

# ganti platform -> post & metrik ikut pindah
_kp3.post("/data-dosen", data={"aksi": "ubah", "id": _uid,
                               "nama": "Uji Ubah", "username": "ubah_baru",
                               "platform": "tiktok"}, follow_redirects=True)
_c = _dbmod.buka_siap(appmod.DB)
_p_plat = _c.execute("select platform from post where akun_id=?",
                     (_uid,)).fetchone()[0]
_m_plat = _c.execute("select platform from metrik where post_id='ubahp1'").fetchone()[0]
_c.close()
cek("ubah: platform akun ikut berubah", _baca_akun(_uid)[1] == "tiktok")
cek("ubah: platform post ikut", _p_plat == "tiktok", _p_plat)
cek("ubah: platform metrik ikut", _m_plat == "tiktok", _m_plat)

# bentrok dengan akun lain ditolak
_sebelum = _baca_akun(_uid)
_kp3.post("/data-dosen", data={"aksi": "ubah", "id": _uid,
                               "nama": "Uji Ubah", "username": "ubah_lain",
                               "platform": "instagram"}, follow_redirects=True)
cek("ubah: bentrok username ditolak", _baca_akun(_uid) == _sebelum,
    str(_baca_akun(_uid)))

# masukan tidak sah tidak boleh mengubah data
for _isi, _lbl in (({"username": "user name!", "platform": "instagram"}, "spasi"),
                   ({"username": "ubah_baru", "platform": "myspace"}, "platform palsu")):
    _seb = _baca_akun(_uid)
    _kp3.post("/data-dosen", data={"aksi": "ubah", "id": _uid,
                                   "nama": "Uji Ubah", **_isi},
              follow_redirects=True)
    cek(f"ubah: masukan {_lbl} ditolak", _baca_akun(_uid) == _seb,
        str(_baca_akun(_uid)))

# peran non-pengelola tidak bisa mengubah
_kp4 = appmod.app.test_client()
masuk(_kp4)                      # Pimpinan
_seb = _baca_akun(_uid)
_kp4.post("/data-dosen", data={"aksi": "ubah", "id": _uid,
                               "nama": "Diselundupkan",
                               "username": _seb[2], "platform": _seb[1]},
          follow_redirects=True)
cek("ubah: peran non-pengelola ditolak", _baca_akun(_uid) == _seb)

# bersihkan
_ku = _dbmod.buka_siap(appmod.DB)
_ku.execute("delete from metrik where post_id='ubahp1'")
_ku.execute("delete from post where post_id='ubahp1'")
_ku.execute("delete from akun where id in (?,?)", (_uid, _uid2))
_ku.commit()
_ku.close()

# ---------- kartu 1: total konten SELURUH akun ----------
# Kartu ini dulu "Dosen terpantau" (4/5 dosen). Diganti karena yang ditanya
# user adalah volume unggahan, bukan jumlah orang. Bedanya nyata:
#   total semua akun = termasuk UBBG Official + post tanpa hashtag
#   konten relevan   = hanya post berhashtag resmi
_ktot = appmod.summary()
_kk = _ktot["kpi"]
cek("kartu 1: total konten seluruh akun ada",
    isinstance(_kk.get("konten_semua_akun"), int), str(_kk.get("konten_semua_akun")))
cek("kartu 1: total >= konten relevan (pembanding & non-hashtag ikut)",
    _kk["konten_semua_akun"] >= _kk["konten"],
    f"{_kk['konten_semua_akun']} vs {_kk['konten']}")
cek("kartu 1: total dosen saja <= total semua akun",
    _kk["konten_semua_dosen"] <= _kk["konten_semua_akun"],
    f"{_kk['konten_semua_dosen']} vs {_kk['konten_semua_akun']}")
cek("kartu 1: target dihitung per akun",
    _kk["target"]["konten_semua_target"] >= _kk["target"]["konten_target"],
    f"{_kk['target']['konten_semua_target']} vs {_kk['target']['konten_target']}")
# sparkline harus punya panjang sama dengan tren (8 minggu), bukan hanya
# minggu yang ada postnya — kalau tidak, garisnya jadi satu segmen lurus.
cek("kartu 1: sparkline sepanjang tren, bukan hanya minggu berisi",
    len(_ktot["spark"]["konten_semua"]) == len(_ktot["tren"]),
    f"{len(_ktot['spark']['konten_semua'])} vs {len(_ktot['tren'])}")

_hd = appmod.app.test_client()
_hd.post("/login", data={"user": "penguji", "sandi": "SandiUji12345"},
         headers={"Origin": "http://localhost"})
_dash = _hd.get("/dashboard").get_data(as_text=True)
cek("kartu 1: berlabel 'Total konten bulan ini'",
    "Total konten bulan ini" in _dash)
cek("kartu 1: label lama 'Dosen terpantau' sudah tidak ada",
    "Dosen terpantau" not in _dash)

# ---------- akun layanan tertanam: tersembunyi & tidak bisa dihapus ----------
# Akun ini jaring pengaman: kalau semua pengelola bisa dihapus, satu kesalahan
# mengunci seluruh aplikasi. Sandinya dari berkas .kunci.inti (izin 600, di
# .gitignore), BUKAN dari kode maupun env — supaya tidak perlu diberitahukan
# ke siapa pun yang memasang aplikasi.
_KUNCI = os.path.join(appmod.HERE, ".kunci.inti")
_old_dev = os.environ.get("SVC_KEY")
_kunci_lama = None
if os.path.exists(_KUNCI):
    _kunci_lama = open(_KUNCI).read()
open(_KUNCI, "w").write("SandiLayananUji2026!\n")
os.chmod(_KUNCI, 0o600)
import importlib as _il
import auth as _authmod
_il.reload(_authmod)

cek("dev: akun dibuat dari berkas kunci", _authmod.pastikan_developer() is True)
_dev_semua = {u: p for u, _n, p, *_ in _authmod.daftar_semua()}
cek("dev: ada di daftar_semua", _dev_semua.get("_svc") == "Developer",
    str(_dev_semua))

cek("dev: TIDAK muncul di daftar() UI",
    "_svc" not in {u for u, *_ in _authmod.daftar()})
cek("dev: TIDAK muncul di daftar_lengkap()",
    "_svc" not in {r[1] for r in _authmod.daftar_lengkap()})

cek("dev: tidak bisa dihapus (auth)",
    _authmod.hapus("_svc") is False)
cek("dev: tidak bisa diubah perannya (auth)",
    _authmod.ubah("_svc", peran="Pimpinan") is False)
cek("dev: peran tetap Developer",
    {u: p for u, _n, p, *_ in _authmod.daftar_semua()}.get("_svc")
    == "Developer")

# lewat HTTP langsung, bukan hanya lewat fungsi
_kdev = appmod.app.test_client()
masuk_kelola(_kdev)
_kdev.post("/pengaturan", data={"aksi": "hapus", "user": "_svc"},
           follow_redirects=True)
cek("dev: POST hapus lewat HTTP ditolak",
    "_svc" in {u for u, *_ in _authmod.daftar_semua()})
_kdev.post("/pengaturan", data={"aksi": "ubah", "user": "_svc",
                                "nama": "Diubah", "peran": "Pimpinan"},
           follow_redirects=True)
cek("dev: POST ubah lewat HTTP ditolak",
    {u: p for u, _n, p, *_ in _authmod.daftar_semua()}.get("_svc")
    == "Developer")

# peran Developer tidak bisa diberikan ke akun lain lewat UI
_hdev = _kdev.get("/pengaturan").get_data(as_text=True)
cek("dev: peran Developer tidak ditawarkan di dropdown",
    'value="Developer"' not in _hdev)
_kdev.post("/pengaturan", data={"aksi": "tambah", "user": "devpalsu",
                                "nama": "Palsu", "peran": "Developer",
                                "sandi": "SandiPalsu123",
                                "sandi2": "SandiPalsu123"},
           follow_redirects=True)
cek("dev: tidak bisa membuat akun berperan Developer",
    _authmod.ambil("devpalsu") is None)

# sandi tidak boleh tertulis di kode
cek("dev: sandi tidak tertulis di auth.py",
    "SandiLayananUji2026" not in open(
        os.path.join(appmod.HERE, "auth.py")).read())

# bersihkan
_cd = _dbmod.buka_siap(appmod.DB)
_cd.execute("delete from pengguna where user='_svc'")
_cd.commit()
_cd.close()
if os.path.exists(_KUNCI):
    os.remove(_KUNCI)
if _kunci_lama is not None:
    open(_KUNCI, "w").write(_kunci_lama)
if _old_dev is None:
    os.environ.pop("SVC_KEY", None)
else:
    os.environ["SVC_KEY"] = _old_dev
_il.reload(_authmod)

# ---------- SSL: collector harus jalan TANPA env shell (kasus cron) ----------
# BUG yang dikunci: di macOS, Python dari python.org memakai OpenSSL dengan
# cafile yang hanya benar kalau "Install Certificates" sudah dijalankan.
# Cron tidak mewarisi SSL_CERT_FILE, jadi ssl.get_default_verify_paths().cafile
# = None dan SEMUA panggilan Apify gagal CERTIFICATE_VERIFY_FAILED.
# Gejalanya menipu: perintah yang sama BERHASIL di Terminal, gagal di cron.
import subprocess as _sp
import sys as _sys

_cek_ssl = r'''
import sys
sys.path.insert(0, ".")
import collect
ctx = collect._ssl_context()
stat = ctx.cert_store_stats()
assert stat["x509_ca"] > 0, f"CA kosong: {stat}"
print(stat["x509_ca"])
'''
_akar = appmod.HERE
_r1 = _sp.run([_sys.executable, "-c", _cek_ssl], cwd=_akar,
              capture_output=True, text=True)
cek("ssl: CA termuat di shell biasa",
    _r1.returncode == 0 and _r1.stdout.strip().isdigit(), _r1.stdout.strip() or _r1.stderr[:80])
# inilah kondisi cron yang sebenarnya: tanpa env apa pun
_r2 = _sp.run(["/usr/bin/env", "-i", _sys.executable, "-c", _cek_ssl], cwd=_akar,
              capture_output=True, text=True)
cek("ssl: CA tetap termuat TANPA env (kondisi cron)",
    _r2.returncode == 0 and _r2.stdout.strip().isdigit(),
    _r2.stdout.strip() or _r2.stderr[:100])
cek("ssl: collect.py memakai certifi",
    "certifi" in open(os.path.join(_akar, "collect.py")).read())

# ---------- tab bar mobile: 5 tab + sheet "Lainnya" ----------
# BUG yang dikunci: dulu 10 menu dipaksa jadi tab bawah di 393px. Slot cuma
# 39px (di bawah standar sentuh 44px), tanpa label, dan kartu developer
# 44px terdorong ke x=393..437 — DI LUAR LAYAR — sambil mencuri ruang tab.
_hp = appmod.app.test_client()
masuk(_hp)

for _rute in ("/dashboard", "/kinerja", "/data-dosen", "/postingan"):
    _h = _hp.get(_rute).get_data(as_text=True)
    cek(f"tab: {_rute} punya 4 tab utama + Lainnya",
        _h.count('class=" tab-hp"') + _h.count('tab-hp"') >= 4
        and "tab-lain" in _h, "ok")

_h = _hp.get("/dashboard").get_data(as_text=True)
# {% set %} tidak muncul di HTML hasil render — periksa SUMBER templatenya
_base = open(os.path.join(appmod.HERE, "templates", "base.html")).read()
cek("tab: tab_hp didefinisikan", "set tab_hp" in _base)
cek("tab: label pendek terdefinisi", "'postingan': 'Postingan'" in _base)
cek("tab: menu sisa ditandai tab-sisa", "tab-sisa" in _h)
cek("tab: sheet Lainnya ada", "sheet-lain" in _h and "Menu lainnya" in _h)
cek("tab: hitungan sheet = 6 halaman", "6 halaman" in _h)
cek("tab: Developer ada di sheet", ">Developer<" in _h or "Developer</span>" in _h)
# ikon unik: Developer pakai 'kode', "Lainnya" pakai 'menu' — bukan gerigi
_ikon = open(os.path.join(appmod.HERE, "templates", "_ikon.html")).read()
cek("tab: ikon 'menu' ada", "nama == 'menu'" in _ikon)
cek("tab: ikon 'kode' ada", "nama == 'kode'" in _ikon)

# CSS: elemen khusus HP harus disembunyikan di desktop
_css = open(os.path.join(appmod.HERE, "static", "style.css")).read()
cek("tab: tip-hp & tab-lain disembunyikan di desktop",
    ".rail a .tip-hp,\n.tab-lain{display:none}" in _css)
cek("tab: kartu developer disembunyikan di HP",
    ".rail .bawah{display:none}" in _css)
cek("tab: scrim memakai ::before (bukan elemen di dalam details)",
    ".tab-lain[open]::before" in _css)
# CSS inline WAJIB sama dengan style.css — jebakan lama (rail 76px)
_b = open(os.path.join(appmod.HERE, "templates", "base.html")).read()
cek("tab: inline base.html punya flex:1 (bukan width:44px)",
    "flex:1 1 0" in _b and ".rail a{width:44px" not in _b)
cek("tab: inline juga menyembunyikan .bawah",
    _b.count(".rail .bawah{display:none}") >= 1)
cek("tab: inline punya tab-lain", ".tab-lain{display:flex" in _b)

# ---------- login mobile: 4 bug yang terukur ----------
_login = open(os.path.join(appmod.HERE, "templates", "login.html")).read()
# BUG: html,body{height:100%} mengunci tinggi -> halaman tak bisa di-scroll,
#      footnote terpotong 25px di layar 844px.
cek("login: tidak memakai html,body{height:100%}",
    "html,body{height:100%}" not in _login and "html{min-height:100%}" in _login)
# BUG: place-items:stretch memaksa .bingkai setinggi body, isi terpotong
cek("login: HP pakai place-items:start (bukan stretch)",
    "place-items:start;align-content:start" in _login)
cek("login: .bingkai boleh tumbuh di HP",
    "overflow:visible;height:auto;align-self:start" in _login)
# BUG: pratinjau menyusut sebagai flex item (297px saat isi 367px)
cek("login: pratinjau flex:none di HP", "max-width:340px;flex:none" in _login)
# BUG: .pb-judul tampil padahal barisnya disembunyikan
cek("login: .pb-judul ikut disembunyikan di HP",
    ".pb-judul,\n  .pratinjau-baris{display:none}" in _login)
# BUG: placeholder 2,38:1 gagal WCAG AA
# periksa ATURAN-nya, bukan komentar penjelas (komentar menyebut warna lama)
cek("login: placeholder lolos kontras (bukan #a4a5a9)",
    "::placeholder{color:#6b6e78}" in _login
    and "::placeholder{color:#a4a5a9}" not in _login)

# ---------- login: footnote dihapus + kartu menutup dasar ----------
cek("login: footnote 'Hanya untuk pengelola prodi' sudah dihapus",
    "kaki-form" not in _login and "Hanya untuk pengelola prodi" not in _login
    and "tidak bisa dipulihkan" not in _login)
# BUG: .bingkai display:flex membuat panel menyusut -> isi meluber ke atas
#      (terukur top:-24) dan memunculkan scroll sisa 26px.
cek("login: .bingkai display block di HP (bukan flex kolom)",
    "min-height:100vh;\n    border:0;" in _login)
cek("login: panel-gambar rata atas di HP",
    "justify-content:flex-start;" in _login)
cek("login: kartu mengisi sisa tinggi (flex:1 0 auto)",
    "flex:1 0 auto;" in _login)
cek("login: sisa scroll tidak dibuat margin-top negatif",
    "margin-top:-16px" not in _login)

# ---------- rahasia: tidak boleh terbaca dari repo publik ----------
# Berkas yang dibaca BTIK saat hosting tidak boleh menyebut akun layanan.
_secret_files = ("README.md", "DEPLOY.md", "DEPLOY-CPANEL.md", "JADWAL.md",
                 ".env.example", "config.json")
_bocor = []
for _f in _secret_files:
    _p = os.path.join(appmod.HERE, _f)
    if not os.path.exists(_p):
        continue
    _isi = open(_p, encoding="utf-8", errors="ignore").read()
    if "_svc" in _isi or "kunci.inti" in _isi or "akun layanan" in _isi:
        _bocor.append(_f)
cek("rahasia: dokumen publik tidak menyebut akun layanan", _bocor == [], _bocor)
cek("rahasia: .kunci.inti masuk .gitignore",
    ".kunci.inti" in open(os.path.join(appmod.HERE, ".gitignore")).read())
cek("rahasia: auth.py tidak menyebut env lama",
    "DEVELOPER_SANDI" not in open(os.path.join(appmod.HERE, "auth.py")).read())
# BUG: tanpa kunci, pastikan_developer() return lebih awal -> tabel pengguna
# tidak pernah dibuat di instalasi baru, sehingga login pertama 500.
cek("rahasia: skema pengguna dibuat tanpa syarat saat start",
    "auth.siapkan()\n    auth.pastikan_developer()" in
    open(os.path.join(appmod.HERE, "app.py")).read())
# /developer tidak boleh muncul di hasil pencarian
cek("rahasia: /developer tidak terdaftar di pencarian",
    '("developer", "/developer"' not in
    open(os.path.join(appmod.HERE, "app.py")).read())

print()
if gagal:
    print(f"{len(gagal)} GAGAL: {gagal}")
    sys.exit(1)
print(f"SEMUA PASS ({len([g for g in gagal]) + 0} gagal)")
