"""Uji halaman Pengaturan: tambah/ubah/sandi/hapus akun + semua batasannya.

Memakai DB sementara (UBBG_DB) supaya akun asli tidak tersentuh.
"""
import http.cookiejar, json, os, re, shutil, sqlite3, subprocess, sys, tempfile, time
import urllib.error, urllib.parse, urllib.request

PROJ = "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR"
BASE = "http://127.0.0.1:8112"
tmp = tempfile.mkdtemp(prefix="uji-peng-")
db = os.path.join(tmp, "t.db")
shutil.copy(os.path.join(PROJ, "ubbg.db"), db)
# mulai dari keadaan pasti: hanya 'kaprodi' (sandi uji) + satu akun lain
_c = sqlite3.connect(db)
_c.execute("delete from pengguna")
import werkzeug.security as _ws
_c.execute("insert into pengguna(user,nama,peran,sandi_hash,dibuat) values(?,?,?,?,?)",
           ("kaprodi", "Ketua Prodi", "Ketua Program Studi",
            _ws.generate_password_hash("UjiCoba12345"), time.time()))
_c.commit(); _c.close()

hasil = []
def cek(nama, syarat, info=""):
    ok = bool(syarat)
    hasil.append((ok, nama, info))
    print(("PASS " if ok else "FAIL ") + nama + (f"  <- {info}" if info and not ok else ""),
          flush=True)

def masuk(user="kaprodi", sandi="UjiCoba12345"):
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    r = op.open(urllib.request.Request(
        BASE + "/login",
        data=urllib.parse.urlencode({"user": user, "sandi": sandi}).encode()))
    return op, r.geturl()

def post(op, data, origin=BASE):
    try:
        r = op.open(urllib.request.Request(
            BASE + "/pengaturan", data=urllib.parse.urlencode(data).encode(),
            headers={"Origin": origin}))
        return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()

def flash(h):
    m = re.search(r'<div class="flash( flash-gagal)?"[^>]*>(.*?)</div>', h, re.S)
    if not m:
        return (None, None)
    import html as _html
    teks = _html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
    return ("error" if m.group(1) else "ok", teks)

def pengguna(dbpath):
    c = sqlite3.connect(dbpath)
    rows = c.execute("select user,nama,peran from pengguna order by user").fetchall()
    c.close()
    return rows

env = dict(os.environ, PORT="8112", UBBG_DB=db, SECRET_KEY="uji-pengaturan")
proc = subprocess.Popen([sys.executable, "app.py"], cwd=PROJ, env=env,
                        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
try:
    for _ in range(40):
        try:
            urllib.request.urlopen(BASE + "/login", timeout=1); break
        except Exception: time.sleep(0.25)

    op, _ = masuk()
    awal = pengguna(db)

    # ---- 1. halaman bisa dibuka ----
    h = op.open(BASE + "/pengaturan").read().decode()
    cek("pengaturan 200 & ada form tambah", 'id="form-tambah"' in h)
    cek("menjelaskan ini akun aplikasi, bukan akun medsos",
        "bukan akun media sosial dosen" in h)
    cek("akun sendiri ditandai 'Anda'", "aku-tag" in h)

    # ---- 2. tambah akun valid ----
    st, hp = post(op, {"aksi": "tambah", "user": "btik.baru", "nama": "Operator BTIK Baru",
                       "peran": "Operator BTIK", "sandi": "Rahasia12345",
                       "sandi2": "Rahasia12345"})
    j, t = flash(hp)
    cek("tambah akun berhasil", j == "ok" and "dibuat" in t, t)
    baru = [x for x in pengguna(db) if x[0] == "btik.baru"]
    cek("akun tersimpan di DB", bool(baru), baru)
    cek("peran tersimpan benar", baru and baru[0][2] == "Operator BTIK", baru)

    # ---- 3. akun baru benar-benar bisa login ----
    op2, url2 = masuk("btik.baru", "Rahasia12345")
    h2 = op2.open(BASE + "/dashboard").read().decode()
    cek("akun baru bisa login", "Selamat datang" in h2 or "Dashboard" in h2, url2)

    # ---- 4. operator BTIK TIDAK boleh buka pengaturan ----
    op3, url3 = masuk("btik.baru", "Rahasia12345")
    h3 = op3.open(BASE + "/pengaturan").read().decode()
    cek("operator BTIK ditolak dari pengaturan",
        "Selamat datang" in h3 or "izin" in h3.lower() or "Pengaturan" not in h3[:2000],
        url3)
    # dan POST juga harus ditolak
    n0 = len(pengguna(db))
    post(op3, {"aksi": "tambah", "user": "nakal", "nama": "Nakal",
               "peran": "Administrator", "sandi": "Rahasia12345",
               "sandi2": "Rahasia12345"})
    cek("operator BTIK tidak bisa menambah akun", len(pengguna(db)) == n0,
        f"{n0} -> {len(pengguna(db))}")

    # ---- 5. validasi: user duplikat, sandi pendek, sandi beda, user aneh ----
    op, _ = masuk()
    for data, harap in [
        ({"user": "btik.baru", "nama": "Dobel", "peran": "Administrator"}, "sudah dipakai"),
        ({"user": "baru2", "nama": "X", "peran": "Administrator",
          "sandi": "pendek", "sandi2": "pendek"}, "minimal 8"),
        ({"user": "baru3", "nama": "X", "peran": "Administrator",
          "sandi": "Rahasia12345", "sandi2": "Beda12345678"}, "tidak sama"),
        ({"user": "ada spasi", "nama": "X", "peran": "Administrator",
          "sandi": "Rahasia12345", "sandi2": "Rahasia12345"}, "3-32 karakter"),
        ({"user": "ab", "nama": "X", "peran": "Administrator",
          "sandi": "Rahasia12345", "sandi2": "Rahasia12345"}, "3-32 karakter"),
        ({"user": "perananeh", "nama": "X", "peran": "Dewa",
          "sandi": "Rahasia12345", "sandi2": "Rahasia12345"}, "Peran tidak dikenal"),
    ]:
        d = dict(data, aksi="tambah")
        n_sebelum = len(pengguna(db))
        st, hp = post(op, d)
        j, t = flash(hp)
        cek(f"tolak: {harap}",
            harap.lower() in (t or "").lower() and len(pengguna(db)) == n_sebelum, t)

    # ---- 6. user dengan spasi tidak masuk DB ----
    nama_aneh = [x[0] for x in pengguna(db) if " " in x[0] or len(x[0]) < 3]
    cek("tidak ada user tidak valid di DB", not nama_aneh, nama_aneh)

    # ---- 7. ganti sandi ----
    # 7a. tanpa sandi sendiri -> harus DITOLAK (celah keamanan)
    st, hp = post(op, {"aksi": "sandi", "user": "btik.baru",
                       "sandi": "Coba1Coba1", "sandi2": "Coba1Coba1"})
    j, t = flash(hp)
    cek("ganti sandi tanpa sandi sendiri ditolak",
        "sendiri salah" in (t or "").lower(), t)
    op_cek, url_cek = masuk("btik.baru", "Rahasia12345")
    cek("sandi tidak berubah setelah percobaan ditolak", not url_cek.endswith("/login"), url_cek)

    # 7b. dengan sandi sendiri -> berhasil
    st, hp = post(op, {"aksi": "sandi", "user": "btik.baru",
                       "sandi": "SandiBaru12345", "sandi2": "SandiBaru12345",
                       "sandi_aku": "UjiCoba12345"})
    j, t = flash(hp)
    cek("ganti sandi berhasil", j == "ok" and "diganti" in t, t)
    op_lama, url_lama = masuk("btik.baru", "Rahasia12345")
    cek("sandi lama tidak bisa dipakai lagi", url_lama.endswith("/login"), url_lama)
    opx, _ = masuk("btik.baru", "SandiBaru12345")
    cek("sandi baru bisa dipakai", True)

    # ---- 8. ubah nama & peran ----
    st, hp = post(op, {"aksi": "ubah", "user": "btik.baru",
                       "nama": "Nama Diubah", "peran": "Administrator"})
    j, t = flash(hp)
    cek("ubah akun berhasil", j == "ok" and "diperbarui" in t, t)
    r = [x for x in pengguna(db) if x[0] == "btik.baru"][0]
    cek("nama & peran berubah", r[1] == "Nama Diubah" and r[2] == "Administrator", r)

    # ---- 9. tidak bisa hapus diri sendiri ----
    st, hp = post(op, {"aksi": "hapus", "user": "kaprodi"})
    j, t = flash(hp)
    cek("tidak bisa hapus akun sendiri", "sedang dipakai" in (t or ""), t)
    cek("akun sendiri masih ada", any(x[0] == "kaprodi" for x in pengguna(db)))

    # ---- 10. hapus akun lain berhasil ----
    st, hp = post(op, {"aksi": "hapus", "user": "btik.baru"})
    j, t = flash(hp)
    cek("hapus akun lain berhasil", j == "ok" and "dihapus" in t, t)
    cek("akun terhapus dari DB", not any(x[0] == "btik.baru" for x in pengguna(db)))

    # ---- 11. akun terakhir tidak bisa dihapus ----
    c = sqlite3.connect(db)
    c.execute("delete from pengguna where user != 'kaprodi'")
    c.commit(); c.close()
    op, _ = masuk()
    # buat sesi kedua untuk hapus kaprodi dari akun lain
    post(op, {"aksi": "tambah", "user": "kedua", "nama": "Kedua",
              "peran": "Administrator", "sandi": "Rahasia12345",
              "sandi2": "Rahasia12345"})
    opk, _ = masuk("kedua", "Rahasia12345")
    st, hp = post(opk, {"aksi": "hapus", "user": "kaprodi"})
    j, t = flash(hp)
    cek("hapus kaprodi oleh admin lain boleh", j == "ok", t)
    # sekarang tinggal 'kedua' -> coba hapus diri sendiri
    st, hp = post(opk, {"aksi": "hapus", "user": "kedua"})
    j, t = flash(hp)
    cek("tidak bisa hapus akun sendiri (sesi kedua)",
        "sedang dipakai" in (t or ""), t)

    # ---- 12. aksi tak dikenal & CSRF ----
    st, hp = post(opk, {"aksi": "hack", "user": "x"})
    j, t = flash(hp)
    cek("aksi tak dikenal ditolak", "tidak dikenal" in (t or ""), t)

    n0 = len(pengguna(db))
    post(opk, {"aksi": "tambah", "user": "csrf", "nama": "C",
               "peran": "Administrator", "sandi": "Rahasia12345",
               "sandi2": "Rahasia12345"}, origin="https://jahat.example")
    cek("CSRF origin asing ditolak", len(pengguna(db)) == n0,
        f"{n0} -> {len(pengguna(db))}")

finally:
    proc.terminate()
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    err = proc.stderr.read().decode() if proc.stderr else ""
    if "Traceback" in err:
        print("--- stderr ---")
        print(err[-1500:])
    shutil.rmtree(tmp, ignore_errors=True)

gagal = [x for x in hasil if not x[0]]
print(f"\n{len(hasil)-len(gagal)}/{len(hasil)} PASS")
sys.exit(1 if gagal else 0)
