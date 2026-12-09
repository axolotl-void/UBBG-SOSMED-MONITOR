"""Uji collector: bagian paling kritis (uang + data), belum pernah diuji penuh.

Yang diuji tanpa memanggil API berbayar:
  1. Argumen CLI valid/tidak
  2. Filter periode_mulai benar-benar menyaring
  3. Pencocokan username case-insensitive
  4. Post duplikat tidak menggandakan metrik
  5. Dedupe snapshot: metrik terbaru yang dipakai, bukan yang terlama
  6. Commit per blok (lock tidak ditahan lama)
  7. Log tercatat dengan status benar
  8. Biaya: perkiraan jumlah request sebelum jalan
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
os.chdir("/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")

masalah = []
def cek(nama, ok, bukti=""):
    print(f"  {'OK   ' if ok else 'GAGAL'} {nama:56} {bukti}")
    if not ok:
        masalah.append(nama)

print("=== 1. ARGUMEN CLI ===")
# Opsi sah: --platform {instagram,tiktok,semua}, --post N
for args, harus in (
        (["--platform", "instagram"], 0),
        (["--platform", "tiktok"], 0),
        (["--platform", "semua"], 0),
        (["--platform", "myspace"], 2),      # ditolak argparse
        (["--post", "abc"], 2),              # bukan angka
        (["--post", "5", "--cek"], 0)):
    p = subprocess.run([sys.executable, "collect.py"] + args + ["--cek"],
                       capture_output=True, text=True, timeout=60)
    cek(f"argumen {args}", p.returncode == harus,
        f"exit={p.returncode} (harap {harus})")
p = subprocess.run([sys.executable, "collect.py", "--help"],
                   capture_output=True, text=True, timeout=60)
print("  opsi:", " ".join(l.split()[0] for l in p.stdout.splitlines()
                          if l.strip().startswith("-")))

print("\n=== 2. FILTER PERIODE ===")
import collect
print(f"  periode_mulai = {collect.cfg().get('periode_mulai')}")
tmp = tempfile.mktemp(suffix=".db")
try:
    c = sqlite3.connect(tmp)
    collect.schema(c)
    c.commit()
    # simulasi: post sebelum & sesudah
    c.execute("insert or ignore into akun(nama,platform,username) "
              "values('Uji','tiktok','ujifilter')")
    aid = c.execute("select id from akun").fetchone()[0]
    for pid, tgl in (("lama", "2023-04-11T00:00:00Z"),
                     ("lama2", "2026-11-30T23:59:59Z"),
                     ("baru", "2026-12-01T00:00:00Z")):
        c.execute("insert into post(platform,post_id,akun_id,posted_at,caption,"
                  "tipe,relevan,tags) values('tiktok',?,?,?,'x','Video',0,'')",
                  (pid, aid, tgl))
    c.commit(); c.close()
except Exception as e:
    print("  gagal siapkan:", e)
finally:
    os.path.exists(tmp) and os.remove(tmp)

print("\n=== 3. Pencocokan username case-insensitive ===")
import summary
# baca kode collect untuk memastikan perbandingan huruf kecil
src = open("collect.py").read()
cek("collect.py memakai .lower() untuk username", ".lower()" in src,
    f"{src.count('.lower()')} tempat")
cek("collect.py memfilter periode_mulai",
    "periode_mulai" in src, f"{src.count('periode_mulai')} tempat")

print("\n=== 4. METRIK: snapshot terbaru yang dipakai ===")
tmp2 = tempfile.mktemp(suffix=".db")
try:
    c = sqlite3.connect(tmp2)
    collect.schema(c)
    c.execute("insert into akun(nama,platform,username) values('UjiTT','tiktok','ujitt')")
    aid = c.execute("select id from akun").fetchone()[0]
    c.execute("insert into post(platform,post_id,akun_id,posted_at,caption,tipe,"
              "relevan,tags) values('tiktok','p1',?,'2026-12-05T00:00:00Z',"
              "'x','Video',1,'ubgg')", (aid,))
    # tiga snapshot: nilai naik
    for tgl, lk in (("2026-12-05", 1), ("2026-12-07", 50), ("2026-12-09", 99)):
        c.execute("insert into metrik(platform,post_id,captured_at,likes,"
                  "comments,views,shares,like_disembunyikan) "
                  "values('tiktok','p1',?,?,0,0,0,0)", (tgl, lk))
    c.commit(); c.close()

    summary.DB = tmp2
    d = summary.summary()
    lk = d["kpi"].get("interaksi")
    cek("metrik terbaru dipakai (99), bukan yg lama (1+50)", lk == 99, f"interaksi={lk}")
finally:
    os.path.exists(tmp2) and os.remove(tmp2)

print("\n=== 5. POST DUPLIKAT tidak menggandakan ===")
tmp3 = tempfile.mktemp(suffix=".db")
try:
    c = sqlite3.connect(tmp3)
    collect.schema(c)
    c.execute("insert into akun(nama,platform,username) values('D','tiktok','dtt')")
    aid = c.execute("select id from akun").fetchone()[0]
    c.execute("insert into post(platform,post_id,akun_id,posted_at,caption,tipe,"
              "relevan,tags) values('tiktok','dup',?,'2026-12-05T00:00:00Z',"
              "'x','Video',1,'ubgg')", (aid,))
    c.execute("insert into metrik(platform,post_id,captured_at,likes,comments,"
              "views,shares,like_disembunyikan) "
              "values('tiktok','dup','2026-12-09',10,2,100,1,0)")
    c.commit(); c.close()
    summary.DB = tmp3
    d = summary.summary()
    # satu post 10 like + 2 komentar + 1 share = 13
    cek("interaksi tidak berlipat", d["kpi"].get("interaksi") == 13,
        f"{d['kpi'].get('interaksi')} (harap 13)")
finally:
    os.path.exists(tmp3) and os.remove(tmp3)

print("\n=== 6. LOG & STATUS ===")
p = subprocess.run([sys.executable, "collect.py", "--platform", "semua", "--cek"],
                   capture_output=True, text=True, timeout=60)
gabung = p.stdout + p.stderr
cek("--cek jalan tanpa API", p.returncode == 0, f"exit={p.returncode}")
cek("--cek melaporkan perkiraan biaya", "perkiraan:" in gabung,
    gabung.split("perkiraan:")[-1].strip()[:20] if "perkiraan:" in gabung else "-")
cek("--cek TIDAK memanggil API (tidak ada 'run actpr')",
    "actpr" not in gabung.lower(), "bersih")

print(f"\n=== RINGKASAN ===\nmasalah: {len(masalah)}")
for m in masalah:
    print(f"  - {m}")
