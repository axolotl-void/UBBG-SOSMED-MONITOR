"""Isi skor.kualitas secara manual (rubrik sampel), karena tidak ada API-nya.

Cara utama sekarang lewat UI: halaman Kinerja -> buka "rincian perhitungan"
-> isi butir. Berkas ini disimpan sebagai jalur CLI untuk mengisi BANYAK dosen
sekaligus, yang lebih cepat daripada klik satu per satu.

Rubrik 4 butir, dinilai pada 3 post terbaik dosen per periode:
  1. relevan kampus (bukan liburan/pribadi)
  2. orisinal (bukan repost/foto umum)
  3. caption informatif (menjelaskan kegiatan)
  4. ada wajah/orang (bukan cuma poster teks)

Pakai:
  python3 nilai_kualitas.py                        # lihat daftar yang perlu dinilai
  python3 nilai_kualitas.py "Ully Muzakir" 3        # nilai 3 dari 4 butir
  python3 nilai_kualitas.py --semua 2               # nilai semua yang belum, 2 butir
"""
import os
import sys
from datetime import datetime

import db

DB = os.environ.get("UBBG_DB") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "ubbg.db")
BUTIR = ["relevan_kampus", "orisinal", "caption_informatif", "ada_wajah"]


def _periode():
    """Periode yang sama dengan yang dipakai summary() dan UI: YYYY-MM."""
    return datetime.now().strftime("%Y-%m")


def nilai(nama, lolos, oleh="cli"):
    """Simpan nilai rubrik. Rentang dipaksa 0-4, bukan diterima apa adanya."""
    lolos = max(0, min(4, int(lolos)))
    c = db.buka_siap(DB)
    # Tabel dibuat oleh db.buka_siap() -> collect.schema(). Tidak perlu
    # membuatnya di sini: dulu berkas ini punya skema sendiri sehingga
    # tabelnya bisa berbeda bentuk dengan yang dibaca aplikasi.
    c.execute(
        """insert or replace into kualitas
           (periode, nama, butir_lolos, dinilai_oleh, waktu) values(?,?,?,?,?)""",
        (_periode(), nama, lolos, oleh,
         datetime.now().isoformat(timespec="seconds")))
    c.commit()
    c.close()
    print(f"{nama}: {lolos}/4 butir = {lolos / 4 * 100:.0f}% (periode {_periode()})")


def _nama_pembanding():
    """Nama akun pembanding (mis. UBBG Official) — bukan dosen yang dinilai."""
    import summary as sm
    sm.cfg_segar()
    return {a["nama"].strip().lower()
            for a in sm.CFG.get("accounts", []) if a.get("pembanding")}


def daftar():
    """Tampilkan dosen yang punya post relevan + status penilaiannya."""
    c = db.buka_siap(DB)
    per = _periode()
    banding = _nama_pembanding()
    sudah = {r[0]: r[1] for r in c.execute(
        "select nama, butir_lolos from kualitas where periode=?", (per,))}
    print(f"Periode {per} — dosen dengan post relevan:")
    for nama, n in c.execute("""
            select a.nama, count(p.post_id) from akun a
            join post p on p.akun_id = a.id
            where p.relevan = 1 group by a.nama order by 2 desc"""):
        # akun pembanding bukan dosen: menyertakannya membuat orang menilai
        # akun kampus seolah-olah itu kinerja pribadi seseorang.
        if nama.strip().lower() in banding:
            continue
        status = f"sudah {sudah[nama]}/4" if nama in sudah else "BELUM"
        print(f"  {nama:<30} {n:>2} post relevan   {status}")
    c.close()


def nilai_yang_belum(semua_nama, lolos):
    """Nilai semua dosen yang belum dinilai periode ini."""
    c = db.buka_siap(DB)
    per = _periode()
    sudah = {r[0] for r in c.execute(
        "select nama from kualitas where periode=?", (per,))}
    c.close()
    for nama in semua_nama:
        if nama not in sudah:
            nilai(nama, lolos)


if __name__ == "__main__":
    arg = sys.argv[1:]
    if arg and arg[0] == "--semua":
        lolos = int(arg[1]) if len(arg) > 1 else 0
        c = db.buka_siap(DB)
        nama_semua = [r[0] for r in c.execute(
            """select distinct a.nama from akun a join post p on p.akun_id=a.id
               where p.relevan=1""")]
        c.close()
        nilai_yang_belum(nama_semua, lolos)
    elif len(arg) >= 2:
        nilai(arg[0], arg[1])
    else:
        daftar()
