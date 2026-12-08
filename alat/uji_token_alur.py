"""Uji alur token pada salinan terpisah — JANGAN sentuh .env.TOKEN asli."""
import os, re, shutil, subprocess, sys, time
import requests

AKAR = "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR"
UJI = "/tmp/tok_uji"

# salin proyek ke folder sementara supaya .env.TOKEN asli aman
if os.path.exists(UJI):
    shutil.rmtree(UJI)
shutil.copytree(AKAR, UJI, ignore=shutil.ignore_patterns(
    ".git", "__pycache__", "docs", "venv"))
# token palsu untuk uji
open(os.path.join(UJI, ".env.TOKEN"), "w").write("apify_api_PALSU1234567890abcdefghij\n")
os.chmod(os.path.join(UJI, ".env.TOKEN"), 0o644)   # sengaja salah izin

env = dict(os.environ, PORT="8121", UBBG_DB=os.path.join(UJI, "ubbg.db"))
p = subprocess.Popen([sys.executable, "app.py"], cwd=UJI, env=env,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
time.sleep(3.5)

B = "http://127.0.0.1:8121"
s = requests.Session()
hasil = []

def cek(nama, syarat, ket=""):
    hasil.append((nama, bool(syarat), ket))
    print(("PASS " if syarat else "FAIL ") + nama + (f"   {ket}" if ket else ""))

try:
    r = s.get(B + "/login")
    tok = re.search(r'name="csrf"[^>]*value="([^"]+)"', r.text)
    d = {"user": "kaprodi", "sandi": "UjiCoba12345"}
    if tok:
        d["csrf"] = tok.group(1)
    rl = s.post(B + "/login", data=d, allow_redirects=True)
    print("login:", rl.status_code, rl.url)
    assert "/login" not in rl.url, "LOGIN GAGAL — uji tidak sah"

    sys.path.insert(0, UJI)
    import kredensial as k
    print("berkas uji:", k.BERKAS)

    # --- izin berkas awal 644 harus terdeteksi tidak aman ---
    h = s.get(B + "/developer").text
    cek("izin 644 ditandai tidak aman (lencana bukan 'aman')",
        'tok-lencana aman' not in h)

    # --- simpan token palsu -> izin jadi 600 ---
    r = s.post(B + "/developer", data={"aksi": "simpan",
                                       "token": "apify_api_PALSU1234567890abcdefghij"},
               allow_redirects=True)
    cek("simpan token berhasil", "Token disimpan" in r.text)
    cek("izin berkas jadi 600", oct(os.stat(k.BERKAS).st_mode)[-3:] == "600",
        oct(os.stat(k.BERKAS).st_mode)[-3:])
    cek("lencana 'aman' muncul setelah izin benar", "tok-lencana aman" in r.text)

    # --- token tidak berbentuk apify_api_ ditolak ---
    r = s.post(B + "/developer", data={"aksi": "simpan", "token": "salah123"},
               allow_redirects=True)
    cek("token tanpa awalan apify_api_ ditolak",
        "harus diawali" in r.text)
    cek("token lama tidak rusak setelah penolakan",
        open(k.BERKAS).read().strip() == "apify_api_PALSU1234567890abcdefghij")

    # --- token kosong ditolak ---
    r = s.post(B + "/developer", data={"aksi": "simpan", "token": "   "},
               allow_redirects=True)
    cek("token kosong ditolak", "kosong" in r.text.lower())

    # --- token berspasi ditolak ---
    r = s.post(B + "/developer", data={"aksi": "simpan",
                                       "token": "apify_api_ADA SPASI 1234567890abcdefgh"},
               allow_redirects=True)
    cek("token berspasi ditolak", "spasi" in r.text.lower())

    # --- uji token palsu: harus GAGAL menghubungi/menolak, bukan crash ---
    r = s.post(B + "/developer", data={"aksi": "uji"}, allow_redirects=True)
    cek("uji token palsu ditolak Apify (bukan crash)",
        ("ditolak" in r.text or "gagal" in r.text.lower() or "HTTP" in r.text),
        )
    cek("halaman tetap 200 setelah uji gagal", r.status_code == 200)

    # --- hapus token ---
    r = s.post(B + "/developer", data={"aksi": "hapus"}, allow_redirects=True)
    cek("hapus token berhasil", "Token dihapus" in r.text)
    cek("berkas benar-benar hilang", not os.path.exists(k.BERKAS))
    cek("halaman tampil 'belum ada token'", "belum ada token" in r.text)

    # --- aksi ngawur ditolak ---
    r = s.post(B + "/developer", data={"aksi": "hack"}, allow_redirects=True)
    cek("aksi tak dikenal ditolak", "tidak dikenal" in r.text)

    # --- tanpa login tidak boleh akses ---
    s2 = requests.Session()
    r = s2.get(B + "/developer", allow_redirects=False)
    cek("tanpa login dialihkan (302)", r.status_code == 302, str(r.status_code))

finally:
    p.terminate()
    try:
        p.wait(timeout=5)
    except Exception:
        p.kill()

lolos = sum(1 for _, ok, _ in hasil if ok)
print(f"\n{lolos}/{len(hasil)} PASS")
sys.exit(0 if lolos == len(hasil) else 1)
