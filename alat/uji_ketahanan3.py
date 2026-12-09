"""Uji ketahanan yang belum pernah dijalankan.

Yang diuji: aplikasi saat keadaan TIDAK normal — DB kosong, config rusak,
token tidak ada, API mati, data ekstrem. Tujuannya memastikan aplikasi
gagal dengan pesan jelas, bukan 500 atau diam-diam salah.
"""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
os.chdir("/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")

import app as appmod
import db as D

masalah = []
def cek(nama, ok, bukti=""):
    print(f"  {'OK   ' if ok else 'GAGAL'} {nama:52} {bukti}")
    if not ok:
        masalah.append(nama)

def klien():
    k = appmod.app.test_client()
    k.post("/login", data={"user": "penguji", "sandi": "SandiUji12345"},
           headers={"Origin": "http://localhost"})
    return k

ASLI = appmod.DB

print("=== 1. DB BARU KOSONG (tanpa tabel) ===")
tmp = tempfile.mktemp(suffix=".db")
try:
    appmod.DB = tmp
    k = klien()
    for rute in ("/dashboard", "/kinerja", "/platform", "/status", "/laporan",
                 "/postingan", "/data-dosen", "/target", "/pengaturan"):
        r = k.get(rute)
        # /pengaturan butuh akun login; 302 ke /login adalah perilaku benar
        harap = (200, 302) if rute == "/pengaturan" else (200,)
        cek(f"DB kosong: {rute}", r.status_code in harap, str(r.status_code))
finally:
    appmod.DB = ASLI
    os.path.exists(tmp) and os.remove(tmp)

print("\n=== 2. DB DENGAN SKEMA TAPI TANPA DATA ===")
tmp2 = tempfile.mktemp(suffix=".db")
try:
    appmod.DB = tmp2
    import collect
    collect.DB = tmp2
    _c2 = sqlite3.connect(tmp2)
    collect.schema(_c2)
    _c2.commit()
    _c2.close()
    k = klien()
    for rute in ("/dashboard", "/kinerja", "/platform", "/status",
                 "/laporan", "/postingan", "/data-dosen"):
        r = k.get(rute)
        cek(f"tanpa data: {rute}", r.status_code == 200, str(r.status_code))
    # ekspor dari DB kosong
    for f in ("kinerja.csv", "post.csv", "status.csv"):
        r = k.get(f"/export/{f}")
        cek(f"ekspor kosong: {f}", r.status_code == 200, f"{len(r.data)}B")
finally:
    appmod.DB = ASLI
    os.path.exists(tmp2) and os.remove(tmp2)

print("\n=== 3. CONFIG RUSAK / HILANG ===")
cfg_asli = "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR/config.json"
cadangan = cfg_asli + ".bakuji"
shutil.copy(cfg_asli, cadangan)
try:
    # (a) JSON rusak
    open(cfg_asli, "w").write("{rusak: ini bukan json")
    import importlib
    import summary
    try:
        d = summary.summary()
        cek("config JSON rusak: tidak crash", True, "pakai nilai default")
    except Exception as e:
        cek("config JSON rusak: tidak crash", False, f"{type(e).__name__}: {e}")

    # (b) field bobot hilang
    open(cfg_asli, "w").write('{"hashtags": ["ubgg"]}')
    importlib.reload(summary)
    try:
        d = summary.summary()
        cek("config tanpa bobot: tidak crash", True)
    except Exception as e:
        cek("config tanpa bobot: tidak crash", False, f"{type(e).__name__}: {e}")

    # (c) bobot tidak berjumlah 100
    json.dump({"bobot": {"konten": 90, "jangkauan": 90, "engagement": 90,
                         "kualitas": 90, "pmb": 90},
               "hashtags": ["ubgg"]}, open(cfg_asli, "w"))
    importlib.reload(summary)
    try:
        d = summary.summary()
        cek("bobot total 450: tidak NaN/crash", True,
            f"skor={[x['skor'] for x in d['dosen']][:2]}")
    except Exception as e:
        cek("bobot total 450: tidak crash", False, f"{type(e).__name__}: {e}")

    # (d) hashtag kosong
    json.dump({"hashtags": [], "bobot": {}}, open(cfg_asli, "w"))
    importlib.reload(summary)
    try:
        d = summary.summary()
        cek("hashtag kosong: tidak crash", True,
            f"relevan={d['kpi'].get('relevan')}")
    except Exception as e:
        cek("hashtag kosong: tidak crash", False, f"{type(e).__name__}: {e}")
finally:
    shutil.move(cadangan, cfg_asli)
    importlib.reload(summary)

print("\n=== 4. TOKEN API HILANG ===")
env_asli = "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR/.env.TOKEN"
ada_env = os.path.exists(env_asli)
if ada_env:
    shutil.move(env_asli, env_asli + ".bakuji")
try:
    import kredensial
    importlib.reload(kredensial)
    tok, pesan = kredensial.baca()
    cek("token hilang: baca() tidak crash", tok is None,
        f"tok={'ada' if tok else 'None'} pesan={(pesan or '-')[:40]}")
    k = klien()
    r = k.get("/developer")
    cek("token hilang: halaman developer tetap 200", r.status_code == 200)
    r = k.get("/status")
    cek("token hilang: halaman status tetap 200", r.status_code == 200)
    # collector harus menolak dengan pesan, bukan crash
    import subprocess
    p = subprocess.run([sys.executable, "collect.py", "--platform", "instagram"],
                       capture_output=True, text=True, timeout=120)
    gabung = p.stdout + p.stderr
    jelas = any(w in gabung.lower() for w in ("token", "kredensial", "belum diisi"))
    cek("token hilang: collector beri pesan jelas", jelas and p.returncode != 0,
        f"exit={p.returncode}")
finally:
    if ada_env:
        shutil.move(env_asli + ".bakuji", env_asli)

print("\n=== 5. DATA EKSTREM ===")
tmp3 = tempfile.mktemp(suffix=".db")
try:
    appmod.DB = tmp3
    import collect
    collect.DB = tmp3
    _c3 = sqlite3.connect(tmp3)
    collect.schema(_c3)
    _c3.commit()
    c = _c3
    c.execute("insert into akun(nama,platform,username) values(?,?,?)",
              ("Nama " + "x" * 300, "instagram", "panjang" * 60))
    aid = c.execute("select id from akun").fetchone()[0]
    # post dengan nilai metrik ekstrem
    for i, (lk, cm, vw, sh) in enumerate([(0, 0, 0, 0),
                                          (2**31 - 1, 2**31 - 1, 2**31 - 1, 0),
                                          (-5, -5, -5, -5)]):
        c.execute("insert into post(platform,post_id,akun_id,posted_at,caption,tipe,"
                  "relevan,tags) values('instagram',?,?,'2026-12-05T00:00:00Z',"
                  "'x','Image',1,'ubgg')", (f"ex{i}", aid))
        c.execute("insert into metrik(platform,post_id,captured_at,likes,comments,"
                  "views,shares,like_disembunyikan) values('instagram',?,"
                  "'2026-12-09',?,?,?,?,0)", (f"ex{i}", lk, cm, vw, sh))
    c.commit()
    c.close()
    k = klient_ = klien()
    for rute in ("/dashboard", "/kinerja", "/postingan", "/platform"):
        r = k.get(rute)
        cek(f"data ekstrem: {rute}", r.status_code == 200, str(r.status_code))
    # angka negatif tidak boleh merusak total
    import summary
    importlib.reload(summary)
    summary.DB = tmp3
    d = summary.summary()
    tot = d["kpi"].get("interaksi", 0)
    cek("nilai negatif tidak menghasilkan total negatif", tot >= 0, f"total={tot}")
finally:
    appmod.DB = ASLI
    os.path.exists(tmp3) and os.remove(tmp3)

print("\n=== 6. API MATI (jaringan gagal) ===")
# simulasi: token palsu -> collector menangani error HTTP
if ada_env:
    shutil.move(env_asli, env_asli + ".bakuji")
open(env_asli, "w").write('APIFY_TOKEN=token_palsu_untuk_uji\n')
try:
    import subprocess
    p = subprocess.run([sys.executable, "collect.py", "--platform", "instagram",
                        "--limit", "1"], capture_output=True, text=True, timeout=180)
    gabung = (p.stdout + p.stderr).lower()
    cek("token salah: collector tidak crash (traceback)",
        "traceback (most recent call last)" not in gabung, f"exit={p.returncode}")
    cek("token salah: error dicatat ke log",
        "401" in gabung or "auth" in gabung or "gagal" in gabung or "error" in gabung,
        gabung.strip().splitlines()[-1][:70] if gabung.strip() else "-")
finally:
    os.remove(env_asli)
    if ada_env:
        shutil.move(env_asli + ".bakuji", env_asli)

print(f"\n=== RINGKASAN ===\nmasalah: {len(masalah)}")
for m in masalah:
    print(f"  - {m}")
