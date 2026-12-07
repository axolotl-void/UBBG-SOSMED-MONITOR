"""Dashboard Monitoring Kinerja Dosen — UBBG. Data dari ubbg.db (hasil collect.py).

Semua angka dihitung dari DB. Tidak ada angka contoh. Panel yang datanya belum ada
ditandai eksplisit sebagai belum tersedia, bukan diisi 0.

Jalan: python3 app.py  -> http://127.0.0.1:8099
"""
import json, os, sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "ubbg.db")
CFG = json.load(open(os.path.join(HERE, "config.json")))

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
         "Agustus", "September", "Oktober", "November", "Desember"]


def x100(v, maks):
    """Normalisasi 0-100, aman terhadap maks 0."""
    if not maks:
        return 0.0
    return max(0.0, min(100.0, v / maks * 100))


def label_skor(s):
    for a in CFG["ambang"]:
        if s >= a["min"]:
            return a["label"], a["warna"]
    return CFG["ambang"][-1]["label"], CFG["ambang"][-1]["warna"]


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


def summary():
    if not os.path.exists(DB):
        return {"kosong": True}
    c = sqlite3.connect(DB)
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

    tot = lambda lst, k: sum((p.get(k) or 0) for p in lst)
    kpi = {
        "dosen_terpantau": len({p["nama"] for p in rel_periode}),
        "konten": len(rel_periode),
        "interaksi": tot(rel_periode, "likes") + tot(rel_periode, "comments") + tot(rel_periode, "shares"),
        "tayangan_tiktok": sum((p.get("views") or 0) for p in rel_periode),
        "delta_konten": delta(len(rel_periode), len(rel_prev)),
        "delta_interaksi": delta(
            tot(rel_periode, "likes") + tot(rel_periode, "comments") + tot(rel_periode, "shares"),
            tot(rel_prev, "likes") + tot(rel_prev, "comments") + tot(rel_prev, "shares")),
        "delta_tayangan": delta(
            sum((p.get("views") or 0) for p in rel_periode),
            sum((p.get("views") or 0) for p in rel_prev)),
    }

    # ---------- platform ----------
    per_plat = defaultdict(lambda: {"post": 0, "likes": 0, "comments": 0, "views": 0, "shares": 0})
    for p in rel_periode:
        d = per_plat[p["platform"]]
        d["post"] += 1
        d["likes"] += p["likes"] or 0
        d["comments"] += p["comments"] or 0
        d["views"] += p["views"] or 0
        d["shares"] += p["shares"] or 0
    platform = []
    for k in ("instagram", "tiktok", "facebook"):
        d = per_plat.get(k, {"post": 0, "likes": 0, "comments": 0, "views": 0, "shares": 0})
        platform.append({"nama": k, "tersedia": k != "facebook", **d})

    # ---------- per dosen + skor ----------
    dosen = defaultdict(lambda: {"post": 0, "relevan": 0, "post_periode": 0, "likes": 0,
                                 "comments": 0, "shares": 0, "views": 0, "pmb": 0,
                                 "platform": set()})
    for p in posts:
        d = dosen[p["nama"]]
        d["post"] += 1
        d["platform"].add(p["platform"])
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

    pembanding = {a["nama"] for a in CFG["accounts"] if a.get("pembanding")}
    for nama in [a["nama"] for a in akun
                 if a["nama"] not in pembanding
                 and not any(x.get("pembanding") and x["nama"] == a["nama"] for x in CFG["accounts"])]:
        dosen.setdefault(nama, {"post": 0, "relevan": 0, "post_periode": 0, "likes": 0,
                                "comments": 0, "shares": 0, "views": 0, "pmb": 0, "platform": set()})
    dosen.pop("UBBG Official", None)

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
        skor = round(sum(v * w for v, w in ada) / sum(w for _, w in ada), 1) if sum(w for _, w in ada) else None
        lbl, warna = label_skor(skor) if skor is not None else ("Belum dinilai", "abu")
        baris.append({
            "nama": nama, "post": d["post"], "relevan": d["relevan"],
            "post_periode": d["post_periode"], "likes": d["likes"],
            "comments": d["comments"], "views": d["views"], "pmb": d["pmb"],
            "kelengkapan": [d["relevan"], d["post"]],
            "skor": skor, "status": lbl, "warna": warna,
            "komponen": {"konten": round(k_val, 1), "jangkauan": j_val and round(j_val, 1),
                         "engagement": e_val and round(e_val, 1),
                         "kualitas": q_val and round(q_val, 1), "pmb": p_val and round(p_val, 1)},
            "bobot": bobot, "nilai_mentah": {"post": d["post_periode"], "views": d["views"],
                                             "interaksi": eng, "pmb": d["pmb"]},
            "platform": sorted(d["platform"]),
        })
    baris.sort(key=lambda x: (x["skor"] is None, -(x["skor"] or 0)))

    # tren: 12 minggu terakhir, hanya 8 minggu terakhir yang ditampilkan grafik
    minggu = defaultdict(int)
    for p in rel:
        if p["_dt"]:
            minggu[p["_dt"].strftime("%G-W%V")] += 1
    semua_tren = [{"minggu": k, "post": v} for k, v in sorted(minggu.items())]
    tren = semua_tren[-8:]

    # ---------- hashtag ----------
    tg = Counter()
    for p in posts:
        for t in (p["tags"] or "").split(","):
            if t:
                tg[t] += 1

    # ---------- perlu perhatian ----------
    perhatian = []
    gagal = [l for l in log if l["status"] != "ok"]
    if gagal:
        perhatian.append({"jenis": "kolektor", "teks": f"{len(gagal)} akun gagal diambil",
                          "detail": ", ".join(f"{l['platform']}/{l['username']}" for l in gagal[:4])})
    tanpa_tag = sum(1 for p in posts if not p["relevan"] and p["relevan_manual"] is None)
    if tanpa_tag:
        perhatian.append({"jenis": "tag", "teks": f"{tanpa_tag} post tanpa hashtag resmi",
                          "detail": "belum masuk hitungan skor"})
    nol = [b["nama"] for b in baris if b["post_periode"] == 0]
    if nol:
        perhatian.append({"jenis": "kosong", "teks": f"{len(nol)} dosen tanpa post relevan bulan ini",
                          "detail": ", ".join(nol[:4])})
    belum_verif = len([a for a in akun if not a["terverifikasi"]])
    if belum_verif:
        perhatian.append({"jenis": "verifikasi", "teks": f"{belum_verif} akun belum diverifikasi",
                          "detail": "risiko salah orang"})

    return {
        "periode": label_periode,
        "berjalan": berjalan,
        "snapshot": (log[0]["waktu"][:16].replace("T", " ") + " UTC") if log else None,
        "kpi": kpi,
        "platform": platform,
        "dosen": baris,
        "tren": tren,
        "tags": [{"tag": k, "n": v} for k, v in tg.most_common(8)],
        "perhatian": perhatian,
        "log": [{k: l[k] for k in ("platform", "username", "status", "pesan")} for l in log],
        "bobot": bobot,
        "target": target,
        "ambang": CFG["ambang"],
    }
