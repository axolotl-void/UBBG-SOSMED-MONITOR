"""Uji validasi rubrik: nilai tidak sah harus DITOLAK, bukan jadi 0."""
import sys

sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import requests
import db as D

B = "http://127.0.0.1:8110"
s = requests.Session()
s.post(B + "/login", data={"user": "kaprodi", "sandi": "UjiCoba12345"},
       allow_redirects=True)

import summary as sm
nama = next(x["nama"] for x in sm.summary()["dosen"] if x.get("post_periode"))

# patokan: simpan 3 lebih dulu
s.post(B + "/kinerja/nilai", data={"nama": nama, "butir": 3}, allow_redirects=True)
c = D.buka()
awal = c.execute("select butir_lolos from kualitas where nama=?", (nama,)).fetchone()
c.close()
print(f"patokan tersimpan: {awal[0]} (harap 3)")

print("\nnilai tidak sah harus ditolak (nilai tetap 3):")
for bad in ("5", "-1", "abc", "", "9.5", "  ", "4x"):
    r = s.post(B + "/kinerja/nilai", data={"nama": nama, "butir": bad},
               allow_redirects=True)
    c = D.buka()
    v = c.execute("select butir_lolos from kualitas where nama=?", (nama,)).fetchone()[0]
    c.close()
    tanda = "DITOLAK" if v == 3 else f"BERUBAH jadi {v}"
    pesan = "ditolak" in r.text.lower() or "harus" in r.text
    print(f"  {bad!r:6} -> nilai={v}  {tanda}  pesan_error={pesan}")

print("\nnilai sah:")
for ok in ("0", "1", "2", "3", "4"):
    s.post(B + "/kinerja/nilai", data={"nama": nama, "butir": ok}, allow_redirects=True)
    c = D.buka()
    v = c.execute("select butir_lolos from kualitas where nama=?", (nama,)).fetchone()[0]
    c.close()
    print(f"  {ok} -> {v} {'OK' if v == int(ok) else 'SALAH'}")

# nama kosong
s.post(B + "/kinerja/nilai", data={"nama": "", "butir": 3}, allow_redirects=True)
c = D.buka()
n = c.execute("select count(*) from kualitas where nama=''").fetchone()[0]
c.close()
print(f"\nnama kosong tersimpan? {n} (harap 0)")

c = D.buka()
c.execute("delete from kualitas")
c.commit()
c.close()
print("(dibersihkan)")
