"""Uji halaman dengan DB KOSONG: harus tampil rapi, bukan 500 dan bukan kosong total."""
import http.cookiejar, json, os, re, shutil, sqlite3, subprocess, sys, tempfile, time
import urllib.error, urllib.parse, urllib.request

PROJ = "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR"
BASE = "http://127.0.0.1:8111"   # port terpisah, DB sementara
tmp = tempfile.mkdtemp(prefix="uji-kosong-")
db_kosong = os.path.join(tmp, "kosong.db")
sqlite3.connect(db_kosong).close()   # file ada, tanpa tabel

hasil = []
def cek(nama, syarat, info=""):
    hasil.append((bool(syarat), nama, info))

env = dict(os.environ, PORT="8111", UBBG_DB=db_kosong, SECRET_KEY="uji-kosong")
proc = subprocess.Popen([sys.executable, "app.py"], cwd=PROJ, env=env,
                        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

try:
    # tunggu siap
    siap = False
    for _ in range(40):
        try:
            urllib.request.urlopen(BASE + "/login", timeout=1)
            siap = True
            break
        except Exception:
            time.sleep(0.25)
    cek("server dengan DB kosong bisa start", siap)
    if not siap:
        raise SystemExit(1)

    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.open(urllib.request.Request(
        BASE + "/login",
        data=urllib.parse.urlencode({"user": "kaprodi", "sandi": "UjiCoba12345"}).encode()))

    halaman = ["/dashboard", "/kinerja", "/platform", "/target", "/data-dosen",
               "/status", "/laporan", "/postingan"]
    for rute in halaman:
        try:
            r = op.open(BASE + rute)
            h = r.read().decode()
            # tidak boleh ada jejak error Python di HTML
            bocor = any(t in h for t in ("Traceback", "OperationalError",
                                         "no such table", "Internal Server Error"))
            cek(f"DB kosong: {rute} tidak error", r.status == 200 and not bocor,
                f"{r.status}, bocor={bocor}")
            # harus ada pesan "belum ada" / "kosong", bukan halaman hampa
            ada_pesan = any(k in h.lower() for k in
                            ("belum ada", "kosong", "tidak ada", "—"))
            cek(f"DB kosong: {rute} menjelaskan keadaannya", ada_pesan)
        except urllib.error.HTTPError as e:
            cek(f"DB kosong: {rute} tidak error", False, e.code)
finally:
    proc.terminate()
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    err = proc.stderr.read().decode() if proc.stderr else ""
    if "Traceback" in err:
        print("--- stderr server ---")
        print(err[-1200:])
    shutil.rmtree(tmp, ignore_errors=True)

gagal = [x for x in hasil if not x[0]]
for ok, nama, info in hasil:
    print(("PASS " if ok else "FAIL ") + nama + (f"  <- {info}" if info else ""))
print(f"\n{len(hasil)-len(gagal)}/{len(hasil)} PASS")
sys.exit(1 if gagal else 0)
