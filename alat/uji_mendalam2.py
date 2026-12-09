"""Uji mendalam VERSI BENAR: sesi diverifikasi dulu sebelum apa pun.

Pelajaran dari uji sebelumnya: skrip lama hanya memeriksa status 200. Setelah
rate-limit login aktif, semua request dialihkan ke /login yang juga membalas
200 — jadi seluruh uji "lolos" padahal tidak pernah menyentuh fitur apa pun.
Penjaga di bawah ini menggagalkan uji kalau sesi tidak sah.
"""
import csv
import io
import json
import sys
import threading
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import requests
import db as D

B = "http://127.0.0.1:8110"
masalah = []

def cek(nama, ok, bukti=""):
    print(f"  {'OK   ' if ok else 'GAGAL'} {nama:54} {bukti}")
    if not ok:
        masalah.append(f"{nama} {bukti}")

def ses(user="kaprodi", sandi="UjiCoba12345"):
    """Login + PENJAGA: pastikan sesi benar-benar sah."""
    s = requests.Session()
    r = s.post(B + "/login", data={"user": user, "sandi": sandi},
               allow_redirects=True)
    if "/login" in r.url:
        raise RuntimeError(f"LOGIN GAGAL untuk {user} — uji tidak sah. "
                           f"Kemungkinan kena rate-limit; tunggu 5 menit.")
    # penjaga kedua: halaman dashboard harus punya penanda sesi
    d = s.get(B + "/dashboard")
    if "Keluar" not in d.text and "/keluar" not in d.text:
        raise RuntimeError("Sesi tidak membawa penanda login — uji tidak sah")
    return s

def jumlah(tabel):
    c = D.buka(D.DB)
    n = c.execute(f"select count(*) from {tabel}").fetchone()[0]
    c.close()
    return n

print("=== SESI ===")
s = ses()
print(f"  login sah sebagai kaprodi; akun={jumlah('akun')} post={jumlah('post')}")

print("\n=== 1. TAMBAH AKUN: tersimpan atau tidak ===")
awal = jumlah("akun")
data_uji = [
    ("username polos", {"nama": "T1", "platform": "instagram", "username": "t1user"}, True),
    ("@handle", {"nama": "T2", "platform": "instagram", "username": "@t2user"}, True),
    ("URL profil", {"nama": "T3", "platform": "instagram",
                    "username": "https://instagram.com/t3user/"}, True),
    ("TikTok URL", {"nama": "T4", "platform": "tiktok",
                    "username": "https://tiktok.com/@t4user"}, True),
    ("platform palsu", {"nama": "T5", "platform": "myspace", "username": "t5user"}, False),
    ("platform kosong", {"nama": "T6", "platform": "", "username": "t6user"}, False),
    ("nama kosong", {"nama": "", "platform": "instagram", "username": "t7user"}, False),
    ("username kosong", {"nama": "T8", "platform": "instagram", "username": ""}, False),
    ("URL postingan", {"nama": "T9", "platform": "instagram",
                       "username": "https://instagram.com/p/XYZ/"}, False),
    ("spasi di username", {"nama": "T10", "platform": "instagram",
                           "username": "user name"}, False),
]
for nama, d, harus_masuk in data_uji:
    sebelum = jumlah("akun")
    s.post(B + "/data-dosen", data={"aksi": "tambah", **d}, allow_redirects=True)
    naik = jumlah("akun") - sebelum
    masuk = naik == 1
    cek(f"tambah: {nama} {'masuk' if harus_masuk else 'ditolak'}",
        masuk == harus_masuk, f"(naik {naik})")

c = D.buka(D.DB)
c.execute("delete from akun where nama like 'T%' and length(nama) <= 3")
c.commit(); c.close()

print("\n=== 2. UBAH BOBOT -> skor harus ikut berubah ===")
import summary as sm
skor_asli = {x["nama"]: x["skor"] for x in sm.summary()["dosen"]}
s.post(B + "/target", data={"konten": "100", "jangkauan": "0",
                            "engagement": "0", "kualitas": "0", "pmb": "0"})
import importlib; importlib.reload(sm)
skor_baru = {x["nama"]: x["skor"] for x in sm.summary()["dosen"]}
cek("bobot 100% konten mengubah skor",
    any(skor_asli.get(k) != skor_baru.get(k) for k in skor_asli),
    f"{sum(1 for k in skor_asli if skor_asli.get(k) != skor_baru.get(k))} berubah")

s.post(B + "/target", data={"konten": "25", "jangkauan": "22",
                            "engagement": "23", "kualitas": "15", "pmb": "15"})
importlib.reload(sm)
cek("bobot dikembalikan -> skor pulih",
    {x["nama"]: x["skor"] for x in sm.summary()["dosen"]} == skor_asli)

print("\n=== 3. HAPUS AKUN -> post & metrik ikut ===")
c = D.buka(D.DB)
c.execute("insert into akun(nama,platform,username) values('HapusUji','instagram','hapus_uji')")
aid = c.execute("select id from akun where username='hapus_uji'").fetchone()[0]
c.execute("insert into post(platform,post_id,akun_id,posted_at,caption,tipe,relevan,tags) "
          "values('instagram','hp1',?,'2026-12-05T00:00:00Z','x','Image',0,'')", (aid,))
c.execute("insert into metrik(platform,post_id,captured_at,likes,comments,views,shares,like_disembunyikan) "
          "values('instagram','hp1','2026-12-09',1,0,0,0,0)")
c.commit(); c.close()

s.post(B + "/data-dosen", data={"aksi": "hapus", "id": aid})
c = D.buka(D.DB)
a = c.execute("select count(*) from akun where id=?", (aid,)).fetchone()[0]
p = c.execute("select count(*) from post where post_id='hp1'").fetchone()[0]
m = c.execute("select count(*) from metrik where post_id='hp1'").fetchone()[0]
c.close()
cek("akun terhapus", a == 0)
cek("post ikut terhapus", p == 0, f"sisa {p}")
cek("metrik ikut terhapus", m == 0, f"sisa {m}")

print("\n=== 4. EKSPOR CSV: caption berbahaya ===")
c = D.buka(D.DB)
aid = c.execute("select id from akun limit 1").fetchone()[0]
c.execute("insert into post(platform,post_id,akun_id,posted_at,caption,tipe,relevan,tags) "
          "values('instagram','csvt','2026-12-05T00:00:00Z')"
          if False else
          "insert into post(platform,post_id,akun_id,posted_at,caption,tipe,relevan,tags) "
          "values('instagram','csvt',?,'2026-12-05T00:00:00Z',"
          "'pakai ; titik-koma, \"kutip\", dan\nbaris baru','Image',0,'')", (aid,))
c.commit(); c.close()
r = s.get(B + "/export/post.csv")
baris = list(csv.reader(io.StringIO(r.text), delimiter=";"))
utuh = any("titik-koma" in sel for b in baris for sel in b)
cek("CSV tetap utuh dengan koma/kutip/newline", utuh)
c = D.buka(D.DB); c.execute("delete from post where post_id='csvt'"); c.commit(); c.close()

print("\n=== 5. LOGOUT benar-benar mati ===")
s2 = ses()
s2.post(B + "/keluar")
r = s2.get(B + "/dashboard", allow_redirects=False)
cek("setelah logout, dashboard menolak", r.status_code in (301, 302), str(r.status_code))

print("\n=== 6. KONKURENSI 6 tulis bersamaan ===")
hasil = {"ok": 0, "gagal": 0}
def tambah(i):
    try:
        ss = ses()
        ss.post(B + "/data-dosen", data={"aksi": "tambah", "nama": f"Konk{i}",
                                         "platform": "instagram",
                                         "username": f"konk_{i}"})
        hasil["ok"] += 1
    except Exception:
        hasil["gagal"] += 1
th = [threading.Thread(target=tambah, args=(i,)) for i in range(6)]
for t in th: t.start()
for t in th: t.join()
c = D.buka(D.DB)
n = c.execute("select count(*) from akun where username like 'konk_%'").fetchone()[0]
c.execute("delete from akun where username like 'konk_%'")
c.commit(); c.close()
cek("6 penulisan bersamaan tersimpan semua", n == 6, f"tersimpan {n}/6")

print(f"\n=== RINGKASAN ===\nmasalah: {len(masalah)}")
for m in masalah:
    print(f"  - {m}")
sys.exit(1 if masalah else 0)
