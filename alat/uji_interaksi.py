"""Uji interaksi nyata: form, tombol, error handling, XSS, CSRF, sesi.

Setiap uji memulihkan state-nya sendiri. Tidak ada yang menulis ke repo.
"""
import http.cookiejar, json, os, re, sys, urllib.error, urllib.parse, urllib.request

BASE = "http://127.0.0.1:8110"
PROJ = "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR"
CFG = os.path.join(PROJ, "config.json")
hasil = []

def cek(nama, syarat, info=""):
    hasil.append((bool(syarat), nama, info))

def sesi():
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.open(urllib.request.Request(
        BASE + "/login",
        data=urllib.parse.urlencode({"user": "kaprodi", "sandi": "UjiCoba12345"}).encode()))
    return op

def kode(op, rute, data=None, headers=None):
    try:
        r = op.open(urllib.request.Request(BASE + rute, data=data,
                                          headers=headers or {}))
        return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()

asli = open(CFG).read()
try:
    op = sesi()

    # --- 1. halaman tanpa login harus ditolak ---
    anon = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    for rute in ("/dashboard", "/kinerja", "/target", "/data-dosen",
                 "/status", "/laporan", "/postingan", "/platform"):
        try:
            r = anon.open(BASE + rute)
            path = urllib.parse.urlparse(r.url).path
            cek(f"anon {rute} ditolak", path == "/login", f"path={path}")
        except urllib.error.HTTPError as e:
            cek(f"anon {rute} ditolak", e.code in (302, 401, 403), e.code)

    # --- 2. XSS di 404 ---
    st, h = kode(op, '/halo%22%3E%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E')
    cek("404 tidak mengeksekusi HTML", "<img src=x" not in h, st)

    # --- 3. CSRF: POST dengan Origin asing harus ditolak ---
    b = json.load(open(CFG))["bobot"]["versi"]
    st, _ = kode(op, "/target",
                 data=urllib.parse.urlencode({"konten": "99", "jangkauan": "1",
                                              "engagement": "0", "kualitas": "0",
                                              "pmb": "0"}).encode(),
                 headers={"Origin": "https://jahat.example"})
    b2 = json.load(open(CFG))["bobot"]["versi"]
    cek("CSRF Origin asing ditolak", b == b2, f"{b} -> {b2}")

    # --- 4. tambah akun: duplikat tidak menggandakan ---
    import sqlite3
    db = os.path.join(PROJ, "ubbg.db")
    n0 = sqlite3.connect(db).execute("select count(*) from akun").fetchone()[0]
    for _ in range(2):
        kode(op, "/data-dosen",
             data=urllib.parse.urlencode({"nama": "UJI COBA", "platform": "instagram",
                                          "username": "uji_coba_xyz"}).encode(),
             headers={"Origin": BASE})
    n1 = sqlite3.connect(db).execute("select count(*) from akun").fetchone()[0]
    cek("akun duplikat tidak menggandakan", n1 - n0 <= 1, f"{n0} -> {n1}")

    # bersihkan akun uji
    c = sqlite3.connect(db)
    c.execute("delete from akun where username='uji_coba_xyz'")
    c.commit()
    n2 = c.execute("select count(*) from akun").fetchone()[0]
    cek("akun uji terhapus bersih", n2 == n0, f"{n2} vs {n0}")

    # --- 5. username dengan @ harus dinormalkan ---
    kode(op, "/data-dosen",
         data=urllib.parse.urlencode({"nama": "UJI AT", "platform": "tiktok",
                                      "username": "@uji_at_xyz"}).encode(),
         headers={"Origin": BASE})
    r = sqlite3.connect(db).execute(
        "select username from akun where nama='UJI AT'").fetchone()
    cek("username '@' dibuang", r and not r[0].startswith("@"), r)
    c = sqlite3.connect(db)
    c.execute("delete from akun where nama='UJI AT'")
    c.commit()

    # --- 6. impor massal: header dilewati, kosong tidak bikin baris ---
    n0 = sqlite3.connect(db).execute("select count(*) from akun").fetchone()[0]
    kode(op, "/data-dosen/impor",
         data=urllib.parse.urlencode({"csv":
             "nama,instagram,tiktok\nIMPOR A,impor_a_ig,\nIMPOR B,,impor_b_tt\n,,kosong\n"}).encode(),
         headers={"Origin": BASE})
    n1 = sqlite3.connect(db).execute("select count(*) from akun").fetchone()[0]
    a = sqlite3.connect(db).execute(
        "select platform,username from akun where nama like 'IMPOR%'").fetchall()
    cek("impor: header dilewati, 2 akun masuk", n1 - n0 == 2, f"{n0} -> {n1}; {a}")
    cek("impor: platform kosong tidak dibuat",
        all(u for _, u in a), a)
    c = sqlite3.connect(db)
    c.execute("delete from akun where nama like 'IMPOR%'")
    c.commit()

    # --- 7. ekspor CSV tidak error & ada isinya ---
    for rute, minbaris in (("/export/kinerja.csv", 2), ("/export/post.csv", 2),
                           ("/export/status.csv", 2)):
        st, h = kode(op, rute)
        cek(f"ekspor {rute} ok", st == 200 and h.count("\n") >= minbaris,
            f"{st}, {h.count(chr(10))} baris")

    # --- 8. filter postingan: tag=tidak benar-benar menyaring ---
    st, semua = kode(op, "/postingan")
    st, tidak = kode(op, "/postingan?tag=tidak")
    st, ya = kode(op, "/postingan?tag=ya")
    def hitung_b(x):
        return len(re.findall(r'class="baris-post|class="post"', x))
    cek("filter tag=tidak mengubah hasil", semua != tidak, "identik")
    cek("filter tag=ya mengubah hasil", semua != ya, "identik")

    # --- 9. periode/dosen filter tidak crash ---
    for q in ("?dosen=Tidak%20Ada", "?platform=zzz", "?tag=xx",
              "?dosen=&platform=&tag="):
        st, _ = kode(op, "/postingan" + q)
        cek(f"postingan filter {q[:16]} tidak crash", st == 200, st)

    # --- 10. login salah & rate limit tidak membocorkan akun ada/tidak ---
    st, h1 = kode(anon, "/login", data=urllib.parse.urlencode(
        {"user": "tidak_ada_xyz", "sandi": "salah"}).encode())
    st, h2 = kode(anon, "/login", data=urllib.parse.urlencode(
        {"user": "kaprodi", "sandi": "salah"}).encode())
    pesan1 = re.findall(r'class="salah"[^>]*>(.*?)</div>', h1, re.S)
    pesan2 = re.findall(r'class="salah"[^>]*>(.*?)</div>', h2, re.S)
    cek("pesan login salah tidak membedakan user ada/tidak",
        pesan1 == pesan2, f"{pesan1} vs {pesan2}")

finally:
    open(CFG, "w").write(asli)
    c = sqlite3.connect(os.path.join(PROJ, "ubbg.db"))
    c.execute("delete from akun where nama in ('UJI COBA','UJI AT') or nama like 'IMPOR%'")
    c.commit()

gagal = [x for x in hasil if not x[0]]
for ok, nama, info in hasil:
    print(("PASS " if ok else "FAIL ") + nama + (f"  <- {info}" if info and not ok else ""))
print(f"\n{len(hasil)-len(gagal)}/{len(hasil)} PASS")
sys.exit(1 if gagal else 0)
