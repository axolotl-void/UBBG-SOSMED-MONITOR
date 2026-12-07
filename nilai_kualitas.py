"""Isi skor.kualitas secara manual (rubrik sampel), karena tidak ada API-nya.

Rubrik 4 butir, dinilai pada 3 post terbaik dosen per periode:
  1. relevan kampus (bukan liburan/pribadi)
  2. orisinal (bukan repost/foto umum)
  3. caption informatif (menjelaskan kegiatan)
  4. ada wajah/orang (bukan cuma poster teks)

Pakai:
  python3 nilai_kualitas.py                        # lihat daftar yang perlu dinilai
  python3 nilai_kualitas.py "Ully Muzakir" 3 4     # nilai 3 dari 4 butir
"""
import json, sqlite3, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "ubbg.db")
BUTIR = ["relevan_kampus", "orisinal", "caption_informatif", "ada_wajah"]


def nilai(nama, lolos):
    c = sqlite3.connect(DB)
    c.execute("""create table if not exists kualitas(
        periode text, nama text, butir_lolos int, dinilai_oleh text, waktu text,
        primary key(periode, nama))""")
    from datetime import datetime
    per = datetime.now().strftime("%Y-%m")
    c.execute("insert or replace into kualitas(periode,nama,butir_lolos,dinilai_oleh,waktu) values(?,?,?,?,?)",
              (per, nama, lolos, "admin", datetime.now().isoformat(timespec="seconds")))
    c.commit()
    print(f"{nama}: {lolos}/4 butir = {lolos/4*100:.0f}%")


def daftar():
    c = sqlite3.connect(DB)
    print("Dosen yang butuh penilaian kualitas (belum dinilai bulan ini):")
    q = """select a.nama, count(p.post_id) from akun a join post p on p.akun_id=a.id
           where p.relevan=1 group by a.nama order by 2 desc"""
    from datetime import datetime
    per = datetime.now().strftime("%Y-%m")
    for nama, n in c.execute(q):
        ada = c.execute("select butir_lolos from kualitas where periode=? and nama=?", (per, nama)).fetchone() if c.execute(
            "select name from sqlite_master where name='kualitas'").fetchone() else None
        print(f"  {nama:<26} {n:>2} post relevan   {'sudah: ' + str(ada[0]) + '/4' if ada else 'BELUM'}")


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        nilai(sys.argv[1], int(sys.argv[2]))
    else:
        daftar()
