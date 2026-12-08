"""Collector UBBG sosmed. Ambil profil + post terbaru via Apify, simpan SQLite.

Catatan lapangan (7 Des 2026):
- apify/instagram-profile-scraper : $0,000217/post, satu run banyak profil. DIPAKAI.
- apidojo/tiktok-scraper          : $0,0003/item, TAPI cuma memproses profil PERTAMA
                                    dari array. Harus 1 run per akun. DIPAKAI.
- clockworks/tiktok-scraper       : batch banyak profil, tapi $0,00373/item (12x). Cadangan.

Pakai: python3 collect.py
Env: APIFY_TOKEN (fallback .env.TOKEN)
"""
import json, os, sqlite3, sys, urllib.request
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


def run(actor, payload, token):
    url = f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items?token={token}"
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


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
    """)


def upsert_akun(c, nama, platform, username):
    c.execute("insert or ignore into akun(nama,platform,username) values(?,?,?)",
              (nama, platform, username))
    return c.execute("select id from akun where platform=? and username=?",
                     (platform, username)).fetchone()[0]


def catat(c, platform, username, status, pesan, now):
    c.execute("insert into kolektor_log(platform,username,status,pesan,waktu) values(?,?,?,?,?)",
              (platform, username, status, pesan, now))


def main():
    C = cfg()
    token = load_token()
    tags = set(t.lower() for t in C["hashtags"])
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    c = db.buka(DB)
    schema(c)

    ig = [(a["nama"], a["ig"]) for a in C["accounts"] if a.get("ig")]
    tt = [(a["nama"], a["tiktok"]) for a in C["accounts"] if a.get("tiktok")]
    nimda = {}

    # ---------- Instagram: satu run untuk semua profil ----------
    if ig:
        try:
            data = run("apify~instagram-profile-scraper",
                       {"usernames": [u for _, u in ig], "resultsLimit": 12}, token)
            dapat = {p.get("username"): p for p in data}
            for nama, u in ig:
                p = dapat.get(u)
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
                    likes = x.get("likesCount")
                    hidden = 1 if likes == -1 else 0
                    if hidden:
                        likes = None
                    hit = norm_tags(x.get("caption"), tags)
                    c.execute("""insert into post(platform,post_id,akun_id,posted_at,caption,tipe,relevan,tags)
                                 values(?,?,?,?,?,?,?,?)
                                 on conflict(platform,post_id) do update set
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
                catat(c, "instagram", u, "ok", f"{n} post", now)
        except Exception as e:
            catat(c, "instagram", "-", "gagal", str(e)[:200], now)

    # ---------- TikTok: 1 run per akun (keterbatasan apidojo) ----------
    for nama, u in tt:
        try:
            data = run("apidojo~tiktok-scraper", {"profiles": [u], "resultsPerPage": 12}, token)
            aid = upsert_akun(c, nama, "tiktok", u)
            nimda[("tiktok", u)] = aid
            n = 0
            for it in data:
                if it.get("error"):
                    catat(c, "tiktok", u, "gagal", str(it.get("message"))[:120], now)
                    continue
                hit = norm_tags(it.get("title"), tags)
                c.execute("""insert into post(platform,post_id,akun_id,posted_at,caption,tipe,relevan,tags)
                             values(?,?,?,?,?,?,?,?)
                             on conflict(platform,post_id) do update set
                               caption=excluded.caption, tags=excluded.tags,
                               relevan=max(post.relevan, excluded.relevan)""",
                          ("tiktok", it.get("id"), aid, it.get("uploadedAt"),
                           it.get("title") or "", "Video", 1 if hit else 0, ",".join(hit)))
                c.execute("""insert or replace into metrik
                             (platform,post_id,captured_at,likes,comments,views,shares,like_disembunyikan)
                             values(?,?,?,?,?,?,?,0)""",
                          ("tiktok", it.get("id"), now, it.get("likes"),
                           it.get("comments"), it.get("views"), it.get("shares")))
                n += 1
            if n:
                catat(c, "tiktok", u, "ok", f"{n} video", now)
            elif not c.execute("select 1 from kolektor_log where platform='tiktok' and username=? and status!='ok' and waktu=?", (u, now)).fetchone():
                catat(c, "tiktok", u, "kosong", "0 video dikembalikan", now)
        except Exception as e:
            catat(c, "tiktok", u, "gagal", str(e)[:200], now)

    c.commit()
    print(f"snapshot {now}")
    for plat, n, rel in c.execute("select platform,count(*),sum(relevan) from post group by platform"):
        print(f"  {plat:10} post={n:3} relevan={rel}")
    print("\nlog terakhir:")
    for r in c.execute("select platform,username,status,pesan from kolektor_log where waktu=? order by platform,username", (now,)):
        print("  {:<10}{:<20}{:<8}{}".format(*r))


if __name__ == "__main__":
    main()
