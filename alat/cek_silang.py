"""Cek konsistensi angka lintas halaman: hal yang paling mudah salah."""
import re
import sys
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import requests

B = "http://127.0.0.1:8110"
s = requests.Session()
s.post(B + "/login", data={"user": "kaprodi", "sandi": "UjiCoba12345"},
       allow_redirects=True)

def angka_teks(t, pola):
    """Ambil angka pertama setelah label tertentu."""
    m = re.search(pola, t, re.S)
    if not m:
        return None
    a = re.search(r"[\d.]+", m.group(1))
    return int(a.group(0).replace(".", "")) if a else None

d = s.get(B + "/dashboard").text
k = s.get(B + "/kinerja").text
p = s.get(B + "/platform").text

print("=== ANGKA KPI DI DASHBOARD ===")
for label in ("Dosen terpantau", "Konten relevan", "Interaksi", "Tayangan"):
    v = angka_teks(d, rf'class="label">{label}</div>.*?class="nilai"[^>]*>(.*?)</div>')
    print(f"  {label:18} {v}")

print("\n=== JUMLAH BARIS DI KINERJA ===")
baris = len(re.findall(r'class="rank', k))
print(f"  {baris} dosen")

print("\n=== TABEL PLATFORM ===")
for m in re.finditer(r"<tr[^>]*>.*?Instagram.*?</tr>", p, re.S):
    sel = re.findall(r"<td[^>]*>(.*?)</td>", m.group(0), re.S)
    if sel:
        print("  Instagram:", [re.sub(r"<[^>]+>", "", x).strip()[:12] for x in sel[:6]])

print("\n=== TOTAL DARI DB ===")
import summary as sm
a = sm.summary()
print(f"  konten relevan bulan ini : {a['kpi']['konten']}")
print(f"  total post (semua)       : {a['kpi']['interaksi_post']}")
print(f"  interaksi                : {a['kpi']['interaksi']}")
print(f"  tayangan                 : {a['kpi']['tayangan_tiktok']}")
print(f"  jumlah dosen             : {len(a['dosen'])}")

print("\n=== CEK SILANG ===")
masalah = []
# jumlah dosen di kinerja harus sama dengan data
if baris != len(a["dosen"]):
    masalah.append(f"baris kinerja {baris} != dosen {len(a['dosen'])}")
# total post per dosen harus = KPI
tot = sum(x["total_post"] for x in a["dosen"])
if tot != a["kpi"]["interaksi_post"]:
    masalah.append(f"total post dosen {tot} != KPI {a['kpi']['interaksi_post']}")
# interaksi
tot_i = sum(x["total_likes"] + x["total_comments"] + x["total_shares"] for x in a["dosen"])
if tot_i != a["kpi"]["interaksi"]:
    masalah.append(f"interaksi dosen {tot_i} != KPI {a['kpi']['interaksi']}")
# tayangan
tot_v = sum(x["total_views"] for x in a["dosen"])
if tot_v != a["kpi"]["tayangan_tiktok"]:
    masalah.append(f"tayangan dosen {tot_v} != KPI {a['kpi']['tayangan_tiktok']}")

print(f"masalah: {len(masalah)}")
for m in masalah:
    print(f"  !! {m}")
if not masalah:
    print("  semua konsisten")
