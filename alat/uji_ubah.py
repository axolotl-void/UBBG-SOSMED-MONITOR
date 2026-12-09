"""Uji fitur Ubah akun: nama, username, platform, bentrok, post tetap utuh."""
import shutil
import sqlite3
import sys
import tempfile

sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import requests
import db as D

B = "http://127.0.0.1:8110"
masalah = []


def cek(nama, ok, bukti=""):
    print(f"  {'OK   ' if ok else 'GAGAL'} {nama:56} {bukti}")
    if not ok:
        masalah.append(nama)


s = requests.Session()
r = s.post(B + "/login", data={"user": "kaprodi", "sandi": "UjiCoba12345"},
           allow_redirects=True)
if "/login" in r.url:
    sys.exit("login gagal — uji tidak sah")

# ---- siapkan akun uji dengan post ----
c = D.buka_siap()
c.execute("insert or ignore into akun(nama,platform,username) values('Uji Ubah','instagram','ubah_asal')")
c.commit()
aid = c.execute("select id from akun where username='ubah_asal'").fetchone()[0]
c.execute("insert or ignore into post(platform,post_id,akun_id,posted_at,caption,tipe,relevan,tags) "
          "values('instagram','ubah_p1',?, '2026-12-05T00:00:00Z','x','Image',1,'ubgg')", (aid,))
c.execute("insert or ignore into metrik(platform,post_id,captured_at,likes,comments,views,shares,like_disembunyikan) "
          "values('instagram','ubah_p1','2026-12-09',7,1,0,0,0)")
# akun kedua untuk uji bentrok
c.execute("insert or ignore into akun(nama,platform,username) values('Uji Lain','instagram','ubah_lain')")
c.commit()
aid2 = c.execute("select id from akun where username='ubah_lain'").fetchone()[0]
c.close()
print(f"akun uji: id={aid} @ubah_asal (1 post), id={aid2} @ubah_lain")

def baca(i):
    c = D.buka_siap()
    r = c.execute("select nama, platform, username from akun where id=?", (i,)).fetchone()
    c.close()
    return r

print("\n=== 1. PANEL terbuka lewat ?ubah=<id> ===")
h = s.get(f"{B}/data-dosen?ubah={aid}").text
cek("panel ubah tampil", "panel-ubah-akun" in h)
cek("nilai terisi dari akun", 'value="Uji Ubah"' in h and 'value="ubah_asal"' in h)
cek("tombol Ubah ada di tiap baris", h.count("?ubah=") >= 2)

print("\n=== 2. ubah NAMA saja ===")
s.post(B + "/data-dosen", data={"aksi": "ubah", "id": aid,
                                "nama": "Uji Ubah Baru",
                                "username": "ubah_asal",
                                "platform": "instagram"}, allow_redirects=True)
r = baca(aid)
cek("nama berubah", r[0] == "Uji Ubah Baru", str(r))
cek("username tetap", r[2] == "ubah_asal", str(r))

print("\n=== 3. ubah USERNAME saja (post harus utuh) ===")
c = D.buka_siap()
n0 = c.execute("select count(*) from post where akun_id=?", (aid,)).fetchone()[0]
c.close()
s.post(B + "/data-dosen", data={"aksi": "ubah", "id": aid,
                                "nama": "Uji Ubah Baru",
                                "username": "ubah_baru",
                                "platform": "instagram"}, allow_redirects=True)
r = baca(aid)
c = D.buka_siap()
n1 = c.execute("select count(*) from post where akun_id=?", (aid,)).fetchone()[0]
c.close()
cek("username berubah", r[2] == "ubah_baru", str(r))
cek("post TIDAK terhapus", n1 == n0, f"{n0} -> {n1}")

print("\n=== 4. ubah PLATFORM (post & metrik ikut) ===")
s.post(B + "/data-dosen", data={"aksi": "ubah", "id": aid,
                                "nama": "Uji Ubah Baru",
                                "username": "ubah_baru",
                                "platform": "tiktok"}, allow_redirects=True)
r = baca(aid)
c = D.buka_siap()
p_plat = c.execute("select platform from post where akun_id=?", (aid,)).fetchone()[0]
m_plat = c.execute("select platform from metrik where post_id='ubah_p1'").fetchone()[0]
c.close()
cek("platform akun berubah", r[1] == "tiktok", str(r))
cek("platform post ikut", p_plat == "tiktok", p_plat)
cek("platform metrik ikut", m_plat == "tiktok", m_plat)

print("\n=== 5. BENTROK dengan akun lain ditolak ===")
r = s.post(B + "/data-dosen", data={"aksi": "ubah", "id": aid,
                                    "nama": "Uji Ubah Baru",
                                    "username": "ubah_lain",
                                    "platform": "instagram"}, allow_redirects=True)
now = baca(aid)
cek("bentrok ditolak (data tidak berubah)", now[2] == "ubah_baru", str(now))
cek("pesan bentrok jelas", "sudah terdaftar" in r.text)

print("\n=== 6. masukan tidak sah ===")
for isi, label in (({"username": "user name!", "platform": "instagram"}, "username berspasi"),
                   ({"username": "ubah_baru", "platform": "myspace"}, "platform palsu"),
                   ({"username": "", "platform": "instagram"}, "username kosong (pakai lama)")):
    data = {"aksi": "ubah", "id": aid, "nama": "Uji Ubah Baru", **isi}
    r = s.post(B + "/data-dosen", data=data, allow_redirects=True)
    now = baca(aid)
    print(f"  {label:28} -> akun={now} status={r.status_code}")

print("\n=== 7. akun dengan platform LAMA (cocokkan by platform+username) ===")
# pakai platform yang SUNGGUH ada sekarang, bukan tebakan: kasus di #6 bisa
# mengubah platform, dan memakai nilai basi membuat uji gagal palsu.
_now = baca(aid)
r = s.post(B + "/data-dosen", data={"aksi": "ubah",
                                    "platform_lama": _now[1],
                                    "username_lama": _now[2],
                                    "nama": "Uji Via Lama",
                                    "username": _now[2],
                                    "platform": _now[1]}, allow_redirects=True)
now = baca(aid)
cek("ubah lewat platform_lama+username_lama", now[0] == "Uji Via Lama", str(now))

print("\n=== 8. peran non-pengelola ditolak ===")
s2 = requests.Session()
r2 = s2.post(B + "/login", data={"user": "penguji", "sandi": "SandiUji12345"},
             allow_redirects=True)
print(f"  login penguji: {'sah' if '/login' not in r2.url else 'GAGAL'}")
_sebelum = baca(aid)
s2.post(B + "/data-dosen", data={"aksi": "ubah", "id": aid,
                                 "nama": "Diselundupkan",
                                 "username": _sebelum[2],
                                 "platform": _sebelum[1]}, allow_redirects=True)
now = baca(aid)
cek("peran Pimpinan tidak bisa mengubah", now == _sebelum,
    f"{_sebelum} -> {now}")

# bersihkan
c = D.buka_siap()
c.execute("delete from metrik where post_id='ubah_p1'")
c.execute("delete from post where post_id='ubah_p1'")
c.execute("delete from akun where id in (?,?)", (aid, aid2))
c.commit()
c.close()
print(f"\nmasalah: {len(masalah)} {masalah}")
sys.exit(1 if masalah else 0)
