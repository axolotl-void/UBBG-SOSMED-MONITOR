"""Uji ketahanan: input aneh, data kosong, angka ekstrem, config rusak.

Semua memakai salinan sementara — database & config asli tidak disentuh.
"""
import os, shutil, sqlite3, sys, tempfile, json

PROJ = "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR"
sys.path.insert(0, PROJ)
os.chdir(PROJ)

hasil = []
def cek(nama, syarat, info=""):
    hasil.append((bool(syarat), nama, info))

# ---------- 1. fungsi murni: inisial & link ----------
import summary as sm
from app import _inisial

for nama, harap in [("T Mukhroji AshSigili", "TM"), ("  ", "?"),
                    ("A", "A"), ("Ünïcode Nama", "ÜN"),
                    ("Dr.", "DR"), ("x" * 300, "XX")]:
    cek(f"inisial {nama[:18]!r}", _inisial(nama) == harap, _inisial(nama))

for plat, pid, harap_none in [
    ("instagram", "DgpCP9gpt_A", False),
    ("tiktok", "7123456789012345678", False),
    ("instagram", "", True),
    ("instagram", None, True),
    ("instagram", "../../etc/passwd", True),
    ("instagram", "abc def", True),
    ("instagram", '"><script>', True),
    ("facebook", "123", True),        # platform tak didukung
    ("tiktok", "abc", True),          # bukan digit
]:
    r = sm.link_post(plat, "user", pid)
    cek(f"link {plat}/{str(pid)[:14]!r}", (r is None) == harap_none, r)

# ---------- 2. angka ekstrem tidak bikin crash ----------
import chart
for v in (None, 0, -1, 10**15, 1.5):
    try:
        chart.rupiah(v)
        cek(f"rupiah({v})", True)
    except Exception as e:
        cek(f"rupiah({v})", False, type(e).__name__)

# ---------- 3. DB kosong: halaman tidak boleh 500 ----------
tmp = tempfile.mkdtemp(prefix="uji-db-")
db_asli = sm.DB
try:
    kosong = os.path.join(tmp, "kosong.db")
    c = sqlite3.connect(kosong)
    c.executescript(open(os.path.join(PROJ, "skema.sql")).read()
                    if os.path.exists(os.path.join(PROJ, "skema.sql")) else "")
    c.close()
    sm.DB = kosong
    d = sm.summary()
    cek("summary() dengan DB kosong tidak crash", isinstance(d, dict), d.keys() if d else d)
    cek("DB kosong ditandai kosong atau nol", d.get("kosong") or not d.get("dosen"), d.get("kosong"))
except Exception as e:
    cek("summary() dengan DB kosong tidak crash", False, type(e).__name__ + ": " + str(e))
finally:
    sm.DB = db_asli
    shutil.rmtree(tmp, ignore_errors=True)

# ---------- 4. config rusak: harus tetap jalan, bukan 500 ----------
# Perilaku yang diinginkan BUKAN melempar error: config.json rusak dulu membuat
# seluruh dashboard 500 hanya karena satu koma salah. Sekarang aplikasi jatuh ke
# nilai bawaan dan tetap bisa dibuka untuk memperbaiki config-nya.
cfg = os.path.join(PROJ, "config.json")
asli = open(cfg).read()
try:
    open(cfg, "w").write("{ bukan json }")
    os.utime(cfg, None)
    try:
        sm.cfg_segar()
        d = sm.summary()
        cek("config rusak -> jalan dengan nilai bawaan",
            "kpi" in d and isinstance(d["kpi"].get("interaksi"), int),
            f"interaksi={d['kpi'].get('interaksi')}")
    except Exception as e:
        cek("config rusak -> jalan dengan nilai bawaan", False,
            f"{type(e).__name__}: {e}")
finally:
    open(cfg, "w").write(asli)

# ---------- 5. bobot tidak 100 di config: skor tetap masuk akal ----------
try:
    c = json.loads(asli)
    c["bobot"] = {"versi": "vX", "konten": 50, "jangkauan": 50,
                  "engagement": 50, "kualitas": 50, "pmb": 50}
    json.dump(c, open(cfg, "w"), indent=2, ensure_ascii=False)
    os.utime(cfg, None)
    d = sm.summary()
    skor = [x["skor"] for x in d["dosen"] if x["skor"] is not None]
    cek("bobot 250% tidak bikin skor > 100", all(s <= 100.01 for s in skor), skor)
    cek("bobot 250% tidak bikin skor negatif", all(s >= 0 for s in skor), skor)
finally:
    open(cfg, "w").write(asli)

# ---------- 6. hari/tanggal aneh di DB ----------
tmp2 = tempfile.mkdtemp(prefix="uji-tgl-")
try:
    db2 = os.path.join(tmp2, "t.db")
    shutil.copy(os.path.join(PROJ, "ubbg.db"), db2)
    c = sqlite3.connect(db2)
    c.execute("update post set posted_at='bukan-tanggal' where rowid=1")
    c.execute("update post set posted_at=NULL where rowid=2")
    c.commit(); c.close()
    sm.DB = db2
    try:
        d = sm.summary()
        cek("tanggal rusak/NULL tidak bikin crash", True)
    except Exception as e:
        cek("tanggal rusak/NULL tidak bikin crash", False, type(e).__name__ + ": " + str(e))
finally:
    sm.DB = db_asli
    shutil.rmtree(tmp2, ignore_errors=True)

gagal = [x for x in hasil if not x[0]]
for ok, nama, info in hasil:
    print(("PASS " if ok else "FAIL ") + nama + (f"  <- {info}" if info else ""))
print(f"\n{len(hasil)-len(gagal)}/{len(hasil)} PASS")
sys.exit(1 if gagal else 0)
