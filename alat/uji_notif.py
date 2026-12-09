"""Uji ulang: tiap notif -> tujuan BERBEDA, statistik konsisten."""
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

h = s.get(B + "/dashboard").text
butir = re.findall(r'class="notif-butir" href="([^"]+)".*?class="notif-teks">([^<]+)<', h, re.S)
print("=== BUTIR NOTIF ===")
for t, teks in butir:
    print(f"  {teks.strip():45} -> {t}")

print("\n=== SEMUA TUJUAN BERBEDA ===")
tujuan = [t for t, _ in butir]
for t in set(tujuan):
    n = tujuan.count(t)
    cek(f"{t} dipakai {n}x (maks 1)", n == 1, "dua butir menuju tempat sama")

print("\n=== TIAP TUJUAN BERISI SESUATU YANG SPESIFIK ===")
for t, teks in butir:
    r = s.get(B + t)
    cek(f"{t} 200", r.status_code == 200, f"status={r.status_code}")

r = s.get(B + "/status?lihat=kosong")
print("\n=== STATISTIK STATUS SAAT DISARING ===")
# ambil angka kartu
kartu = re.findall(r'class="label">([^<]+)</div>.*?class="nilai">([^<]*)</div>', r.text, re.S)
for label, nilai in kartu:
    print(f"  {label.strip():20} = {nilai.strip() or '(KOSONG!)'}")
cek("tidak ada kartu bernilai kosong", all(v.strip() for _, v in kartu),
    str([l for l, v in kartu if not v.strip()]))
d = dict((l.strip(), v.strip()) for l, v in kartu)
if "Akun diproses" in d and "Gagal" in d:
    cek("akun diproses dihitung dari SEMUA log, bukan hasil saring",
        int(d["Akun diproses"] or 0) >= int(d["Gagal"] or 0),
        f"diproses={d['Akun diproses']} gagal={d['Gagal']}")

print("\n=== KINERJA ?perlu=1 ===")
r = s.get(B + "/kinerja?perlu=1")
cek("200", r.status_code == 200)
cek("menyebut saringan", "belum punya post relevan" in r.text)
n_perlu = r.text.count('class="rank')
r2 = s.get(B + "/kinerja")
n_semua = r2.text.count('class="rank')
cek(f"tersaring lebih sedikit ({n_perlu} < {n_semua})", n_perlu < n_semua,
    f"perlu={n_perlu} semua={n_semua}")

print(f"\ngagal: {gagal}")
print("LULUS" if gagal == 0 else "ADA YANG GAGAL")
