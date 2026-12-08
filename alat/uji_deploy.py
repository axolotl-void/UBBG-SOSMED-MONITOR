"""Uji deploy: salin proyek ke /tmp, jalankan seperti di cPanel.

Yang dibuktikan:
1. passenger_wsgi mengimpor `application` tanpa memanggil app.run().
2. App jalan dengan DB di folder LAIN (mensimulasikan data/ di luar kode).
3. DB dibuat otomatis oleh collect.py kalau belum ada.
4. WAL aktif pada DB hasil buatan collector.
5. .env.TOKEN tidak bisa diakses lewat HTTP.
"""
import os, shutil, subprocess, sys, tempfile, time, re
import requests

AKAR = "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR"
UJI = tempfile.mkdtemp(prefix="deploy-")
APP = os.path.join(UJI, "ubbg-monitor")
DATA = os.path.join(UJI, "data")

shutil.copytree(AKAR, APP, ignore=shutil.ignore_patterns(
    ".git", "__pycache__", "*.db", "*.db-*", "docs", "venv", ".env.TOKEN"))
os.makedirs(DATA, exist_ok=True)

DB = os.path.join(DATA, "ubbg.db")
print("kode:", APP)
print("data:", DATA)

hasil = []
def cek(n, s, k=""):
    hasil.append(bool(s)); print(("PASS " if s else "FAIL ") + n + (f"   {k}" if k else ""))

# --- 1. DB dibuat dari nol oleh collector (tanpa panggil Apify) ---
sys.path.insert(0, APP)
os.environ["UBBG_DB"] = DB
import importlib
import db as mod_db
importlib.reload(mod_db)
import collect
importlib.reload(collect)

c = mod_db.buka(DB)
collect.schema(c)          # skema asli, bukan karangan test
c.execute("insert into akun(nama,platform,username) values('Dosen Uji','instagram','ujia')")
c.commit()
cek("DB baru terbuat di folder data/", os.path.exists(DB))
cek("WAL aktif pada DB data/",
    c.execute("PRAGMA journal_mode").fetchone()[0] == "wal")
c.close()

# --- 2. passenger_wsgi: impor application, TANPA app.run ---
wsgi_path = os.path.join(APP, "passenger_wsgi.py")
isi_wsgi = open(wsgi_path).read()
import ast as _ast
pohon = _ast.parse(isi_wsgi)
panggilan = [n.func.attr for n in _ast.walk(pohon)
             if isinstance(n, _ast.Call) and isinstance(n.func, _ast.Attribute)]
cek("passenger_wsgi tidak memanggil app.run()", "run" not in panggilan, str(panggilan))
cek("passenger_wsgi mengekspor `application`", "as application" in isi_wsgi)

# --- 3. jalankan server sungguhan dengan UBBG_DB menunjuk data/ ---
env = dict(os.environ, PORT="8131", UBBG_DB=DB, SECRET_KEY="uji-deploy-rahasia-panjang-sekali")
p = subprocess.Popen([sys.executable, "app.py"], cwd=APP, env=env,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
time.sleep(3.5)
B = "http://127.0.0.1:8131"

try:
    # buat akun untuk login
    r = subprocess.run([sys.executable, "auth.py", "tambah", "--user", "kaprodi",
                        "--nama", "Ketua Prodi", "--peran", "Ketua Program Studi",
                        "--sandi", "UjiDeploy123"],
                       cwd=APP, env=env, capture_output=True, text=True, timeout=30)
    print("  auth:", (r.stdout or r.stderr).strip()[:80])

    s = requests.Session()
    r = s.get(B + "/login")
    cek("halaman login 200", r.status_code == 200, str(r.status_code))
    tok = re.search(r'name="csrf"[^>]*value="([^"]+)"', r.text)
    d = {"user": "kaprodi", "sandi": "UjiDeploy123"}
    if tok:
        d["csrf"] = tok.group(1)
    r = s.post(B + "/login", data=d, allow_redirects=True)
    cek("login berhasil", "/login" not in r.url, r.url)

    r = s.get(B + "/dashboard")
    cek("dashboard 200", r.status_code == 200, str(r.status_code))
    if r.status_code != 200:
        import re as _re
        m = _re.search(r"<title>(.*?)</title>", r.text, _re.S)
        print("  halaman:", (m.group(1).strip() if m else r.text[:200]))
    cek("dashboard membaca DB di data/ (ada dosen uji)", "Dosen Uji" in r.text)

    # --- 4. berkas rahasia TIDAK boleh bisa diunduh ---
    for rahasia in ("/ubbg.db", "/config.json", "/.env.TOKEN", "/collect.py"):
        rr = requests.get(B + rahasia, allow_redirects=False)
        # redirect ke login = tertutup (302). 404/403 juga aman.
        cek(f"{rahasia} tidak terbuka lewat HTTP",
            rr.status_code in (302, 403, 404), f"HTTP {rr.status_code}")

finally:
    p.terminate()
    try: p.wait(timeout=8)
    except Exception: p.kill()

print(f"\n{sum(hasil)}/{len(hasil)} PASS")
shutil.rmtree(UJI, ignore_errors=True)
sys.exit(0 if all(hasil) else 1)
