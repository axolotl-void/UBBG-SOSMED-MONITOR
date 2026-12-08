"""Uji validasi total bobot: !=100 ditolak, ==100 diterima."""
import http.cookiejar, json, os, re, sys, urllib.parse, urllib.request

BASE = "http://127.0.0.1:8110"
PROJ = "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR"
cfg_path = os.path.join(PROJ, "config.json")
asli = open(cfg_path).read()
gagal = 0

def cek(nama, syarat, info=""):
    global gagal
    ok = bool(syarat)
    if not ok: gagal += 1
    print(("PASS " if ok else "FAIL ") + nama + ("  <- " + str(info) if info else ""))

cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

try:
    op.open(urllib.request.Request(
        BASE + "/login",
        data=urllib.parse.urlencode({"user": "kaprodi", "sandi": "UjiCoba12345"}).encode()))

    def post(d, tangkap=False):
        """POST bobot. Kalau tangkap=True, kembalikan juga HTML halaman
        hasil redirect — flash hanya hidup sekali, jadi harus dibaca di sini."""
        r = op.open(urllib.request.Request(
            BASE + "/target", data=urllib.parse.urlencode(d).encode(),
            headers={"Origin": BASE}))
        html = r.read().decode() if tangkap else None
        return json.load(open(cfg_path))["bobot"], html

    def flash_dari(h):
        if not h:
            return (None, None)
        m = re.search(r'<div class="flash( flash-gagal)?"[^>]*>(.*?)</div>', h, re.S)
        if not m:
            return (None, None)
        jenis = "error" if m.group(1) else "ok"
        teks = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        return (jenis, teks)

    versi_awal = json.load(open(cfg_path))["bobot"]["versi"]
    print("versi awal:", versi_awal)

    # 1. total 250 -> harus DITOLAK
    b, h1 = post({"konten": "50", "jangkauan": "50", "engagement": "50",
                  "kualitas": "50", "pmb": "50"}, tangkap=True)
    tot = sum(b[k] for k in ("konten","jangkauan","engagement","kualitas","pmb"))
    cek("total 250 ditolak (tidak tersimpan)", tot != 250, f"tersimpan {tot}")
    cek("versi tidak naik saat ditolak", b["versi"] == versi_awal, b["versi"])
    jenis, teks = flash_dari(h1)
    cek("flash menandai error", jenis == "error", jenis)
    cek("pesan menyebut selisih", teks and "100" in teks, teks)

    # 2. total 98 -> ditolak
    b, _ = post({"konten": "25", "jangkauan": "20", "engagement": "20",
                 "kualitas": "18", "pmb": "15"})
    tot = sum(b[k] for k in ("konten","jangkauan","engagement","kualitas","pmb"))
    cek("total 98 ditolak", tot != 98, f"tersimpan {tot}")

    # 3. total 100 -> DITERIMA
    b, h3 = post({"konten": "30", "jangkauan": "20", "engagement": "20",
                  "kualitas": "15", "pmb": "15"}, tangkap=True)
    tot = sum(b[k] for k in ("konten","jangkauan","engagement","kualitas","pmb"))
    cek("total 100 diterima", tot == 100, f"tersimpan {tot}")
    cek("versi naik saat diterima", b["versi"] != versi_awal, f"{versi_awal} -> {b['versi']}")
    cek("nilai tiap komponen tersimpan",
        b["konten"] == 30 and b["jangkauan"] == 20 and b["pmb"] == 15, b)
    jenis2, teks2 = flash_dari(h3)
    cek("flash menandai sukses", jenis2 == "ok", jenis2)

    # 4. batas nilai: 150 per komponen harus dipotong ke 100
    b, _ = post({"konten": "150", "jangkauan": "0", "engagement": "0",
                 "kualitas": "0", "pmb": "0"})
    cek("nilai 150 dipotong jadi 100", b["konten"] == 100, b["konten"])
finally:
    open(cfg_path, "w").write(asli)
    print("\nconfig.json dipulihkan ke:", json.loads(asli)["bobot"]["versi"])

print(f"\n{'SEMUA PASS' if gagal == 0 else str(gagal) + ' GAGAL'}")
sys.exit(1 if gagal else 0)
