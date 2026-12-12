"""Collector UBBG sosmed. Ambil profil + post terbaru via Apify, simpan SQLite.

Catatan lapangan (7 Des 2026):
- apify/instagram-profile-scraper : $0,000217/post, satu run banyak profil. DIPAKAI.
- apidojo/tiktok-scraper          : $0,0003/item, TAPI cuma memproses profil PERTAMA
                                    dari array. Harus 1 run per akun. DIPAKAI.
- clockworks/tiktok-scraper       : batch banyak profil, tapi $0,00373/item (12x). Cadangan.

Pakai: python3 collect.py
Env: APIFY_TOKEN (fallback .env.TOKEN)
"""
import json, os, sqlite3, ssl, sys, urllib.request
import db
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
# UBBG_DB WAJIB dibaca di sini juga. Tanpa ini, collector menulis ke folder
# aplikasi sementara web membaca berkas lain -> dashboard tidak pernah update
# setelah collect, dan gejalanya membingungkan ("kok angkanya diam?").
DB = os.environ.get("UBBG_DB") or os.path.join(HERE, "ubbg.db")


def load_token():
    t = os.environ.get("APIFY_TOKEN")
    if t:
        return t.strip()
    p = os.path.join(HERE, ".env.TOKEN")
    if os.path.exists(p):
        return open(p).read().strip()
    raise SystemExit("token Apify tidak ada: set APIFY_TOKEN atau tulis .env.TOKEN")


def cfg():
    return json.load(open(os.path.join(HERE, "config.json")))


def _ssl_context():
    """Konteks SSL dengan CA bundle yang PASTI ditemukan.

    Kenapa perlu: di macOS, Python dari python.org memakai OpenSSL dengan
    `openssl_cafile` yang menunjuk ke cert.pem bawaannya sendiri. Lokasi itu
    hanya benar kalau installer sudah menjalankan "Install Certificates".

    Saat dijalankan dari cron, environment-nya minimal (tanpa SSL_CERT_FILE),
    sehingga `ssl.get_default_verify_paths().cafile` = None dan SEMUA HTTPS
    gagal dengan "unable to get local issuer certificate". Terbukti: perintah
    yang sama berhasil di Terminal dan gagal di bawah `env -i`.

    Solusi: pakai certifi (sudah terpasang sebagai dependensi) secara
    eksplisit. Kalau certifi tidak ada, jatuh ke perilaku bawaan Python —
    jangan sampai collector mati hanya karena paket itu hilang.
    """
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def run(actor, payload, token):
    url = f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items?token={token}"
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300,
                                context=_ssl_context()) as r:
        return json.loads(r.read())


def waktu_iso(dt):
    """Epoch/ISO -> string ISO UTC untuk kolom `posted_at`.

    Berbeda dari `summary.iso()` yang mengembalikan datetime: di sini hasilnya
    harus string, karena masuk langsung ke kolom TEXT SQLite. TikTok memberi
    `createTime` sebagai epoch detik; Instagram sudah ISO.
    """
    if dt is None:
        return None
    if isinstance(dt, (int, float)):
        return datetime.fromtimestamp(dt, timezone.utc).isoformat(timespec="seconds")
    s = str(dt).strip()
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).isoformat(timespec="seconds")
    except ValueError:
        return None


def norm_tags(text, tagset):
    """Hashtag utuh, case-insensitive. Parser manual, bukan regex: build python 3.10
    di mesin ini punya bug re.IGNORECASE (gagal match ASCII)."""
    out = []
    for raw in (text or "").split("#")[1:]:
        tok = ""
        for ch in raw:
            if ch.isalnum() or ch == "_":
                tok += ch
            else:
                break
        if tok and tok.lower() in tagset and tok.lower() not in out:
            out.append(tok.lower())
    return out


def schema(c):
    c.executescript("""
    create table if not exists akun(
        id integer primary key, nama text, platform text, username text,
        terverifikasi int default 0, unique(platform, username));
    -- jenis = 'dosen' | 'prodi' | 'pembanding'.
    -- Kenapa kolom, bukan disimpulkan dari nama: "ILKOM UBBG" ada di IG DAN
    -- TikTok dengan `nama` persis sama, sementara "Ully Muzakir" (dosen) juga
    -- punya dua akun. Tanpa penanda eksplisit, kartu "akun dosen" vs "akun
    -- prodi" hanya bisa ditebak — dan tebakan itu yang dilaporkan ke prodi.
    -- Baris lama otomatis 'dosen' lewat default, lalu dikoreksi satu kali oleh
    -- `_jenis_dari_config()` saat start (lihat app.py).
    """)
    # Tambah kolom pada DB lama (create table if not exists tidak mengubahnya).
    kol = {r[1] for r in c.execute("pragma table_info(akun)")}
    if "jenis" not in kol:
        c.execute("alter table akun add column jenis text default 'dosen'")
    c.executescript("""
    create table if not exists post(
        platform text, post_id text, akun_id int, posted_at text, caption text,
        tipe text, relevan int default 0, relevan_manual int, tags text,
        primary key(platform, post_id));
    create table if not exists metrik(
        platform text, post_id text, captured_at text,
        likes int, comments int, views int, shares int,
        like_disembunyikan int default 0,
        primary key(platform, post_id, captured_at));
    create table if not exists kolektor_log(
        id integer primary key autoincrement, platform text, username text,
        status text, pesan text, waktu text);
    create table if not exists skor(
        periode text, nama text, bobot_versi text, skor real,
        konten real, jangkauan real, engagement real, kualitas real, pmb real,
        primary key(periode, nama));
    -- Rubrik kualitas: SATU-SATUNYA komponen skor yang tidak bisa dihitung
    -- dari API (butuh penilaian manusia). Dulu tabel ini hanya dibuat oleh
    -- nilai_kualitas.py yang tidak pernah dipanggil, sehingga komponen
    -- berbobot 15% selalu kosong dan skor diam-diam lebih rendah dari
    -- seharusnya. Sekarang tabel selalu ada; isinya diisi dari halaman Kinerja.
    create table if not exists kualitas(
        periode text, nama text, butir_lolos int, dinilai_oleh text, waktu text,
        primary key(periode, nama));
    """)


def kualitas_isi(periode, nama, butir_lolos, oleh="admin"):
    """Simpan nilai rubrik kualitas (0-4 butir) untuk satu dosen satu periode."""
    konek = db.buka_siap(DB)
    konek.execute(
        """insert or replace into kualitas
           (periode, nama, butir_lolos, dinilai_oleh, waktu) values(?,?,?,?,?)""",
        (periode, nama, max(0, min(4, int(butir_lolos))), oleh,
         datetime.now(timezone.utc).isoformat(timespec="seconds")))
    konek.commit()
    konek.close()


def upsert_akun(c, nama, platform, username):
    c.execute("insert or ignore into akun(nama,platform,username) values(?,?,?)",
              (nama, platform, username))
    return c.execute("select id from akun where platform=? and username=?",
                     (platform, username)).fetchone()[0]


def catat(c, platform, username, status, pesan, now):
    c.execute("insert into kolektor_log(platform,username,status,pesan,waktu) values(?,?,?,?,?)",
              (platform, username, status, pesan, now))


def main():
    # Argumen platform: cron menjadwalkan IG 3x/hari, TikTok 2x/minggu.
    # Tanpa pemisahan ini, tiap jadwal menarik keduanya dan TikTok
    # menghabiskan kredit 17x lebih cepat daripada IG.
    import argparse
    p = argparse.ArgumentParser(description="Ambil data sosmed dosen via Apify.")
    p.add_argument("--platform", choices=["instagram", "tiktok", "semua"],
                   default="semua",
                   help="batasi ke satu platform (default: semua)")
    p.add_argument("--post", type=int, default=None,
                   help="jumlah post/video per akun (default: dari config)")
    p.add_argument("--cek", action="store_true",
                   help="hanya tampilkan rencana (akun, jumlah post, perkiraan "
                        "biaya). TIDAK memanggil API berbayar.")
    args = p.parse_args()

    C = cfg()
    token = load_token()
    tags = set(t.lower() for t in C["hashtags"])
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    c = db.buka(DB)
    schema(c)

    # Batas bawah periode penilaian. Post lebih tua tidak disimpan: web ini
    # mulai dipakai Des 2026, dan tanpa batas ini skor dosen bisa dihitung dari
    # post bertahun-tahun lalu (ada akun yang 12 post terakhirnya tersebar
    # 3 tahun, sehingga "kinerja Desember" diisi data 2023).
    mulai = (C.get("periode_mulai") or "").strip()
    print(f"periode_mulai={mulai or 'tanpa batas'}")

    def terlalu_tua(tgl):
        """True kalau post ini di luar periode penilaian."""
        if not mulai or not tgl:
            return False
        return str(tgl)[:10] < mulai

    dilewati_tua = 0

    ambil_ig = args.platform in ("instagram", "semua")
    ambil_tt = args.platform in ("tiktok", "semua")
    limit_post = args.post or C.get("post_per_akun") or 12

    # SUMBER KEBENARAN = tabel `akun` di DB, BUKAN config.json.
    # Dulu collector membaca config.json["accounts"] yang hardcoded 5 akun,
    # sementara halaman Data Dosen menulis ke tabel `akun`. Akibatnya akun yang
    # ditambahkan lewat UI tidak pernah dipindai — dan itu tidak kelihatan,
    # karena collector tetap jalan tanpa error.
    ig, tt = [], []
    for r in c.execute("select nama, platform, username from akun "
                       "order by nama, platform"):
        nama, platform, username = r
        if not username:
            continue
        if platform == "instagram" and ambil_ig:
            ig.append((nama, username))
        elif platform == "tiktok" and ambil_tt:
            tt.append((nama, username))

    # Kalau tabel akun kosong, baru pakai config.json sebagai benih awal.
    # Ini menjaga instalasi baru tetap bisa jalan sebelum ada akun di UI.
    benih = not ig and not tt
    if benih:
        if ambil_ig:
            ig = [(a["nama"], a["ig"]) for a in C.get("accounts", []) if a.get("ig")]
        if ambil_tt:
            tt = [(a["nama"], a["tiktok"]) for a in C.get("accounts", []) if a.get("tiktok")]

    nimda = {}
    print(f"platform={args.platform} post/akun={limit_post} "
          f"akun_ig={len(ig)} akun_tt={len(tt)}"
          f"{' (benih dari config.json)' if benih else ' (dari DB)'}")

    # --cek: berhenti di sini. Semua perhitungan rencana sudah selesai, jadi
    # mode ini memperlihatkan persis apa yang AKAN dilakukan tanpa satu pun
    # panggilan berbayar. Tanpa ini, satu-satunya cara menguji collector adalah
    # membelanjakan kredit — mahal untuk sekadar memeriksa konfigurasi.
    if args.cek:
        # tarif terukur (lihat README): IG per post, TikTok per item
        TARIF_IG, TARIF_TT = 0.000217, 0.00373
        biaya = (len(ig) * limit_post * TARIF_IG
                 + len(tt) * limit_post * TARIF_TT)
        print(f"CEK SAJA (tidak memanggil API)")
        print(f"  instagram: {len(ig)} akun x {limit_post} post "
              f"= ${len(ig) * limit_post * TARIF_IG:.4f}")
        print(f"  tiktok   : {len(tt)} akun x {limit_post} item "
              f"= ${len(tt) * limit_post * TARIF_TT:.4f}")
        print(f"  perkiraan: ${biaya:.4f} per jalan")
        for nama, u in ig:
            print(f"    ig  {nama:28} @{u}")
        for nama, u in tt:
            print(f"    tt  {nama:28} @{u}")
        c.close()
        return

    # ---------- Instagram: satu run untuk semua profil ----------
    if ig:
        try:
            data = run("apify~instagram-profile-scraper",
                       {"usernames": [u for _, u in ig], "resultsLimit": limit_post}, token)
            # Cocokkan tanpa peduli huruf besar/kecil. Apify mengembalikan
            # username apa adanya (biasanya huruf kecil), sementara user bisa
            # mengetik "MUKHROEJI". Tanpa normalisasi, akun yang benar-benar
            # ada dianggap "tidak ada di respons" dan gagal diam-diam.
            dapat = {(p.get("username") or "").lower(): p for p in data}
            for nama, u in ig:
                p = dapat.get((u or "").lower())
                if not p:
                    catat(c, "instagram", u, "gagal", "tidak ada di respons", now)
                    continue
                aid = upsert_akun(c, nama, "instagram", u)
                nimda[("instagram", u)] = aid
                if p.get("private"):
                    catat(c, "instagram", u, "private", "akun private", now)
                    continue
                n = 0
                for x in p.get("latestPosts") or []:
                    if terlalu_tua(x.get("timestamp")):
                        dilewati_tua += 1
                        continue
                    likes = x.get("likesCount")
                    hidden = 1 if likes == -1 else 0
                    if hidden:
                        likes = None
                    hit = norm_tags(x.get("caption"), tags)
                    c.execute("""insert into post(platform,post_id,akun_id,posted_at,caption,tipe,relevan,tags)
                                 values(?,?,?,?,?,?,?,?)
                                 on conflict(platform,post_id) do update set
                                   akun_id=excluded.akun_id,
                                   posted_at=excluded.posted_at,
                                   caption=excluded.caption, tags=excluded.tags,
                                   relevan=max(post.relevan, excluded.relevan)""",
                              ("instagram", x.get("shortCode"), aid, x.get("timestamp"),
                               x.get("caption") or "", x.get("type"), 1 if hit else 0, ",".join(hit)))
                    c.execute("""insert or replace into metrik
                                 (platform,post_id,captured_at,likes,comments,views,shares,like_disembunyikan)
                                 values(?,?,?,?,?,?,?,?)""",
                              ("instagram", x.get("shortCode"), now, likes,
                               x.get("commentsCount"), None, None, hidden))
                    n += 1
                if n:
                    catat(c, "instagram", u, "ok", f"{n} post", now)
                else:
                    # 0 post bisa berarti: belum posting sejak periode_mulai,
                    # akun private, atau username salah. Sebut kemungkinannya
                    # daripada bilang "ok" untuk hasil kosong.
                    catat(c, "instagram", u, "kosong",
                          "0 post sejak periode mulai (akun private / belum posting / username salah)",
                          now)
            # Commit SETELAH satu run API selesai, bukan di akhir semua akun.
            # Sebelumnya commit hanya di akhir: collector memegang write lock
            # selama seluruh proses (3-5 menit), dan setiap simpan dari browser
            # dalam rentang itu gagal "database is locked".
            c.commit()
        except Exception as e:
            # Satu run Instagram mencakup SEMUA akun. Kalau run-nya gagal,
            # dulu dicatat username "-" sehingga notifikasi berbunyi
            # "instagram/-" — tidak memberi tahu akun mana yang terdampak dan
            # terlihat seperti akun rusak. Sekarang satu baris per akun, dengan
            # sebab yang jelas.
            for nama, u in ig:
                catat(c, "instagram", u, "gagal",
                      f"run API gagal untuk semua akun: {str(e)[:150]}", now)
            c.commit()

    # ---------- TikTok: 1 run per akun (keterbatasan apidojo) ----------
    for nama, u in tt:
        try:
            # clockworks: satu run bisa banyak profil, dan mengembalikan
            # `id` + `webVideoUrl` + `playCount` (tayangan!). Aktor apidojo
            # mengembalikan {"noResults": true} untuk semua akun ini, jadi
            # 30 post TikTok tersimpan tanpa post_id dan link-nya mati.
            data = run("clockworks~tiktok-scraper",
                       {"profiles": [u], "resultsPerPage": limit_post,
                        "shouldDownloadVideos": False},
                       token)
            aid = upsert_akun(c, nama, "tiktok", u)
            nimda[("tiktok", u)] = aid
            n = 0
            for it in data:
                if it.get("error") or it.get("noResults"):
                    continue
                pid = it.get("id")
                if not pid:
                    # tanpa id, link tidak bisa dibentuk -> jangan simpan
                    # baris yang pasti mati
                    continue
                if terlalu_tua(waktu_iso(it.get("createTime"))):
                    dilewati_tua += 1
                    continue
                hit = norm_tags(it.get("text"), tags)
                c.execute("""insert into post(platform,post_id,akun_id,posted_at,caption,tipe,relevan,tags)
                             values(?,?,?,?,?,?,?,?)
                             on conflict(platform,post_id) do update set
                               akun_id=excluded.akun_id,
                               posted_at=excluded.posted_at,
                               caption=excluded.caption, tags=excluded.tags,
                               relevan=max(post.relevan, excluded.relevan)""",
                          ("tiktok", pid, aid, waktu_iso(it.get("createTime")),
                           it.get("text") or "", "Video", 1 if hit else 0, ",".join(hit)))
                c.execute("""insert or replace into metrik
                             (platform,post_id,captured_at,likes,comments,views,shares,like_disembunyikan)
                             values(?,?,?,?,?,?,?,0)""",
                          ("tiktok", pid, now, it.get("diggCount"),
                           it.get("commentCount"), it.get("playCount"),
                           it.get("shareCount")))
                n += 1
            c.commit()   # lepas lock segera, jangan tunggu semua akun
            if n:
                catat(c, "tiktok", u, "ok", f"{n} video", now)
            elif not c.execute("select 1 from kolektor_log where platform='tiktok' and username=? and status!='ok' and waktu=?", (u, now)).fetchone():
                catat(c, "tiktok", u, "kosong",
                      "0 video sejak periode mulai (akun private / belum posting / username salah)",
                      now)
        except Exception as e:
            catat(c, "tiktok", u, "gagal", str(e)[:200], now)
            c.commit()

    c.commit()
    print(f"snapshot {now}")
    if dilewati_tua:
        print(f"  dilewati (sebelum {mulai}): {dilewati_tua} post")
    for plat, n, rel in c.execute("select platform,count(*),sum(relevan) from post group by platform"):
        print(f"  {plat:10} post={n:3} relevan={rel}")
    print("\nlog terakhir:")
    for r in c.execute("select platform,username,status,pesan from kolektor_log where waktu=? order by platform,username", (now,)):
        print("  {:<10}{:<20}{:<8}{}".format(*r))


if __name__ == "__main__":
    main()
