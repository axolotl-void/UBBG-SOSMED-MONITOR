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
    -- `link`: URL postingan kanonis. Diisi collector Facebook karena aktor
    -- mengembalikan `url` yang sudah jadi (bentuk /permalink.php atau
    -- /{page}/posts/{id}); untuk IG/TikTok link dibentuk dari post_id.
    -- Disimpan apa adanya supaya link FB tetap benar walau bentuk URL-nya
    -- berubah (pfbid) dan tidak bisa direkonstruksi dari ID saja.
    create table if not exists post(
        platform text, post_id text, akun_id int, posted_at text, caption text,
        tipe text, relevan int default 0, relevan_manual int, tags text,
        link text,
        -- `thumb`: URL thumbnail MEDIA ASLI dari respons scraper. Dipakai
        -- halaman landing publik supaya kartunya bergambar — bukan gambar
        -- tempelan. NULL berarti platform itu tidak memberi thumbnail.
        -- `thumb_alt`: teks alternatif (awal caption) untuk aksesibilitas.
        thumb text, thumb_alt text,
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
    # Migrasi DB lama: kolom `link` ditambahkan setelah tabel post ada.
    # create table if not exists TIDAK menambah kolom ke tabel yang sudah ada,
    # jadi tanpa blok ini DB produksi akan error "no such column: link" pada
    # insert Facebook pertama.
    kol_post = {r[1] for r in c.execute("pragma table_info(post)")}
    if "link" not in kol_post:
        c.execute("alter table post add column link text")
    if "thumb" not in kol_post:
        c.execute("alter table post add column thumb text")
    if "thumb_alt" not in kol_post:
        c.execute("alter table post add column thumb_alt text")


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
    p.add_argument("--platform",
                   choices=["instagram", "tiktok", "facebook", "semua"],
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
    ambil_fb = args.platform in ("facebook", "semua")
    limit_post = args.post or C.get("post_per_akun") or 12

    # SUMBER KEBENARAN = tabel `akun` di DB, BUKAN config.json.
    # Dulu collector membaca config.json["accounts"] yang hardcoded 5 akun,
    # sementara halaman Data Dosen menulis ke tabel `akun`. Akibatnya akun yang
    # ditambahkan lewat UI tidak pernah dipindai — dan itu tidak kelihatan,
    # karena collector tetap jalan tanpa error.
    ig, tt, fb = [], [], []
    for r in c.execute("select nama, platform, username from akun "
                       "order by nama, platform"):
        nama, platform, username = r
        if not username:
            continue
        if platform == "instagram" and ambil_ig:
            ig.append((nama, username))
        elif platform == "tiktok" and ambil_tt:
            tt.append((nama, username))
        elif platform == "facebook" and ambil_fb:
            fb.append((nama, username))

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
          f"akun_ig={len(ig)} akun_tt={len(tt)} akun_fb={len(fb)}"
          f"{' (benih dari config.json)' if benih else ' (dari DB)'}")

    # --cek: berhenti di sini. Semua perhitungan rencana sudah selesai, jadi
    # mode ini memperlihatkan persis apa yang AKAN dilakukan tanpa satu pun
    # panggilan berbayar. Tanpa ini, satu-satunya cara menguji collector adalah
    # membelanjakan kredit — mahal untuk sekadar memeriksa konfigurasi.
    if args.cek:
        # tarif terukur (lihat README): IG per post, TikTok per item
        TARIF_IG, TARIF_TT = 0.000217, 0.00373
        # Facebook: $0,005/post + $0,002/post untuk filter tanggal.
        TARIF_FB = 0.007 if mulai else 0.005
        biaya = (len(ig) * limit_post * TARIF_IG
                 + len(tt) * limit_post * TARIF_TT
                 + len(fb) * limit_post * TARIF_FB)
        print(f"CEK SAJA (tidak memanggil API)")
        print(f"  instagram: {len(ig)} akun x {limit_post} post "
              f"= ${len(ig) * limit_post * TARIF_IG:.4f}")
        print(f"  tiktok   : {len(tt)} akun x {limit_post} item "
              f"= ${len(tt) * limit_post * TARIF_TT:.4f}")
        print(f"  facebook : {len(fb)} akun x {limit_post} post "
              f"= ${len(fb) * limit_post * TARIF_FB:.4f}"
              f"{' (termasuk filter tanggal)' if mulai else ''}")
        print(f"  perkiraan: ${biaya:.4f} per jalan")
        for nama, u in ig:
            print(f"    ig  {nama:28} @{u}")
        for nama, u in tt:
            print(f"    tt  {nama:28} @{u}")
        for nama, u in fb:
            print(f"    fb  {nama:28} {u}")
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
                    # Thumbnail = displayUrl MEDIA ASLI dari Apify. Jangan
                    # pakai gambar stok: kartu landing harus benar-benar post
                    # yang dipantau. caption dipakai sebagai teks alt awal.
                    thumb = x.get("displayUrl") or x.get("thumbnailUrl")
                    alt = (x.get("caption") or "").strip().replace("\n", " ")[:140]
                    c.execute("""insert into post(platform,post_id,akun_id,posted_at,caption,tipe,relevan,tags,thumb,thumb_alt)
                                 values(?,?,?,?,?,?,?,?,?,?)
                                 on conflict(platform,post_id) do update set
                                   akun_id=excluded.akun_id,
                                   posted_at=excluded.posted_at,
                                   caption=excluded.caption, tags=excluded.tags,
                                   relevan=max(post.relevan, excluded.relevan),
                                   thumb=coalesce(excluded.thumb, post.thumb),
                                   thumb_alt=coalesce(excluded.thumb_alt, post.thumb_alt)""",
                              ("instagram", x.get("shortCode"), aid, x.get("timestamp"),
                               x.get("caption") or "", x.get("type"), 1 if hit else 0,
                               ",".join(hit), thumb, alt))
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

    # ---------- Facebook: 1 run untuk semua halaman ----------
    # Aktor: apify/facebook-posts-scraper.
    #   $0,005/post + $0,002/post kalau filter tanggal dipakai = $0,007/post.
    #   Itu 23x Instagram ($0,000217) — jadi Facebook HANYA dipanggil kalau
    #   memang ada akun FB, dan jumlah akunnya kecil.
    # Batasan yang perlu diketahui (dari dokumentasi aktor):
    #   - hanya HALAMAN PUBLIK; profil pribadi tidak bisa.
    #   - startUrls menerima URL halaman. Username/ID numerik dibentuk jadi URL
    #     di sini supaya DB tetap menyimpan bentuk ringkas.
    if fb:
        try:
            urls, peta = [], {}
            for nama, u in fb:
                url = u if str(u).lower().startswith("http") else \
                    f"https://www.facebook.com/{u}"
                urls.append({"url": url})
                peta[url.rstrip("/").lower()] = (nama, u)
            isi = {"startUrls": urls, "resultsLimit": limit_post}
            if mulai:
                # filter tanggal memangkas biaya DAN mencegah post lama masuk.
                isi["onlyPostsNewerThan"] = mulai
            data = run("apify~facebook-posts-scraper", isi, token)

            per_halaman = {}
            for it in data or []:
                if it.get("error"):
                    continue
                pid = it.get("postId")
                if not pid:
                    # tanpa id, link tidak bisa dibentuk -> jangan simpan
                    # baris yang pasti mati (sama seperti TikTok).
                    continue
                asal = (it.get("inputUrl") or "").rstrip("/").lower()
                nama, u = peta.get(asal, (None, None))
                if not nama:
                    # Aktor kadang mengembalikan URL yang dinormalkan berbeda
                    # (mis. tanpa www). Cocokkan lewat nama halaman juga.
                    pn = (it.get("pageName") or "").lower()
                    for url2, (n2, u2) in peta.items():
                        if pn and pn in url2:
                            nama, u = n2, u2
                            break
                if not nama:
                    continue
                aid = upsert_akun(c, nama, "facebook", u)
                d = per_halaman.setdefault(u, {"n": 0, "nama": nama})
                tgl = waktu_iso(it.get("time"))
                if terlalu_tua(tgl):
                    dilewati_tua += 1
                    continue
                # Link: aktor memberi `url` kanonis. kalau tidak ada, bentuk
                # sendiri dari postId + username (sudah diuji di LINK_POST).
                link = it.get("url") or it.get("topLevelUrl")
                hit = norm_tags(it.get("text"), tags)
                # Tipe ditentukan dari SEMUA media, bukan elemen pertama.
                # Elemen pertama sering null (album foto), sehingga
                # `media[0].__typename == "Video"` tidak pernah benar dan
                # semua post FB tercatat "Foto". Aktor memakai "__typename"
                # = "Photo" | "Video" | "Reel".
                # `or {}` WAJIB: album foto FB mengembalikan elemen media
                # bernilai null (terbukti dari respons aktor: [None, Photo, ...]).
                # Tanpa ini collector crash pada post album pertama.
                jenis_media = {((m or {}).get("__typename") or "")
                               for m in (it.get("media") or [])}
                if "Video" in jenis_media or "Reel" in jenis_media:
                    tipe = "Video"
                elif "Photo" in jenis_media:
                    tipe = "Foto"
                else:
                    tipe = "Tidak diketahui"
                # Thumbnail: `thumbnail` pada elemen media pertama yang punya.
                med = it.get("media") or []
                thumb = next((m.get("thumbnail") for m in med
                              if isinstance(m, dict) and m.get("thumbnail")), None)
                alt = (it.get("text") or "").strip().replace("\n", " ")[:140]
                c.execute("""insert into post(platform,post_id,akun_id,posted_at,caption,tipe,relevan,tags,link,thumb,thumb_alt)
                             values(?,?,?,?,?,?,?,?,?,?,?)
                             on conflict(platform,post_id) do update set
                               akun_id=excluded.akun_id,
                               posted_at=excluded.posted_at,
                               caption=excluded.caption, tags=excluded.tags,
                               relevan=max(post.relevan, excluded.relevan),
                               link=coalesce(excluded.link, post.link),
                               thumb=coalesce(excluded.thumb, post.thumb),
                               thumb_alt=coalesce(excluded.thumb_alt, post.thumb_alt)""",
                          ("facebook", str(pid), aid, tgl, it.get("text") or "",
                           tipe, 1 if hit else 0, ",".join(hit), link, thumb, alt))
                # `comment = None` BUKAN "0 komentar" — aktor tidak
                # mengembalikan jumlah komentar untuk halaman publik. Simpan
                # NULL supaya dashboard menampilkan "—", bukan angka palsu.
                # Aturan yang sama sudah dipakai Instagram (like_disembunyikan).
                c.execute("""insert or replace into metrik
                             (platform,post_id,captured_at,likes,comments,views,shares,like_disembunyikan)
                             values(?,?,?,?,?,?,?,0)""",
                          ("facebook", str(pid), now,
                           it.get("likes") if it.get("likes") is not None
                           else it.get("reactionLikeCount"),
                           it.get("comments"), it.get("viewsCount"),
                           it.get("shares")))
                d["n"] += 1
            c.commit()
            for nama, u in fb:
                n = per_halaman.get(u, {}).get("n", 0)
                if n:
                    catat(c, "facebook", u, "ok", f"{n} post", now)
                else:
                    catat(c, "facebook", u, "kosong",
                          "0 post sejak periode mulai (halaman private / belum "
                          "posting / URL bukan halaman publik)", now)
        except Exception as e:
            for nama, u in fb:
                catat(c, "facebook", u, "gagal",
                      f"run API gagal: {str(e)[:150]}", now)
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
                # clockworks memberi `covers` (dict) atau coverUrl langsung.
                cover = it.get("coverUrl")
                if not cover:
                    cs = it.get("covers") or {}
                    cover = (cs.get("default") or cs.get("originCover")
                             or cs.get("dynamicCover")) if isinstance(cs, dict) else None
                alt = (it.get("text") or "").strip().replace("\n", " ")[:140]
                c.execute("""insert into post(platform,post_id,akun_id,posted_at,caption,tipe,relevan,tags,thumb,thumb_alt)
                             values(?,?,?,?,?,?,?,?,?,?)
                             on conflict(platform,post_id) do update set
                               akun_id=excluded.akun_id,
                               posted_at=excluded.posted_at,
                               caption=excluded.caption, tags=excluded.tags,
                               relevan=max(post.relevan, excluded.relevan),
                               thumb=coalesce(excluded.thumb, post.thumb),
                               thumb_alt=coalesce(excluded.thumb_alt, post.thumb_alt)""",
                          ("tiktok", pid, aid, waktu_iso(it.get("createTime")),
                           it.get("text") or "", "Video", 1 if hit else 0,
                           ",".join(hit), cover, alt))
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
