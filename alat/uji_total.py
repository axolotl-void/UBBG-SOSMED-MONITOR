"""Uji tampilan total konten per akun & per dosen."""
import re
import requests

B = "http://127.0.0.1:8110"
s = requests.Session()
s.post(B + "/login", data={"user": "kaprodi", "sandi": "UjiCoba12345"},
       allow_redirects=True)

gagal = 0
def cek(nama, ok, bukti=""):
    global gagal
    print(("  PASS  " if ok else "  FAIL  ") + nama + ("" if ok else f"  {bukti}"))
    if not ok: gagal += 1

print("=== DATA DOSEN ===")
h = s.get(B + "/data-dosen").text
cek("kolom 'Post per akun' ada", "Post per akun" in h)
cek("kolom 'Total post' ada", "Total post" in h)
cek("tidak ada ditto mark membingungkan", "〃" not in h)

# ambil baris tabel
baris = re.findall(r"<tr data-cari=\"([^\"]+)\">(.*?)</tr>", h, re.S)
print(f"  {len(baris)} baris akun")
for cari, isi in baris[:12]:
    sel = re.findall(r'<td[^>]*>(.*?)</td>', isi, re.S)
    bersih = [re.sub(r"<[^>]+>", " ", x).split() for x in sel]
    teks = [" ".join(x)[:26] for x in bersih]
    print(f"    {cari[:28]:30} | {' | '.join(teks[:5])}")

cek("tidak ada 'None' di tabel", "None" not in h)

print("\n=== KINERJA ===")
h2 = s.get(B + "/kinerja").text
cek("kolom 'Bulan ini' ada", "Bulan ini" in h2)
cek("kolom 'Total post' ada", "Total post" in h2)

# cek angka total dosen konsisten: total dosen = jumlah post semua akunnya
import sys
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import app as A
akun, per_dosen = A.data_akun()
print("  total per dosen (dari DB):")
for nama, t in sorted(per_dosen.items(), key=lambda x: -x[1]["total"]):
    print(f"    {nama[:28]:30} total={t['total']:3} bulan={t['bulan']:3} "
          f"relevan={t['relevan']:3} akun={t['akun']}")
    cek(f"{nama}: total = jumlah akun", t["total"] == sum(
        a["jumlah_post"] for a in akun if a["nama"] == nama))

print(f"\ngagal: {gagal}")
print("LULUS" if gagal == 0 else "ADA YANG GAGAL")
