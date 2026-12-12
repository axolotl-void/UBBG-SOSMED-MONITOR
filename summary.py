"""Dashboard Monitoring Kinerja Dosen — UBBG. Data dari ubbg.db (hasil collect.py).

Semua angka dihitung dari DB. Tidak ada angka contoh. Panel yang datanya belum ada
ditandai eksplisit sebagai belum tersedia, bukan diisi 0.

Jalan: python3 app.py  -> http://127.0.0.1:8099
"""
import copy
import json, os, re, sqlite3
import db
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("UBBG_DB") or os.path.join(HERE, "ubbg.db")
CFG_PATH = os.environ.get("UBBG_CFG") or os.path.join(HERE, "config.json")

# Nilai cadangan kalau config.json hilang/rusak. Tanpa ini, satu koma salah di
# config.json membuat SELURUH dashboard 500 — dan gejalanya membingungkan karena
# berkasnya sendiri terlihat wajar. Bobot sengaja berjumlah 100.
CFG_BAWAAN = {
    "hashtags": ["ubgg", "ubbgbermutu", "ubbgmaju", "kampusberdampak",
                 "diktisaintekberdampak"],
    "hashtag_pmb": ["pmb", "pmbubbg", "penerimaanmahasiswabaru"],
    "catatan_tag": "",
    "bobot": {"konten": 25, "jangkauan": 22, "engagement": 23,
              "kualitas": 15, "pmb": 15},
    "bobot_lama": {},
    "target_bulanan": {"post": 8, "views": 5000, "engagement": 300, "pmb": 2},
    "ambang": [
        {"min": 85, "label": "Sangat Baik", "warna": "hijau"},
        {"min": 70, "label": "Baik", "warna": "hijau-muda"},
        {"min": 55, "label": "Cukup", "warna": "kuning"},
        {"min": 0, "label": "Perlu Perhatian", "warna": "merah"},
    ],
    "accounts": [],
    "periode_mulai": "2026-12-01",
    "catatan_periode": "",
}


def _lengkapi(cfg):
    """Isi field yang hilang dari CFG_BAWAAN tanpa menimpa yang sudah ada.

    Sub-dict juga dilengkapi: config lama/terpotong sering punya
    "target_bulanan" tapi tanpa kunci "post", dan itu dulu memicu
    KeyError: 'post' di tengah perhitungan KPI.
    """
    if not isinstance(cfg, dict):
        return copy.deepcopy(CFG_BAWAAN)
    for k, v in CFG_BAWAAN.items():
        # tipe salah (null/angka di tempat list/dict) harus DIGANTI, bukan
        # dibiarkan: `"ambang": null` dulu lolos lalu KeyError: -1 saat
        # menghitung label skor.
        if k not in cfg or (v is not None and
                            not isinstance(cfg[k], type(v))):
            cfg[k] = copy.deepcopy(v)
        elif isinstance(v, dict) and isinstance(cfg[k], dict):
            for kk, vv in v.items():
                cfg[k].setdefault(kk, copy.deepcopy(vv))
    return cfg


def _muat_cfg():
    """Baca config.json. Kalau hilang atau rusak, pakai nilai bawaan.

    Dulu fungsi ini membiarkan JSONDecodeError naik, jadi satu karakter salah
    membuat semua halaman mati. Sekarang kegagalan config hanya menurunkan
    aplikasi ke nilai bawaan — dashboard tetap bisa dibuka untuk memperbaiki.
    """
    try:
        with open(CFG_PATH) as f:
            return _lengkapi(json.load(f))
    except (OSError, ValueError) as e:
        print(f"PERINGATAN: config.json tidak terbaca ({e}); memakai nilai bawaan.")
        return _lengkapi({})


# CFG dimuat ulang otomatis kalau file berubah.
#
# BUG yang diperbaiki: dulu CFG = json.load(...) dieksekusi SEKALI saat import.
# Akibatnya menyimpan bobot baru di /target hanya mengubah file, sedangkan skor
# tetap dihitung dengan bobot lama sampai proses server di-restart. Terbukti:
# file jadi v999/40-20-20-10-10 tapi aplikasi masih pakai v5/25-22-23-15-15.
#
# Solusi: simpan mtime file, dan baca ulang hanya kalau mtime berbeda. Murah
# (satu stat() per permintaan) dan tetap memakai satu objek CFG supaya 12 tempat
# pemakaian di summary.py/app.py tidak perlu diubah.
CFG = _muat_cfg()
_CFG_MTIME = os.path.getmtime(CFG_PATH)


def cfg_segar():
    """Pastikan CFG mencerminkan isi config.json terbaru."""
    global CFG, _CFG_MTIME
    try:
        m = os.path.getmtime(CFG_PATH)
    except OSError:
        return CFG
    if m != _CFG_MTIME:
        CFG = _muat_cfg()
        _CFG_MTIME = m
    return CFG

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
         "Agustus", "September", "Oktober", "November", "Desember"]


def x100(v, maks):
    """Normalisasi 0-100, aman terhadap maks 0."""
    if not maks:
        return 0.0
    return max(0.0, min(100.0, v / maks * 100))


def label_skor(s):
    cfg_segar()
    for a in CFG["ambang"]:
        if s >= a["min"]:
            return a["label"], a["warna"]
    return CFG["ambang"][-1]["label"], CFG["ambang"][-1]["warna"]


def link_post(platform, username, post_id):
    """URL asli postingan, atau None kalau tidak bisa dipastikan.

    Kenapa divalidasi ketat: nilai ini masuk ke atribut href. Kalau post_id
    bohong (mis. berisi `"><script>`), halaman bisa disusupi. Pola yang
    diizinkan hanya bentuk ID asli tiap platform: huruf, angka, minus,
    underscore. Selain itu -> None, dan UI menampilkan "link belum ada".

    Bentuk URL (diperiksa 8 Des 2026):
      IG     : https://www.instagram.com/p/{shortcode}/
      TikTok : https://www.tiktok.com/@{user}/video/{video_id}
    """
    if not post_id:
        return None
    pid = str(post_id).strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{5,64}", pid):
        return None
    platform = (platform or "").lower()
    if platform == "instagram":
        return f"https://www.instagram.com/p/{pid}/"
    if platform == "tiktok":
        user = str(username or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_.]{2,40}", user):
            return None
        return f"https://www.tiktok.com/@{user}/video/{pid}"
    if platform == "facebook":
        # FB tidak punya shortcode seperti IG. ID postingan berupa angka panjang
        # dan URL kanonisnya /{id} maupun /permalink.php?story_fbid=…&id=…
        # Dua bentuk ini yang paling tahan lama; bentuk /{username}/posts/{id}
        # sering butuh login. Username boleh ID numerik (/profile.php) atau
        # nama halaman — keduanya valid di jalur /{user}/posts/{id}.
        user = str(username or "").strip()
        if re.fullmatch(r"\d{5,}", pid):
            if re.fullmatch(r"\d{5,}", user):
                return f"https://www.facebook.com/permalink.php?story_fbid={pid}&id={user}"
            if re.fullmatch(r"[A-Za-z0-9._-]{3,80}", user):
                return f"https://www.facebook.com/{user}/posts/{pid}"
            return f"https://www.facebook.com/{pid}"
        return None
    return None


def iso(dt):
    """Terima ISO string maupun epoch detik (TikTok pakai epoch)."""
    if dt is None:
        return None
    if isinstance(dt, (int, float)):
        return datetime.fromtimestamp(dt, timezone.utc)
    try:
        return datetime.fromisoformat(str(dt).replace("Z", "+00:00"))
    except ValueError:
        return None


def jumlah_akun_jenis(jenis):
    """Hitung akun per jenis ('dosen' | 'prodi' | 'pembanding').

    Sumber = tabel `akun`, bukan config.json: akun yang ditambah lewat
    /data-dosen harus ikut terhitung. Kalau DB belum punya kolom `jenis`
    (instalasi sangat lama), kembalikan 0 alih-alih melempar — kartu dashboard
    lebih baik tampil 0 daripada halaman 500.
    """
    try:
        konek = db.buka_siap(DB)
        try:
            return konek.execute("select count(*) from akun where jenis=?",
                                 (jenis,)).fetchone()[0]
        finally:
            konek.close()
    except Exception:
        return 0


def summary():
    # Baca ulang config kalau file berubah. Tanpa ini, menyimpan bobot baru
    # hanya mengubah config.json sementara skor tetap dihitung dengan bobot
    # lama sampai server di-restart.
    cfg_segar()
    # DB belum ada (pindah server, restore gagal, DB terhapus) BUKAN alasan
    # mengembalikan dict cacat. Dulu di sini `return {"kosong": True}` — dict
    # tanpa kunci "platform"/"bobot"/"kpi" — sehingga pemanggil meledak dengan
    # KeyError 'platform' dan pengguna melihat traceback Werkzeug raksasa untuk
    # masalah sepele. Sekarang DB dibuat kosong (skema penuh, nol baris); semua
    # halaman tampil dengan angka 0 dan satu pesan "belum ada data".
    c = db.buka_siap(DB)
    c.row_factory = sqlite3.Row

    akun = [dict(r) for r in c.execute(
        "select id, nama, platform, username, terverifikasi from akun")]
    posts = [dict(r) for r in c.execute("""
        select p.*, a.nama, a.username, m.likes, m.comments, m.views, m.shares,
               m.like_disembunyikan
        from post p join akun a on a.id=p.akun_id
        left join metrik m on m.post_id=p.post_id and m.platform=p.platform
          and m.captured_at=(select max(captured_at) from metrik
                             where post_id=p.post_id and platform=p.platform)""")]

    for p in posts:
        if p["relevan_manual"] is not None:
            p["relevan"] = p["relevan_manual"]
        p["_dt"] = iso(p["posted_at"])
        # URL asli postingan. Divalidasi ketat: post_id hanya huruf/angka/-/_
        # supaya tidak bisa dipakai menyusupkan URL lain ke dalam atribut href.
        # Link dari DB didahulukan. Untuk Facebook, aktor mengembalikan URL
        # kanonis berisi `pfbid...` yang TIDAK bisa direkonstruksi dari
        # postId — jadi kalau ada, pakai apa adanya.
        p["link_post"] = (p.get("link") or "") or link_post(
            p["platform"], p["username"], p["post_id"])

    log = [dict(r) for r in c.execute(
        "select * from kolektor_log where waktu=(select max(waktu) from kolektor_log)")]
    kualitas = {r["nama"]: r["butir_lolos"] for r in c.execute(
        "select nama, butir_lolos from kualitas where periode=?",
        (datetime.now().strftime("%Y-%m"),))} if c.execute(
        "select name from sqlite_master where name='kualitas'").fetchone() else {}

    # ---------- periode aktif ----------
    dts = [p["_dt"] for p in posts if p["_dt"]]
    bln = Counter((d.year, d.month) for d in dts)
    if bln:
        th, mo = max(bln)
    else:
        now = datetime.now()
        th, mo = now.year, now.month
    label_periode = f"{BULAN[mo - 1]} {th}"
    berjalan = (th, mo) == (datetime.now().year, datetime.now().month)

    pmb_tags = set(t.lower() for t in CFG["hashtag_pmb"])
    bobot = CFG["bobot"]
    target = CFG["target_bulanan"]

    # ---------- KPI ----------
    rel = [p for p in posts if p["relevan"]]
    rel_periode = [p for p in rel if p["_dt"] and (p["_dt"].year, p["_dt"].month) == (th, mo)]
    prev = (th - 1, 12) if mo == 1 else (th, mo - 1)
    rel_prev = [p for p in rel if p["_dt"] and (p["_dt"].year, p["_dt"].month) == prev]

    def delta(now_v, prev_v):
        if not prev_v:
            return None
        return round((now_v - prev_v) / prev_v * 100)

    # Perbandingan HARUS case-insensitive: config menulis "UBBG Official"
    # sedangkan DB menyimpan "Ubbg Official". Dengan pencocokan persis, akun
    # pembanding lolos filter dan ikut dihitung sebagai dosen — terbukti
    # menyumbang 250 dari 260 interaksi di kartu KPI.
    # `pembanding: true` (cara lama) ATAU `jenis: "pembanding"` (cara baru).
    # Dua-duanya diterima supaya config lama tidak perlu ditulis ulang sekaligus.
    pembanding = {a["nama"].strip().lower()
                  for a in CFG["accounts"]
                  if a.get("pembanding") or (a.get("jenis") or "").lower() == "pembanding"}

    def bukan_pembanding(p):
        return (p["nama"] or "").strip().lower() not in pembanding

    # KPI hanya menghitung dosen, bukan akun pembanding — kalau tidak, angka kartu
    # tidak akan sama dengan jumlah kolom tabel (temuan saat review UI).
    rel_dosen = [p for p in rel_periode if bukan_pembanding(p)]
    rel_prev_dosen = [p for p in rel_prev if bukan_pembanding(p)]
    tot = lambda lst, k: sum((p.get(k) or 0) for p in lst)

    # semua post DOSEN di periode ini (relevan maupun tidak) — dipakai untuk
    # kartu Interaksi & Tayangan supaya angkanya total sebenarnya.
    semua_periode = [p for p in posts
                     if p["_dt"] and (p["_dt"].year, p["_dt"].month) == (th, mo)
                     and bukan_pembanding(p)]

    # semua post periode ini dari SELURUH akun, termasuk pembanding.
    # Dipakai kartu "Total konten": pertanyaannya "berapa yang diunggah
    # bulan ini", bukan "berapa yang dinilai".
    per_semua_akun = [p for p in posts
                      if p["_dt"] and (p["_dt"].year, p["_dt"].month) == (th, mo)]

    # Tanggal hari ini menurut WIB (UTC+7) — server memakai UTC, sehingga
    # "hari ini" versi UTC bisa berarti kemarin bagi pengguna di Aceh.
    hari_ini = (datetime.utcnow() + timedelta(hours=7)).strftime("%Y-%m-%d")

    kpi = {
        "dosen_terpantau": len({p["nama"] for p in rel_dosen}),
        "konten": len(rel_dosen),
        # TOTAL KONTEN periode ini dari SELURUH akun yang dipantau —
        # termasuk akun pembanding (UBBG Official) dan post tanpa hashtag.
        # Ini beda dari "konten" (yang hanya post berhashtag resmi): satu
        # mengukur volume publikasi, satu mengukur kepatuhan hashtag.
        # Dipakai di kartu pertama dashboard.
        "konten_semua_akun": len(per_semua_akun),
        "konten_semua_dosen": len(semua_periode),
        # KONTEN HARI INI — dihitung dari tanggal posting asli (`posted_at`),
        # bukan tanggal pengambilan. Artinya angkanya baru benar SETELAH
        # collector berjalan; dengan cron mingguan kartu ini akan 0 hampir
        # selalu, dan itu ditulis apa adanya di template (label "data per").
        "konten_hari_ini": len([p for p in per_semua_akun
                                if str(p.get("posted_at") or "")[:10] == hari_ini]),
        "konten_hari_ini_dosen": len([p for p in semua_periode
                                      if str(p.get("posted_at") or "")[:10] == hari_ini]),
        # JUMLAH AKUN per jenis. Sumbernya tabel `akun` (yang benar-benar
        # dipindai), bukan config — supaya akun yang ditambah lewat UI ikut
        # terhitung. `jenis` baru ada sejak 12 Des; DB lama otomatis 'dosen'
        # lalu dikoreksi _sinkron_jenis() di app.py.
        "akun_dosen": jumlah_akun_jenis("dosen"),
        "akun_prodi": jumlah_akun_jenis("prodi"),
        "akun_pembanding": jumlah_akun_jenis("pembanding"),
        # Jumlah AKUN yang dipantau (IG dan TikTok dihitung terpisah).
        # Dulu kunci ini tidak ada, sehingga halaman login memakai
        # len(CFG["accounts"]) sebagai cadangan dan menampilkan angka config
        # (4) padahal DB berisi 9 akun.
        "jumlah_akun": len({(a["platform"], a["username"]) for a in akun}),
        # TOTAL semua post dosen (bukan hanya berhashtag): ini ukuran
        # jangkauan, bukan ukuran kepatuhan hashtag.
        "interaksi": (tot(semua_periode, "likes") + tot(semua_periode, "comments")
                      + tot(semua_periode, "shares")),
        # rincian agar angka bisa dipertanggungjawabkan: "260" itu dari mana
        "interaksi_like": tot(semua_periode, "likes"),
        "interaksi_komentar": tot(semua_periode, "comments"),
        "interaksi_share": tot(semua_periode, "shares"),
        "interaksi_post": len(semua_periode),
        "interaksi_dosen": len({p["nama"] for p in semua_periode}),
        # berapa di antaranya yang masuk hitungan skor (berhashtag resmi)
        "interaksi_post_relevan": len(rel_dosen),
        # Tayangan HANYA dihitung dari post yang benar-benar punya angka views.
        # Instagram tidak mempublikasikan views untuk foto, jadi post IG tidak
        # boleh masuk penyebut maupun pembilang — kalau ikut, angkanya tampak
        # "kecil" padahal sebenarnya memang tidak diukur.
        "tayangan_tiktok": sum((p.get("views") or 0) for p in semua_periode
                               if p.get("views") is not None),
        # views 100% NULL di snapshot ini -> tampilkan "—", bukan "0".
        # "0 tayangan" menyiratkan sudah diukur dan hasilnya nol; itu berbeda.
        "ada_views": any(p.get("views") is not None for p in semua_periode),
        # rincian sumber: berapa post yang diukur dan total tayangannya.
        # Tanpa ini, "9" tidak bisa dipertanggungjawabkan — 9 apa?
        "tayangan_post": sum(1 for p in semua_periode if p.get("views") is not None),
        "tayangan_total_post": len(semua_periode),
        "tayangan_platform": sorted({
            p["platform"] for p in semua_periode if p.get("views") is not None}),
        # post yang views-nya kosong (IG: aktor tidak mengirim field views)
        "tayangan_tanpa_data": sum(1 for p in semua_periode if p.get("views") is None),
        "tayangan_ig": sum(1 for p in semua_periode
                           if p["platform"] == "instagram"),
        "tayangan_dosen_ukur": len({p["nama"] for p in semua_periode
                                    if p.get("views") is not None}),
        "delta_konten": delta(len(rel_dosen), len(rel_prev_dosen)),
        "delta_interaksi": delta(
            tot(rel_dosen, "likes") + tot(rel_dosen, "comments") + tot(rel_dosen, "shares"),
            tot(rel_prev_dosen, "likes") + tot(rel_prev_dosen, "comments") + tot(rel_prev_dosen, "shares")),
        "delta_tayangan": delta(
            sum((p.get("views") or 0) for p in rel_dosen),
            sum((p.get("views") or 0) for p in rel_prev_dosen)),
    }
    # ringkasan akun pembanding ditampilkan terpisah, jelas bukan bagian penilaian
    kpi["pembanding_post"] = len(rel_periode) - len(rel_dosen)
    kpi["pembanding_interaksi"] = (
        tot(rel_periode, "likes") + tot(rel_periode, "comments") + tot(rel_periode, "shares")
        - kpi["interaksi"])

    # ---------- progres terhadap target bulanan (dipakai meter di kartu KPI) ----------
    # Semua angka nyata dari CFG + DB. Tujuannya mengisi ruang kosong di kaki
    # kartu dengan informasi yang bisa ditindak, bukan hiasan.
    def _pct(nilai, target_v):
        """Persen capaian 0-100, satu desimal.

        Dulu dibulatkan ke int: 2/1200 = 0.17% jadi 0, lalu kartu menampilkan
        "0%" padahal ada 2 interaksi — angka bertabrakan dengan datanya.
        Satu desimal cukup untuk membedakan 0.2% dari 0%.
        """
        if not target_v:
            return None
        return min(round(nilai / target_v * 100, 1), 100)

    # Jumlah dosen diambil dari TABEL `akun` (sumber kebenaran), bukan
    # config.json["accounts"]. Dulu config dipakai, dan karena config hanya
    # berisi 4 dosen sementara tabel berisi 5, kartu menampilkan "4/4 = 100%"
    # padahal daftar peringkat di halaman yang sama berisi 5 dosen. Akibat
    # lanjutan: target konten/interaksi membagi dengan angka yang salah.
    #
    # Akun pembanding (UBBG Official) tetap dikecualikan: dia bukan dosen yang
    # dinilai. Nama variabel sengaja `_user_banding` — memakai `pembanding`
    # akan menimpa set nama di atas dan membuat UBBG Official masuk peringkat.
    # `pembanding: true` (lama) ATAU `jenis: "pembanding"` (baru) — dua-duanya
    # diterima supaya config lama tetap sah. Tanpa dukungan `jenis`, akun
    # pembanding ikut terhitung sebagai dosen dan penyebut cakupan jadi 12
    # padahal daftar peringkat berisi 11.
    _pb = [a for a in CFG.get("accounts", [])
           if a.get("pembanding") or (a.get("jenis") or "").lower() == "pembanding"]
    _user_banding = {str(a.get(k) or "").lower()
                     for a in _pb for k in ("ig", "tiktok", "facebook")}
    _user_banding.discard("")
    try:
        _c = db.buka_siap(DB)
        # satu nama = satu dosen, walau dia punya IG dan TikTok sekaligus.
        # Pembanding dibuang berdasarkan USERNAME, karena penandanya ada di
        # sana (nama bisa dieja berbeda antara config dan tabel).
        _nama = {}
        _akun_unik = set()
        for _n, _u, _p in _c.execute("select nama, username, platform from akun"):
            _akun_unik.add((_p, _u))
            if str(_u or "").lower() in _user_banding:
                continue
            _nama[_n] = True
        _c.close()
        jumlah_dosen = len(_nama) or len({p["nama"] for p in rel_dosen}) or 1
        jumlah_akun = len(_akun_unik) or 1
    except Exception:
        jumlah_dosen = len({p["nama"] for p in rel_dosen}) or 1
        jumlah_akun = len({(a["platform"], a["username"]) for a in akun}) or 1

    kpi["target"] = {
        "dosen_cakupan": _pct(len({p["nama"] for p in rel_dosen}), jumlah_dosen),
        "dosen_terdaftar": jumlah_dosen,
        "konten": _pct(len(rel_dosen), target["post"] * max(jumlah_dosen, 1)),
        "konten_target": target["post"] * max(jumlah_dosen, 1),
        # target volume untuk SELURUH akun: 8 post x jumlah akun.
        # Dasar per-akun (bukan per-dosen) karena kartunya menghitung akun,
        # termasuk UBBG Official.
        "konten_semua_target": target["post"] * max(jumlah_akun, 1),
        "konten_semua": _pct(kpi["konten_semua_akun"],
                             target["post"] * max(jumlah_akun, 1)),
        "interaksi": _pct(kpi["interaksi"], target["engagement"] * max(jumlah_dosen, 1)),
        "interaksi_target": target["engagement"] * max(jumlah_dosen, 1),
        # Target tayangan memakai jumlah DOSEN YANG DIUKUR, bukan semua dosen:
        # dosen yang tidak punya post berview tidak mungkin mencapai target,
        # sehingga persentasenya selalu tampak gagal padahal bukan salahnya.
        "tayangan": _pct(kpi["tayangan_tiktok"],
                         target["views"] * max(kpi["tayangan_dosen_ukur"], 1)),
        "tayangan_target": target["views"] * max(kpi["tayangan_dosen_ukur"], 1),
        "tayangan_dosen_ukur": kpi["tayangan_dosen_ukur"],
    }

    # ---------- platform ----------
    per_plat = defaultdict(lambda: {"post": 0, "likes": 0, "comments": 0, "views": 0, "shares": 0})
    for p in rel_dosen:
        d = per_plat[p["platform"]]
        d["post"] += 1
        d["likes"] += p["likes"] or 0
        d["comments"] += p["comments"] or 0
        d["views"] += p["views"] or 0
        d["shares"] += p["shares"] or 0
    platform = []
    for k in ("instagram", "tiktok", "facebook"):
        d = per_plat.get(k, {"post": 0, "likes": 0, "comments": 0, "views": 0, "shares": 0})
        # `tersedia` bukan lagi "facebook selalu tidak tersedia". Facebook
        # DIDUKUNG sejak collector FB ditambahkan (apify/facebook-posts-scraper,
        # halaman publik saja). Penanda sekarang berarti: platform ini punya
        # post di periode ini. Dengan begitu halaman berhenti menulis
        # "belum tersedia" padahal datanya ada.
        platform.append({"nama": k, "tersedia": d["post"] > 0, **d})

    # ---------- per dosen + skor ----------
    def _kosong():
        return {"post": 0, "relevan": 0, "post_periode": 0, "likes": 0,
                "comments": 0, "shares": 0, "views": 0, "pmb": 0, "platform": set(),
                # TOTAL semua post periode ini (relevan maupun tidak) — dipakai
                # kartu peringkat di dashboard supaya angkanya bukan hanya
                # post berhashtag.
                "total_post": 0, "total_likes": 0, "total_comments": 0,
                "total_views": 0, "total_shares": 0}
    dosen = defaultdict(_kosong)
    # pembanding & bukan_pembanding sudah didefinisikan di atas (dipakai KPI)
    for p in posts:
        d = dosen[p["nama"]]
        d["post"] += 1
        d["platform"].add(p["platform"])
        # akumulasi total periode (semua post, tanpa syarat hashtag)
        if p["_dt"] and (p["_dt"].year, p["_dt"].month) == (th, mo):
            d["total_post"] += 1
            d["total_likes"] += p["likes"] or 0
            d["total_comments"] += p["comments"] or 0
            d["total_views"] += p["views"] or 0
            d["total_shares"] += p["shares"] or 0
        if not p["relevan"]:
            continue
        d["relevan"] += 1
        if p["_dt"] and (p["_dt"].year, p["_dt"].month) == (th, mo):
            d["post_periode"] += 1
            d["likes"] += p["likes"] or 0
            d["comments"] += p["comments"] or 0
            d["shares"] += p["shares"] or 0
            d["views"] += p["views"] or 0
            if pmb_tags & set((p["tags"] or "").split(",")):
                d["pmb"] += 1

    # buang akun pembanding dari daftar skor dosen (pencocokan case-insensitive)
    for nama in [a["nama"] for a in akun if a["nama"].strip().lower() not in pembanding]:
        dosen.setdefault(nama, _kosong())
    for nama in list(dosen):
        if nama.strip().lower() in pembanding:
            dosen.pop(nama)

    maks = {
        "konten": max([d["post_periode"] for d in dosen.values()] + [1]),
        "jangkauan": max([d["views"] for d in dosen.values()] + [1]),
        "engagement": max([d["likes"] + d["comments"] + d["shares"] for d in dosen.values()] + [1]),
        "pmb": max([d["pmb"] for d in dosen.values()] + [1]),
    }
    baris = []
    for nama, d in dosen.items():
        eng = d["likes"] + d["comments"] + d["shares"]
        # normalisasi terhadap TARGET bulanan, bukan terhadap dosen tertinggi:
        # supaya dosen yang hanya posting 1x tidak otomatis dapat nilai 100.
        k_val = x100(d["post_periode"], target["post"])
        j_val = x100(d["views"], target["views"]) if d["views"] else None
        e_val = x100(eng, target["engagement"]) if eng else None
        q_lolos = kualitas.get(nama)
        q_val = q_lolos / 4 * 100 if q_lolos is not None else None
        p_val = x100(d["pmb"], target["pmb"]) if d["pmb"] else None

        # bobot dinormalisasi ulang ke komponen yang benar-benar ada datanya
        pasangan = [(k_val, bobot["konten"]), (j_val, bobot["jangkauan"]),
                    (e_val, bobot["engagement"]), (q_val, bobot["kualitas"]),
                    (p_val, bobot["pmb"])]
        ada = [(v, w) for v, w in pasangan if v is not None]
        bobot_pakai = sum(w for _, w in ada)
        jumlah_kontribusi = round(sum(v * w / 100 for v, w in ada), 1)
        skor = round(jumlah_kontribusi / bobot_pakai * 100, 1) if bobot_pakai else None
        lbl, warna = label_skor(skor) if skor is not None else ("Belum dinilai", "abu")
        baris.append({
            "nama": nama, "post": d["post"], "relevan": d["relevan"],
            "post_periode": d["post_periode"], "likes": d["likes"],
            "total_post": d["total_post"], "total_likes": d["total_likes"],
            "total_comments": d["total_comments"], "total_views": d["total_views"],
            "total_shares": d["total_shares"],
            "comments": d["comments"], "views": d["views"], "pmb": d["pmb"],
            "kelengkapan": [d["relevan"], d["post"]],
            "skor": skor, "status": lbl, "warna": warna,
            "bobot_pakai": bobot_pakai,
            "jumlah_kontribusi": jumlah_kontribusi,
            "komponen": {"konten": round(k_val, 1), "jangkauan": j_val and round(j_val, 1),
                         "engagement": e_val and round(e_val, 1),
                         "kualitas": q_val and round(q_val, 1), "pmb": p_val and round(p_val, 1)},
            "bobot": bobot, "nilai_mentah": {"post": d["post_periode"], "views": d["views"],
                                             "interaksi": eng, "pmb": d["pmb"]},
            "platform": sorted(d["platform"]),
        })
    baris.sort(key=lambda x: (x["skor"] is None, -(x["skor"] or 0)))
    skor_maks = max([b["skor"] or 0 for b in baris] + [0])
    for b in baris:
        # denom skala bar: pakai skor tertinggi kalau belum ada yang mendekati
        # 100, supaya perbedaan antar dosen tetap terlihat. Begitu ada skor
        # tinggi nyata (>=40), skala 100 dipakai lagi agar tidak menyesatkan.
        b["skala_bar"] = 100 if skor_maks >= 40 else max(round(skor_maks, 1), 1)

    # ---------- tren per minggu ----------
    minggu = defaultdict(int)
    for p in rel:
        if p["_dt"]:
            minggu[p["_dt"].strftime("%G-W%V")] += 1
    semua_tren = [{"minggu": k, "post": v} for k, v in sorted(minggu.items())]
    # sumbu X: minggu ISO berurutan tanpa lubang — kalau minggu kosong dilewati,
    # titik berjarak sama padahal waktunya tidak, dan grafik jadi menyesatkan
    ada = {t["minggu"]: t["post"] for t in semua_tren}
    if semua_tren:
        from datetime import date as _date
        akhir = _date.fromisocalendar(int(semua_tren[-1]["minggu"][:4]),
                                      int(semua_tren[-1]["minggu"][-2:]), 1)
        runtun = []
        for i in range(7, -1, -1):
            d_ = akhir - __import__("datetime").timedelta(weeks=i)
            kunci_ = f"{d_.isocalendar()[0]}-W{d_.isocalendar()[1]:02d}"
            runtun.append({"minggu": kunci_, "post": ada.get(kunci_, 0)})
        tren = runtun
    else:
        tren = []

    # seri mingguan untuk sparkline tiap kartu statistik
    def seri(kunci, bobot_list):
        acc = defaultdict(int)
        for p in rel:
            if not p["_dt"]:
                continue
            k = p["_dt"].strftime("%G-W%V")
            acc[k] += sum((p.get(x) or 0) for x in bobot_list)
        return [{"minggu": w, "nilai": acc.get(w, 0)} for w in sorted(acc)][-8:]

    # dosen aktif per minggu: kartu "Dosen terpantau" dulu satu-satunya kartu
    # tanpa sparkline sehingga kaki kartunya kosong ~49px. Ini DATA NYATA
    # (jumlah dosen berbeda yang posting di minggu itu), bukan hiasan.
    _dosen_minggu = defaultdict(set)
    for p in rel:
        if p["_dt"] and bukan_pembanding(p):
            _dosen_minggu[p["_dt"].strftime("%G-W%V")].add(p["nama"])
    # semua post per minggu (termasuk pembanding & tanpa hashtag), untuk
    # sparkline kartu "Total konten". `rel` hanya post berhashtag, jadi
    # tidak bisa dipakai di sini.
    #
    # Daftar minggu diambil dari `tren` (8 minggu terakhir) dan diisi 0 untuk
    # minggu tanpa post. Tanpa ini sparkline hanya punya 2 titik sementara
    # kartu lain 8 — garisnya jadi lurus dan tidak terbaca sebagai tren.
    _konten_semua = defaultdict(int)
    for p in posts:
        if p["_dt"]:
            _konten_semua[p["_dt"].strftime("%G-W%V")] += 1
    _minggu_tren = [t["minggu"] for t in tren]
    spark = {
        "konten": [t["post"] for t in tren],
        "konten_semua": [_konten_semua.get(w, 0) for w in _minggu_tren],
        "dosen": [len(_dosen_minggu[w]) for w in sorted(_dosen_minggu)][-8:],
        "interaksi": [t["nilai"] for t in seri("interaksi", ("likes", "comments", "shares"))],
        "tayangan": [t["nilai"] for t in seri("tayangan", ("views",))],
        "pmb": [t["nilai"] for t in seri("pmb", ("pmb",))],
    }

    # ---------- hashtag ----------
    tg = Counter()
    for p in posts:
        for t in (p["tags"] or "").split(","):
            if t:
                tg[t] += 1

    # ---------- perlu perhatian ----------
    perhatian = []
    # "kosong" BUKAN "gagal": akun terbaca, hanya belum ada post di periode ini.
    # Dulu keduanya digabung -> notif menulis "2 akun gagal diambil" padahal
    # provider sukses dan yang terjadi cuma 0 post. Pesan salah membuat orang
    # mencari masalah yang tidak ada.
    gagal = [l for l in log if l["status"] == "gagal"]
    kosong = [l for l in log if l["status"] == "kosong"]
    if gagal:
        perhatian.append({"jenis": "kolektor", "teks": f"{len(gagal)} akun gagal diambil",
                          "detail": ", ".join(f"{l['platform']}/{l['username']}" for l in gagal[:4]),
                          "tautan": "/status?lihat=gagal#log", "aksi": "Lihat log"})
    if kosong:
        # tautan menuju TABEL LOG yang sudah tersaring, bukan kembali ke daftar
        # "Perlu ditindak" di halaman yang sama (klik -> balik ke titik awal).
        perhatian.append({"jenis": "kosong", "teks": f"{len(kosong)} akun tanpa post di periode ini",
                          "detail": ", ".join(f"{l['platform']}/{l['username']}" for l in kosong[:4]),
                          "tautan": "/status?lihat=kosong#log", "aksi": "Cek akunnya"})
    tanpa_tag = sum(1 for p in posts if not p["relevan"] and p["relevan_manual"] is None)
    if tanpa_tag:
        # tiap butir "perlu ditindak" harus PUNYA TUJUAN. Tanpa tautan, angka
        # ini buntu: pengguna tahu ada 51 post bermasalah tapi tidak bisa
        # berbuat apa-apa. /postingan?tag=tidak menyaring persis post itu.
        perhatian.append({"jenis": "tag", "teks": f"{tanpa_tag} post tanpa hashtag resmi",
                          "detail": "belum masuk hitungan skor",
                          "tautan": "/postingan?tag=tidak", "aksi": "Lihat post"})
    nol = [b["nama"] for b in baris if b["post_periode"] == 0]
    if nol:
        # Tujuan BEDA dari butir "post tanpa hashtag": yang ini soal dosen yang
        # belum punya post relevan sama sekali, jadi yang dibuka halaman kinerja
        # (di sana skornya 0 dan bisa dilihat per dosen), bukan daftar post.
        perhatian.append({"jenis": "kosong", "teks": f"{len(nol)} dosen tanpa post relevan bulan ini",
                          "detail": ", ".join(nol[:4]),
                          "tautan": "/kinerja?perlu=1", "aksi": "Lihat kinerjanya"})
    belum_verif = len([a for a in akun if not a["terverifikasi"]])
    if belum_verif:
        perhatian.append({"jenis": "verifikasi", "teks": f"{belum_verif} akun belum diverifikasi",
                          "detail": "risiko salah orang",
                          "tautan": "/data-dosen", "aksi": "Verifikasi"})

    return {
        "periode": label_periode,
        "berjalan": berjalan,
        "snapshot": (log[0]["waktu"][:16].replace("T", " ") + " UTC") if log else None,
        "kpi": kpi,
        # nilai rubrik kualitas periode ini, dipakai halaman Kinerja. Sudah
        # dihitung di atas — jangan query ulang di app.py, itu membuat dua
        # sumber yang bisa berbeda.
        "kualitas": kualitas,
        "platform": platform,
        "dosen": baris,
        "tren": tren,
        "spark": spark,
        "tags": [{"tag": k, "n": v} for k, v in tg.most_common(8)],
        "perhatian": perhatian,
        "log": [{k: l[k] for k in ("platform", "username", "status", "pesan")} for l in log],
        # daftar semua post (bukan cuma periode aktif) untuk halaman Link
        # Postingan. Diurutkan tanggal terbaru; yang tanpa tanggal ditaruh akhir.
        "post_semua": sorted(
            [{
                "nama": p["nama"], "username": p["username"],
                "platform": p["platform"], "post_id": p["post_id"],
                "link_post": p["link_post"],
                "caption": (p["caption"] or "").strip(),
                "likes": p.get("likes"), "comments": p.get("comments"),
                "views": p.get("views"), "relevan": bool(p["relevan"]),
                "tanggal": p["_dt"].date().isoformat() if p["_dt"] else "",
                "jam": p["_dt"].strftime("%H:%M") if p["_dt"] else "—",
                "ts": p["_dt"].timestamp() if p["_dt"] else 0,
            } for p in posts],
            key=lambda x: x["ts"], reverse=True),
        "bobot": bobot,
        "target": target,
        "ambang": CFG["ambang"],
    }
