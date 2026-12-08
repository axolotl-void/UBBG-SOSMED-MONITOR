"""Bukti WAL: pembaca tetap jalan saat penulis aktif.

Sebelum WAL, SQLite mengunci seluruh berkas saat menulis, jadi pembaca
langsung dapat "database is locked". Uji ini menulis terus sambil membaca
terus, dengan koneksi TERPISAH — persis situasi collect.py + dashboard.
"""
import os, shutil, sys, tempfile, threading, time

AKAR = "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR"
sys.path.insert(0, AKAR)
import db

tmp = os.path.join(tempfile.mkdtemp(prefix="wal-"), "uji.db")
shutil.copy(os.path.join(AKAR, "ubbg.db"), tmp)

gagal_baca = []
berhenti = threading.Event()
jumlah_baca = [0]
jumlah_tulis = [0]


def penulis():
    c = db.buka(tmp)
    n = 0
    while not berhenti.is_set():
        try:
            c.execute("UPDATE post SET caption = caption "
                      "WHERE rowid = (SELECT rowid FROM post LIMIT 1)")
            c.commit()
            n += 1
        except Exception as e:
            print("TULIS GAGAL:", e)
            break
    jumlah_tulis[0] = n
    c.close()


def pembaca():
    c = db.buka(tmp)
    while not berhenti.is_set():
        try:
            c.execute("SELECT count(*) FROM post").fetchone()
            jumlah_baca[0] += 1
        except Exception as e:
            gagal_baca.append(str(e))
        time.sleep(0.005)
    c.close()


t1 = threading.Thread(target=penulis)
t2 = threading.Thread(target=pembaca)
t1.start(); t2.start()
time.sleep(3)
berhenti.set()
t1.join(); t2.join()

print(f"tulis: {jumlah_tulis[0]}  baca: {jumlah_baca[0]}  gagal: {len(gagal_baca)}")
if gagal_baca:
    print("contoh error:", gagal_baca[:3])
print("journal_mode:", db.buka(tmp).execute("PRAGMA journal_mode").fetchone()[0])

ok = len(gagal_baca) == 0 and jumlah_tulis[0] > 50 and jumlah_baca[0] > 50
print("\n" + ("LULUS — pembaca tidak pernah diblokir" if ok else "GAGAL"))
for a in ("", "-wal", "-shm"):
    p = tmp + a
    if os.path.exists(p):
        os.remove(p)
sys.exit(0 if ok else 1)
