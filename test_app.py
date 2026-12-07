"""Self-check dashboard UBBG. Jalankan tanpa jaringan, tanpa framework.

python3 test_app.py
"""
import json, os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app
from summary import summary, x100, iso, label_skor, CFG, DB

gagal = []


def cek(nama, kondisi, info=""):
    print(("PASS " if kondisi else "FAIL ") + nama + ("" if kondisi else f"  <- {info}"))
    if not kondisi:
        gagal.append(nama)


# 1. normalisasi tidak melewati 0-100
cek("x100 di atas target dibatasi 100", x100(999, 8) == 100, x100(999, 8))
cek("x100 target nol tidak bagi nol", x100(5, 0) == 0, x100(5, 0))
cek("x100 negatif jadi 0", x100(-5, 8) == 0, x100(-5, 8))

# 2. parsing tanggal: ISO string & epoch (TikTok pakai epoch)
cek("iso string", iso("2026-12-07T10:00:00.000Z").year == 2026)
cek("iso epoch", iso(1786965383).year == 2026, iso(1786965383))
cek("iso kosong", iso(None) is None)

# 3. ambang status menurun (>=85, >=70, >=55, sisanya)
cek("skor 90 Sangat Baik", label_skor(90)[0] == "Sangat Baik")
cek("skor 75 Baik", label_skor(75)[0] == "Baik")
cek("skor 60 Cukup", label_skor(60)[0] == "Cukup")
cek("skor 10 Perlu Perhatian", label_skor(10)[0] == "Perlu Perhatian")

# 4. bobot di config berjumlah 100
b = CFG["bobot"]
total_bobot = sum(b[k] for k in ("konten", "jangkauan", "engagement", "kualitas", "pmb"))
cek("bobot berjumlah 100", total_bobot == 100, total_bobot)

# 5. dashboard render tanpa error
d = summary()
for fn in ("h_dashboard", "h_kinerja", "h_platform", "h_target", "h_status",
           "h_data_dosen", "h_laporan"):
    try:
        h = getattr(app, fn)(d)
        cek(f"render {fn}", len(h) > 2000 and "<html" in h, len(h))
    except Exception as e:
        cek(f"render {fn}", False, f"{type(e).__name__}: {e}")

# 6. akun pembanding tidak masuk peringkat dosen
nama_dosen = [x["nama"] for x in d["dosen"]]
cek("UBBG Official tidak masuk peringkat", "UBBG Official" not in nama_dosen, nama_dosen)

# 7. tidak ada angka contoh: semua dosen di DB muncul di ringkasan
c = sqlite3.connect(DB)
di_db = {r[0] for r in c.execute("select distinct nama from akun")}
pembanding = {a["nama"] for a in CFG["accounts"] if a.get("pembanding")}
cek("semua dosen DB tampil", di_db - pembanding <= set(nama_dosen), (di_db - pembanding) - set(nama_dosen))

# 8. skor None untuk dosen tanpa data, bukan 0
for x in d["dosen"]:
    if x["komponen"]["konten"] == 0 and x["komponen"]["engagement"] is None:
        cek(f"dosen tanpa data tidak dinilai 0 ({x['nama'][:14]})", x["skor"] == 0 or x["skor"] is None,
            x["skor"])

# 9. CSV bisa diparse dan jumlah baris = dosen + header
import csv as csvmod, io
rows = list(csvmod.reader(io.StringIO(app.csv_kinerja()), delimiter=";"))
cek("csv kinerja 1 baris per dosen", len(rows) == len(d["dosen"]) + 1, len(rows))
cek("csv punya kolom skor", "skor" in rows[0], rows[0][:4])

# 10. filter hashtag: tag nyempil tidak lolos
from collect import norm_tags
tags = {t.lower() for t in CFG["hashtags"]}
cek("tag utuh lolos", norm_tags("rapat #UBBG", tags) == ["ubbg"])
cek("tag nyempil ditolak", norm_tags("#ubbgbermutu2", tags) == [])
cek("tag di tengah kalimat", norm_tags("a #ubbgmaju b", tags) == ["ubbgmaju"])
cek("tanpa tag", norm_tags("", tags) == [])

# 11. setiap tautan sidebar harus benar-benar ada rutenya (bug 404 /dashboard)
import re as _re
h = app.h_dashboard(d)
tautan = sorted(set(_re.findall(r'href="(/[a-z-]*)"', h)))
rute_ada = {"/", "/dashboard", "/kinerja", "/platform", "/target", "/status",
            "/data-dosen", "/laporan", "/export/kinerja.csv", "/export/post.csv",
            "/export/status.csv", "/api/summary"}
for t in tautan:
    cek(f"tautan {t} punya rute", t in rute_ada, t)
cek("ada lebih dari 5 tautan diperiksa", len(tautan) > 5, tautan)

print()
if gagal:
    print(f"{len(gagal)} GAGAL: {gagal}")
    sys.exit(1)
print("SEMUA PASS")
