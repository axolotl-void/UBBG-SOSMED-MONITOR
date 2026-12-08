"""Peran Operator BTIK tidak boleh lihat form token / mengubah token."""
import os, re, shutil, subprocess, sys, time
import requests

AKAR = "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR"
UJI = "/tmp/tok_uji2"
if os.path.exists(UJI):
    shutil.rmtree(UJI)
shutil.copytree(AKAR, UJI, ignore=shutil.ignore_patterns(".git", "__pycache__", "docs", "venv"))
open(os.path.join(UJI, ".env.TOKEN"), "w").write("apify_api_ASLI1234567890abcdefghij\n")
os.chmod(os.path.join(UJI, ".env.TOKEN"), 0o600)

# buat akun operator di DB salinan
sys.path.insert(0, UJI)
os.environ["UBBG_DB"] = os.path.join(UJI, "ubbg.db")
import auth
auth.tambah("operator1", "Operator BTIK", "SandiOperator123", "Operator BTIK")

env = dict(os.environ, PORT="8122", UBBG_DB=os.path.join(UJI, "ubbg.db"))
p = subprocess.Popen([sys.executable, "app.py"], cwd=UJI, env=env,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
time.sleep(3.5)

B = "http://127.0.0.1:8122"
hasil = []
def cek(n, s, k=""):
    hasil.append(bool(s)); print(("PASS " if s else "FAIL ") + n + (f"   {k}" if k else ""))

try:
    s = requests.Session()
    r = s.get(B + "/login")
    tok = re.search(r'name="csrf"[^>]*value="([^"]+)"', r.text)
    d = {"user": "operator1", "sandi": "SandiOperator123"}
    if tok:
        d["csrf"] = tok.group(1)
    rl = s.post(B + "/login", data=d, allow_redirects=True)
    assert "/login" not in rl.url, "login operator gagal"

    h = s.get(B + "/developer").text
    cek("operator BISA buka halaman developer", "Token API Apify" in h)
    cek("operator TIDAK dapat form token", 'name="token"' not in h)
    cek("operator TIDAK dapat tombol hapus", 'value="hapus"' not in h)
    cek("operator melihat alasan penolakan", "tidak berwenang" in h)

    # coba POST simpan token
    r = s.post(B + "/developer", data={"aksi": "simpan",
                                       "token": "apify_api_DICURI1234567890abcdefgh"},
               allow_redirects=True)
    isi = open(os.path.join(UJI, ".env.TOKEN")).read().strip()
    cek("POST operator DITOLAK", "Hanya Ketua Program Studi" in r.text)
    cek("token tidak berubah oleh operator", isi == "apify_api_ASLI1234567890abcdefghij", isi[:16])

    # coba POST hapus
    r = s.post(B + "/developer", data={"aksi": "hapus"}, allow_redirects=True)
    cek("operator tidak bisa hapus token",
        os.path.exists(os.path.join(UJI, ".env.TOKEN")))
finally:
    p.terminate()
    try: p.wait(timeout=5)
    except Exception: p.kill()

print(f"\n{sum(hasil)}/{len(hasil)} PASS")
sys.exit(0 if all(hasil) else 1)
