"""Uji impor massal: apakah baris tidak valid DILAPORKAN (bukan dibuang diam-diam)?"""
import re
import sys
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import requests
import db as D

B = "http://127.0.0.1:8110"
s = requests.Session()
s.post(B + "/login", data={"user": "kaprodi", "sandi": "UjiCoba12345"},
       allow_redirects=True)

def flash(html):
    m = re.search(r'class="flash[^"]*"[^>]*>(.*?)</div>', html, re.S)
    return re.sub(r"<[^>]+>", " ", m.group(1)).strip() if m else "(tidak ada flash)"

def jumlah():
    c = D.buka(D.DB)
    n = c.execute("select count(*) from akun").fetchone()[0]
    c.close()
    return n

kasus = [
    ("semua valid", "Impor X,imporx,imporxt"),
    ("username ada spasi", "Impor Y,user name!,impor_yt"),
    ("URL postingan (bukan profil)", "Impor Z,https://instagram.com/p/ABC123/,"),
    ("URL asing", "Impor W,https://youtube.com/@salah,"),
    ("kolom cuma 1", "Impor V"),
    ("kosong", ""),
]
for nama, isi in kasus:
    sebelum = jumlah()
    r = s.post(B + "/data-dosen/impor", data={"csv": isi}, allow_redirects=True)
    sesudah = jumlah()
    print(f"\n{nama}: {sebelum}->{sesudah}")
    print(f"  flash: {flash(r.text)[:160]}")

# konfirmasi data yang masuk
c = D.buka(D.DB)
print("\n=== akun hasil impor ===")
for r in c.execute("select nama, platform, username from akun where nama like 'Impor %'"):
    print(f"  {r}")
n = c.execute("delete from akun where nama like 'Impor %'").rowcount
c.commit()
c.close()
print(f"\ndibersihkan: {n}")
