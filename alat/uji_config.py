"""Uji config rusak langsung, tanpa importlib.reload (yang mengacaukan)."""
import json
import os
import shutil
import sys
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
os.chdir("/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")

import summary as sm

ASLI = "config.json"
CAD = "config.json.cad"
shutil.copy(ASLI, CAD)

masalah = []
def uji(nama, isi):
    open(ASLI, "w").write(isi)
    os.utime(ASLI, (0, 0))          # paksa mtime berubah -> cfg_segar memuat ulang
    try:
        sm.cfg_segar()
        d = sm.summary()
        print(f"  OK    {nama:32} interaksi={d['kpi'].get('interaksi')} "
              f"dosen={len(d['dosen'])}")
    except Exception as e:
        print(f"  GAGAL {nama:32} {type(e).__name__}: {e}")
        masalah.append(nama)

try:
    print("=== config rusak -> harus jatuh ke bawaan, bukan crash ===")
    uji("JSON rusak", "{rusak: ini bukan json")
    uji("file kosong", "")
    uji("bukan objek", "[1,2,3]")
    uji("tanpa bobot", '{"hashtags": ["ubgg"]}')
    uji("bobot 450", json.dumps({"bobot": {"konten": 90, "jangkauan": 90,
                                          "engagement": 90, "kualitas": 90,
                                          "pmb": 90}, "hashtags": ["ubgg"]}))
    uji("hashtag kosong", '{"hashtags": [], "target_bulanan": {}}')
    uji("target tanpa post", '{"target_bulanan": {"views": 100}}')
    uji("null di mana-mana", '{"bobot": null, "target_bulanan": null, '
                             '"hashtags": null}')
    # config normal harus tetap utuh setelah semua kerusakan
    shutil.copy(CAD, ASLI)
    os.utime(ASLI, (0, 0))
    d = sm.summary()
    print(f"\n  pulih: interaksi={d['kpi'].get('interaksi')} "
          f"dosen={len(d['dosen'])} hashtag={len(sm.CFG['hashtags'])}")
    if d["kpi"].get("interaksi") is None:
        masalah.append("config pulih")
finally:
    shutil.move(CAD, ASLI)

print(f"\nmasalah: {len(masalah)} {masalah}")
