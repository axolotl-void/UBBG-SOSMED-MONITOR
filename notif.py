"""Penanda 'sudah dibaca' untuk butir notifikasi.

Kenapa tidak dihapus permanen: butir "perhatian" diturunkan dari DATA, bukan
kejadian sekali. Kalau dihapus, masalahnya tetap ada (mis. 11 post tanpa
hashtag) tapi jadi tidak terlihat selamanya — persis yang tidak diinginkan
pada alat audit.

Jadi: tandai dibaca per PENGGUNA, dan pakai SIDIK (fingerprint) isi butir.
Kalau angkanya berubah (11 post -> 12, atau akun bertambah), sidik berubah,
butir muncul lagi sebagai belum dibaca. Masalah yang belum beres akan selalu
kembali; yang benar-benar beres tidak kembali karena butirnya hilang sendiri.
"""
import hashlib

import db


def schema(konek):
    konek.execute("""
        create table if not exists notif_dibaca(
            user text not null,
            sidik text not null,
            waktu text not null,
            primary key (user, sidik)
        )""")


def sidik(p):
    """Fingerprint satu butir. Berubah kalau isi/kebutuhan butir berubah."""
    isi = f"{p.get('jenis','')}|{p.get('teks','')}|{p.get('detail','')}"
    return hashlib.sha1(isi.encode("utf-8")).hexdigest()[:16]


def dibaca(DB, user):
    """Set sidik yang sudah dibaca pengguna ini."""
    if not user:
        return set()
    konek = db.buka(DB)
    try:
        schema(konek)
        return {r[0] for r in konek.execute(
            "select sidik from notif_dibaca where user=?", (user,))}
    finally:
        konek.close()


def tandai(DB, user, daftar_sidik, waktu):
    if not user or not daftar_sidik:
        return 0
    konek = db.buka(DB)
    try:
        schema(konek)
        n = 0
        for s in daftar_sidik:
            n += konek.execute(
                "insert or ignore into notif_dibaca(user, sidik, waktu) values(?,?,?)",
                (user, s, waktu)).rowcount
        konek.commit()
        return n
    finally:
        konek.close()
