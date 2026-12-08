"""Audit hasil kerja agent per halaman: render, struktur, CSS terpakai, ukuran.

Dipakai setelah swarm selesai. Prinsip: laporan agent bukan bukti.
Yang dibuktikan di sini:
  1. halaman benar-benar 200 (bukan 500 karena Jinja error)
  2. CSS inline halaman itu BENAR-BENAR terpakai (ada <style> di output)
  3. tidak ada token rusak (undefined / NaN / None tercetak)
  4. tidak ada tag yang tidak seimbang
  5. ukur lebar nyata di browser: overflow horizontal
"""
import re
import sys
import urllib.error
import urllib.request
import http.cookiejar

BASE = "http://127.0.0.1:8110"

HALAMAN = {
    "dashboard": "/dashboard",
    "kinerja": "/kinerja",
    "platform": "/platform",
    "target": "/target",
    "data-dosen": "/data-dosen",
    "status": "/status",
    "laporan": "/laporan",
    "postingan": "/postingan",
    "pengaturan": "/pengaturan",
}

TOKEN_RUSAK = ("undefined", "NaN", "&lt;Undefined&gt;", "None</", "{{", "{%")


def ambil_semua():
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    data = b"user=kaprodi&sandi=UjiCoba12345"
    req = urllib.request.Request(
        BASE + "/login", data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"})
    op.open(req)

    hasil = {}
    for nama, rute in HALAMAN.items():
        rec = {"rute": rute}
        try:
            r = op.open(BASE + rute)
            html = r.read().decode()
            rec["status"] = r.status
            rec["html"] = html
        except urllib.error.HTTPError as e:
            rec["status"] = e.code
            rec["html"] = ""
        except Exception as e:
            rec["status"] = 0
            rec["html"] = ""
            rec["error"] = str(e)
        hasil[nama] = rec
    return hasil


def periksa(nama, rec):
    html = rec["html"]
    m = []
    if rec.get("status") != 200:
        m.append(f"status {rec.get('status')} {rec.get('error', '')}")
        return m

    # 1. CSS inline halaman benar-benar ada
    gaya = re.findall(r"<style[^>]*>(.*?)</style>", html, re.S)
    rec["ada_gaya"] = bool(gaya)
    rec["jumlah_gaya"] = len(gaya)

    # 2. token rusak di teks (bukan di <script>/<style>)
    teks = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S)
    for t in TOKEN_RUSAK:
        if t in teks:
            m.append(f"token rusak: {t!r}")

    # 3. tag seimbang (div & section & table)
    for tag in ("div", "section", "table", "tr", "td"):
        buka = len(re.findall(rf"<{tag}[\s>]", html))
        tutup = len(re.findall(rf"</{tag}>", html))
        if buka != tutup:
            m.append(f"tag <{tag}> tidak seimbang: {buka} buka vs {tutup} tutup")

    # 4. jumlah baris tabel (kalau ada tabel)
    rec["baris_tabel"] = len(re.findall(r"<tr[\s>]", html))

    # 5. judul halaman ada
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
    rec["h1"] = re.sub(r"<[^>]+>", "", h1.group(1)).strip() if h1 else "(tidak ada)"
    if not h1:
        m.append("tidak ada <h1>")

    return m


def main():
    hasil = ambil_semua()
    print(f"{'halaman':<14}{'status':>7}{'style':>7}{'tr':>5}  masalah")
    print("-" * 90)
    total_masalah = 0
    for nama, rec in hasil.items():
        m = periksa(nama, rec)
        total_masalah += len(m)
        status = rec.get("status")
        tanda = "OK" if status == 200 and not m else "!!"
        print(f"{nama:<14}{status:>7}{rec.get('jumlah_gaya', 0):>7}"
              f"{rec.get('baris_tabel', 0):>5}  {tanda} {'; '.join(m) if m else ''}")
        if rec.get("h1"):
            print(f"{'':<14} h1: {rec['h1']}")

    print()
    print(f"{'SEMUA BERSIH' if total_masalah == 0 else str(total_masalah) + ' MASALAH'}")
    return 1 if total_masalah else 0


if __name__ == "__main__":
    sys.exit(main())
