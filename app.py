"""Dashboard Monitoring Kinerja Dosen — UBBG.

Halaman server-render. Tidak ada angka contoh: semua dari ubbg.db.
Jalan: python3 app.py -> http://127.0.0.1:8099
"""
import csv, io, json, math, os, sqlite3
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from summary import summary, DB, CFG, HERE

NAVY = "#0B2A5B"
ORANGE = "#F97316"
WARNA_STATUS = {"hijau": "#15803d", "hijau-muda": "#4d7c0f", "kuning": "#a16207",
                "merah": "#b91c1c", "abu": "#6b7280"}


def rupiah(n):
    return f"{n:,}".replace(",", ".")


def pct(v):
    return "—" if v is None else f"{v:+d}%"


def donut(parts, size=150, tebal=22):
    """parts: [(label, nilai, warna)] -> SVG donut + legenda."""
    total = sum(p[1] for p in parts) or 1
    cx = cy = size / 2
    r = (size - tebal) / 2
    sudut = -90.0
    busur = []
    for label, nilai, warna in parts:
        if nilai <= 0:
            continue
        d = nilai / total * 360
        if d >= 359.99:  # satu segmen penuh: busur 360 derajat tidak bisa digambar sebagai arc
            busur.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" '
                         f'stroke="{warna}" stroke-width="{tebal}"/>')
            sudut += d
            continue
        a1, a2 = math.radians(sudut), math.radians(sudut + d)
        x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
        x2, y2 = cx + r * math.cos(a2), cy + r * math.sin(a2)
        besar = 1 if d > 180 else 0
        busur.append(f'<path d="M {x1:.2f} {y1:.2f} A {r} {r} 0 {besar} 1 {x2:.2f} {y2:.2f}" '
                     f'fill="none" stroke="{warna}" stroke-width="{tebal}"/>')
        sudut += d
    svg = (f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
           + "".join(busur) + "</svg>")
    return svg, total


PALET = ["#F97316", "#2563eb", "#8b5cf6", "#0d9488", "#db2777", "#64748b"]

CSS = f"""
:root{{--navy:{NAVY};--or:{ORANGE};--bg:#f5f6f8;--card:#fff;--line:#e3e6eb;--tx:#111827;--mut:#6b7280}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--tx);font:14px/1.55 -apple-system,Segoe UI,Roboto,sans-serif}}
a{{color:#1d4ed8;text-decoration:none}} a:hover{{text-decoration:underline}}
.shell{{display:flex;min-height:100vh}}
aside{{width:216px;background:var(--navy);color:#e8eefb;padding:18px 0;flex:none}}
aside .brand{{padding:0 18px 16px;border-bottom:1px solid #1d3f76}}
aside .brand b{{display:block;font-size:15px;letter-spacing:.02em}}
aside .brand span{{font-size:10.5px;color:#9db3d8;display:block;margin-top:2px;line-height:1.3}}
aside nav{{padding:12px 8px}}
aside nav a{{display:flex;justify-content:space-between;gap:8px;color:#c9d7ee;padding:9px 12px;border-radius:7px;
 font-size:13px;text-decoration:none;margin-bottom:2px}}
aside nav a:hover{{background:#14356b;color:#fff;text-decoration:none}}
aside nav a.aktif{{background:var(--or);color:#fff;font-weight:600}}
aside nav a small{{font-size:10px;opacity:.75;background:#ffffff22;padding:0 5px;border-radius:8px}}
main{{flex:1;min-width:0;padding:22px 26px 40px}}
.top{{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;margin-bottom:18px;flex-wrap:wrap}}
h1{{font-size:19px;margin:0}} .sub{{color:var(--mut);font-size:12.5px;margin-top:3px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 18px}}
h2{{font-size:12px;margin:0 0 14px;color:var(--mut);font-weight:600;text-transform:uppercase;letter-spacing:.05em}}
.kpi{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:14px}}
.kpi .card .lbl{{color:var(--mut);font-size:11px;text-transform:uppercase;letter-spacing:.04em}}
.kpi .card .val{{font-size:26px;font-weight:650;margin-top:4px;letter-spacing:-.01em}}
.kpi .card .hint{{font-size:11.5px;color:var(--mut);margin-top:2px}}
.delta{{font-size:11px;padding:1px 6px;border-radius:9px;font-weight:600}}
.naik{{background:#dcfce7;color:#15803d}} .turun{{background:#fee2e2;color:#b91c1c}}
.nol{{background:#f1f5f9;color:#64748b}}
.grid2{{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px}}
@media(max-width:900px){{.grid2{{grid-template-columns:1fr}}}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th,td{{padding:9px 8px;text-align:right;border-bottom:1px solid var(--line);vertical-align:middle}}
th{{background:var(--navy);color:#fff;font-weight:500;font-size:11px;text-transform:uppercase;letter-spacing:.04em}}
th:first-child,td:first-child{{text-align:left}}
tbody tr:nth-child(even){{background:#fafbfc}}
tbody tr:hover{{background:#f0f6ff}}
td.num{{font-variant-numeric:tabular-nums}}
.badge{{display:inline-block;font-size:11px;padding:2px 8px;border-radius:10px;color:#fff;font-weight:600}}
.pill{{display:inline-block;font-size:11px;padding:1px 7px;border:1px solid var(--line);border-radius:9px;color:var(--mut);background:#f8fafc}}
.tag{{display:inline-block;background:#f1f5f9;border:1px solid var(--line);border-radius:5px;padding:1px 7px;
 font-size:11.5px;margin:0 5px 5px 0;font-family:ui-monospace,monospace}}
.warn{{background:#fffbeb;border:1px solid #fde68a;border-radius:8px;padding:11px 14px;margin-bottom:14px;font-size:12.5px}}
.warn b{{color:#92400e}} .warn ul{{margin:6px 0 0;padding-left:18px}} .warn li{{margin:2px 0}}
.info{{background:#eff6ff;border:1px solid #bfdbfe;border-radius:8px;padding:11px 14px;margin-bottom:14px;font-size:12.5px}}
.bar{{height:7px;background:#eef1f5;border-radius:4px;overflow:hidden}} .bar>i{{display:block;height:100%;background:var(--or)}}
.legend div{{display:flex;align-items:center;gap:7px;font-size:12.5px;margin-bottom:7px}}
.legend i{{width:9px;height:9px;border-radius:2px;flex:none}}
details summary{{cursor:pointer;color:#1d4ed8;font-size:12px;list-style:none}}
details summary::-webkit-details-marker{{display:none}}
details[open] summary{{margin-bottom:6px}}
.rinci{{background:#f8fafc;border:1px solid var(--line);border-radius:8px;padding:10px 12px;font-size:12px}}
.rinci table{{font-size:12px}} .rinci th{{background:none;color:var(--mut);border-bottom:1px solid var(--line);text-transform:none}}
form.inline{{display:inline}}
input,select{{font:inherit;padding:6px 9px;border:1px solid var(--line);border-radius:7px;background:#fff}}
button{{font:inherit;padding:7px 13px;border-radius:7px;border:1px solid var(--navy);background:var(--navy);color:#fff;cursor:pointer}}
button.ghost{{background:#fff;color:var(--navy)}}
button.or{{background:var(--or);border-color:var(--or)}}
.mut{{color:var(--mut)}} .kecil{{font-size:11.5px}}
footer{{color:var(--mut);font-size:11.5px;margin-top:22px}}
"""


def nav(aktif, jumlah_perhatian=0):
    item = [("dashboard", "Dashboard", ""), ("kinerja", "Kinerja Dosen", ""),
            ("platform", "Analisis Platform", ""), ("target", "Target &amp; Penilaian", ""),
            ("data-dosen", "Data Dosen", ""), ("status", "Status Pengumpulan", ""),
            ("laporan", "Laporan", "")]
    out = []
    for k, lbl, badge in item:
        b = (f'<small>{jumlah_perhatian}</small>' if k == "status" and jumlah_perhatian else badge)
        out.append(f'<a href="/{k}" class="{"aktif" if k == aktif else ""}">{lbl}{b}</a>')
    return f"""<aside>
  <div class="brand"><b>UBBG</b><span>Universitas Bina Bangsa Getsempena</span></div>
  <nav>{''.join(out)}</nav>
</aside>"""


def page(aktif, judul, sub, isi, d):
    n = len(d.get("perhatian", [])) if d else 0
    return f"""<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{judul} — UBBG</title><style>{CSS}</style></head><body>
<div class="shell">{nav(aktif, n)}
<main>
  <div class="top"><div><h1>{judul}</h1><div class="sub">{sub}</div></div>
    <div class="kecil mut" style="text-align:right">
      Periode <b>{d['periode']}</b>{' <span class="pill">berjalan</span>' if d['berjalan'] else ''}<br>
      Snapshot {d['snapshot'] or 'belum ada'}
    </div>
  </div>
  {isi}
  <footer>Data: Apify (Instagram profile scraper, TikTok scraper) · Hasil pengukuran nyata, bukan contoh.
  Angka yang belum tersedia ditandai —, bukan 0.</footer>
</main></div></body></html>"""


# ---------------- halaman ----------------
def h_dashboard(d):
    k = d["kpi"]

    def kartu(lbl, val, hint, dl=None, satuan=""):
        dd = ""
        if dl is not None:
            cls = "naik" if dl > 0 else ("turun" if dl < 0 else "nol")
            dd = f' <span class="delta {cls}">{pct(dl)}</span>'
        elif dl is None:
            dd = ' <span class="delta nol" title="butuh data periode sebelumnya">—</span>'
        return (f'<div class="card"><div class="lbl">{lbl}</div>'
                f'<div class="val">{val}{satuan}{dd}</div><div class="hint">{hint}</div></div>')

    tt_rel = sum(1 for p in d["dosen"] if "tiktok" in p["platform"] and p["views"])
    isi = "".join([
        kartu("Dosen terpantau", k["dosen_terpantau"], "punya post relevan bulan ini"),
        kartu("Konten relevan", k["konten"], "lolos filter hashtag resmi", k["delta_konten"]),
        kartu("Interaksi", rupiah(k["interaksi"]), "like + komentar + share", k["delta_interaksi"]),
        kartu("Tayangan", rupiah(k["tayangan_tiktok"]),
              "TikTok saja — IG tidak publikasikan views" if tt_rel
              else "belum ada post TikTok relevan bulan ini", k["delta_tayangan"]),
    ])
    kpi = isi

    # perhatian
    perhatian = ""
    if d["perhatian"]:
        li = "".join(f"<li><b>{p['teks']}</b> — {p['detail']}</li>" for p in d["perhatian"])
        perhatian = f'<div class="warn"><b>Perlu ditindak:</b><ul>{li}</ul></div>'

    # donut platform
    parts = []
    for i, p in enumerate([x for x in d["platform"] if x["post"]]):
        parts.append((p["nama"], p["post"], PALET[i % len(PALET)]))
    svg, total = donut(parts) if parts else ("", 0)
    legend = "".join(
        f'<div><i style="background:{w}"></i><span style="flex:1;text-transform:capitalize">{n}</span>'
        f'<b>{v}</b><span class="mut kecil">{v/total*100:.0f}%</span></div>'
        for n, v, w in parts) or '<div class="mut">belum ada data</div>'

    # tren
    mx = max([t["post"] for t in d["tren"]] + [1])
    bw = 46
    if d["tren"]:
        bars = "".join(
            f'<text x="{i*bw+bw/2}" y="{104-t["post"]/mx*80}" fill="#111827" font-size="10" '
            f'text-anchor="middle">{t["post"]}</text>'
            f'<rect x="{i*bw+10}" y="{108-t["post"]/mx*80}" width="26" '
            f'height="{max(2, t["post"]/mx*80)}" fill="{ORANGE}" rx="3"/>'
            for i, t in enumerate(d["tren"]))
        labels = "".join(f'<span style="width:{bw}px;text-align:center;flex:none">{t["minggu"][-2:]}</span>'
                         for t in d["tren"])
        tren = (f'<svg viewBox="0 0 {len(d["tren"])*bw} 120" style="width:100%;height:120px">{bars}'
                f'<line x1="0" y1="108" x2="{len(d["tren"])*bw}" y2="108" stroke="#e3e6eb"/></svg>'
                f'<div style="display:flex;font-size:10px;color:#6b7280">{labels}</div>'
                f'<div class="kecil mut" style="margin-top:4px">8 minggu terakhir · angka = post relevan. '
                f'Total seluruh periode: {sum(t["post"] for t in d["tren"])} post.</div>')
    else:
        tren = '<div class="mut">belum ada post relevan</div>'

    # per platform
    baris_p = "".join(
        f"<tr><td style='text-transform:capitalize'>{p['nama']}</td><td class='num'>{p['post']}</td>"
        f"<td class='num'>{rupiah(p['likes'])}</td><td class='num'>{rupiah(p['comments'])}</td>"
        f"<td class='num'>{rupiah(p['views']) if p['views'] else '—'}</td></tr>"
        for p in d["platform"])
    tabel_p = (f"<table><thead><tr><th>Platform</th><th>Konten</th><th>Like</th>"
               f"<th>Komentar</th><th>Tayangan</th></tr></thead><tbody>{baris_p}</tbody></table>"
               f"<div class='kecil mut' style='margin-top:6px'>Facebook belum tersedia: profil pribadi "
               f"tidak terbaca API, bahkan berbayar.</div>")

    # top 5
    top = d["dosen"][:5]
    baris_t = "".join(
        f"<tr><td>{i+1}. {x['nama']}</td><td class='num'>{x['post_periode']}</td>"
        f"<td class='num'>{rupiah(x['likes']+x['comments'])}</td>"
        f"<td class='num'>{rupiah(x['views']) if x['views'] else '—'}</td>"
        f"<td class='num'><b>{x['skor'] if x['skor'] is not None else '—'}</b></td>"
        f"<td><span class='badge' style='background:{WARNA_STATUS[x['warna']]}'>{x['status']}</span></td></tr>"
        for i, x in enumerate(top))
    tabel_t = (f"<table><thead><tr><th>Dosen</th><th>Konten</th><th>Like+Komen</th>"
               f"<th>Tayangan</th><th>Skor</th><th>Status</th></tr></thead><tbody>{baris_t}</tbody></table>"
               f"<div style='margin-top:8px'><a href='/kinerja'>lihat semua →</a></div>")

    # komposisi bobot
    b = d["bobot"]
    komp = [("Konten publikasi", b["konten"], PALET[0]), ("Jangkauan/tayangan", b["jangkauan"], PALET[1]),
            ("Engagement", b["engagement"], PALET[2]), ("Kualitas konten (manual)", b["kualitas"], PALET[3]),
            ("Promosi PMB", b["pmb"], PALET[4])]
    svg2, tot_w = donut([(n, v, w) for n, v, w in komp], size=130, tebal=18)
    leg2 = "".join(f'<div><i style="background:{w}"></i><span style="flex:1">{n}</span>'
                   f'<b>{v}%</b></div>' for n, v, w in komp)

    badan = f"""{perhatian}
<div class="kpi">{kpi}</div>
<div class="grid2">
  <div class="card"><h2>Distribusi konten relevan per platform</h2>
    <div style="display:flex;align-items:center;gap:18px">
      <div style="position:relative">{svg}
        <div style="position:absolute;inset:0;display:grid;place-content:center;text-align:center">
          <div style="font-size:19px;font-weight:650">{total}</div>
          <div class="kecil mut">konten</div></div></div>
      <div class="legend" style="flex:1">{legend}</div></div></div>
  <div class="card"><h2>Tren publikasi dosen</h2>{tren}</div>
</div>
<div class="grid2">
  <div class="card"><h2>Kinerja per platform</h2>{tabel_p}</div>
  <div class="card"><h2>Komposisi skor kinerja</h2>
    <div style="display:flex;align-items:center;gap:16px">
      <div style="position:relative">{svg2}
        <div style="position:absolute;inset:0;display:grid;place-content:center;text-align:center">
          <div style="font-size:12px;font-weight:600">Skor</div></div></div>
      <div class="legend" style="flex:1">{leg2}</div></div>
    <div class="kecil mut" style="margin-top:8px">Bobot dinormalisasi ulang per dosen kalau datanya
    belum ada — bukan diisi 0.</div></div>
</div>
<div class="card"><h2>Peringkat kinerja dosen</h2>{tabel_t}</div>"""
    return page("dashboard", "Monitoring Kinerja Dosen — Media Sosial",
                "Program Studi Ilmu Komputer · FSTIK UBBG", badan, d)


def h_kinerja(d):
    baris = []
    for i, x in enumerate(d["dosen"]):
        kom = x["komponen"]
        bo = x["bobot"]
        nm = x["nilai_mentah"]
        rinci = f"""<tr><td colspan="8" style="text-align:left;padding:0">
<details><summary></summary></details></td></tr>"""
        detail_rows = "".join(
            f"<tr><td>{lbl}</td><td class='num'>{'—' if kom[k] is None else kom[k]}</td>"
            f"<td class='num'>{w}%</td><td class='num'>{'—' if kom[k] is None else round(kom[k]*w/100,1)}</td>"
            f"<td class='mut kecil'>{ket}</td></tr>"
            for k, lbl, w, ket in [
                ("konten", "Konten publikasi", bo["konten"], f"{nm['post']} post relevan bulan ini"),
                ("jangkauan", "Jangkauan/tayangan", bo["jangkauan"], f"{rupiah(nm['views'])} tayangan TikTok"),
                ("engagement", "Engagement", bo["engagement"], f"{rupiah(nm['interaksi'])} like+komentar+share"),
                ("kualitas", "Kualitas konten", bo["kualitas"], "rubrik manual 4 butir (sampel)"),
                ("pmb", "Promosi PMB", bo["pmb"], f"{nm['pmb']} post bertag PMB"),
            ])
        # total kontribusi + bobot yang benar-benar dipakai, supaya pembaca bisa
        # menjumlahkan sendiri dan tidak bingung kenapa total ≠ skor
        pakai = [(kom[k], bo[k]) for k in ("konten", "jangkauan", "engagement", "kualitas", "pmb")
                 if kom[k] is not None]
        jml_kontrib = round(sum(v * w / 100 for v, w in pakai), 1)
        bobot_pakai = sum(w for _, w in pakai)
        total_row = (f"<tr style='border-top:2px solid #cbd5e1'><td><b>Jumlah</b></td><td></td>"
                     f"<td class='num'><b>{bobot_pakai}%</b></td><td class='num'><b>{jml_kontrib}</b></td>"
                     f"<td class='mut kecil'>{jml_kontrib} ÷ {bobot_pakai}% = <b>{x['skor']}</b></td></tr>")
        baris.append(f"""<tr><td>{i+1}. {x['nama']}<br><span class="pill">{x['kelengkapan'][0]}/{x['kelengkapan'][1]} post pakai tag</span>
{' '.join(f'<span class="pill">{p[:3]}</span>' for p in x['platform'])}</td>
<td class="num">{x['post_periode']}</td><td class="num">{rupiah(x['likes'])}</td>
<td class="num">{rupiah(x['comments'])}</td>
<td class="num">{rupiah(x['views']) if x['views'] else '—'}</td>
<td class="num">{x['pmb'] or '—'}</td>
<td class="num"><b>{x['skor'] if x['skor'] is not None else '—'}</b><br>
<details><summary style="text-align:right">rincian</summary><div class="rinci" style="text-align:left"><table><thead><tr><th>Komponen</th>
<th>Nilai</th><th>Bobot</th><th>Kontribusi</th><th>Dasar</th></tr></thead><tbody>{detail_rows}{total_row}</tbody></table>
<div class="kecil mut" style="margin-top:6px">Nilai 0–100 = capaian terhadap target bulanan
konten {d['target']['post']} post · {rupiah(d['target']['views'])} tayangan ·
{rupiah(d['target']['engagement'])} interaksi · {d['target']['pmb']} post PMB.
Kontribusi = nilai × bobot / 100. Target diubah di <a href="/target">Target &amp; Penilaian</a>.</div></div></details></td>
<td><span class="badge" style="background:{WARNA_STATUS[x['warna']]}">{x['status']}</span></td></tr>""")

    ambang = " · ".join(f"≥{a['min']} {a['label']}" for a in d["ambang"] if a["min"] > 0)
    isi = f"""<div class="info">Status: {ambang}. Ambang dan bobot bisa diubah di
<a href="/target">Target &amp; Penilaian</a>.</div>
<div class="card"><table><thead><tr><th>Dosen</th><th>Konten</th><th>Like</th><th>Komentar</th>
<th>Tayangan</th><th>PMB</th><th>Skor</th><th>Status</th></tr></thead>
<tbody>{''.join(baris) or '<tr><td colspan=8 class="mut">belum ada data</td></tr>'}</tbody></table>
<div class="kecil mut" style="margin-top:8px">Kosong (−) berarti tidak ada data, bukan nilai nol.
Dosen tanpa akun TikTok tidak dihukum di komponen jangkauan; bobotnya dinormalisasi ulang.</div></div>"""
    return page("kinerja", "Kinerja Dosen", "Peringkat + rincian perhitungan skor", isi, d)


def h_platform(d):
    rows = "".join(
        f"<tr><td style='text-transform:capitalize'>{p['nama']}</td>"
        f"<td class='num'>{p['post'] or '—'}</td><td class='num'>{rupiah(p['likes']) if p['likes'] else '—'}</td>"
        f"<td class='num'>{rupiah(p['comments']) if p['comments'] else '—'}</td>"
        f"<td class='num'>{rupiah(p['views']) if p['views'] else '—'}</td>"
        f"<td class='num'>{rupiah(p['shares']) if p['shares'] else '—'}</td>"
        f"<td class='kecil mut'>{'tersedia' if p['tersedia'] else 'tidak tersedia (profil pribadi)'}</td></tr>"
        for p in d["platform"])
    eng = "".join(f"<tr><td style='text-transform:capitalize'>{p['nama']}</td>"
                  f"<td class='num'>{round((p['likes']+p['comments'])/(p['post'] or 1),1) if p['post'] else '—'}</td>"
                  f"<td class='num'>{rupiah(p['likes']) if p['likes'] else '—'}</td>"
                  f"<td class='num'>{pretty(p['likes'], p['post'])}</td></tr>"
                  for p in d["platform"] if p["post"])
    tags = "".join(f"<span class='tag'>#{t['tag']} <b>{t['n']}</b></span>" for t in d["tags"])
    isi = f"""<div class="grid2">
<div class="card"><h2>Ringkasan per platform (periode ini)</h2>
<table><thead><tr><th>Platform</th><th>Konten</th><th>Like</th><th>Komentar</th><th>Tayangan</th>
<th>Share</th><th>Status data</th></tr></thead><tbody>{rows}</tbody></table></div>
<div class="card"><h2>Rata-rata per konten</h2>
<table><thead><tr><th>Platform</th><th>Like/konten</th><th>Total like</th><th>Rasio</th></tr></thead>
<tbody>{eng or '<tr><td colspan=4 class=mut>belum ada</td></tr>'}</tbody></table>
<div class="kecil mut" style="margin-top:10px">Rasio = like dibagi tayangan. TikTok saja yang punya
tayangan, jadi perbandingan lintas platform dibatasi pada like dan komentar.</div></div>
</div>
<div class="card"><h2>Hashtag terdeteksi</h2>{tags or '<span class=mut>—</span>'}
<div class="kecil mut" style="margin-top:10px">Tag resmi (OR, tidak menambah biaya):
{' '.join('<span class=tag>#' + t + '</span>' for t in CFG['hashtags'])}</div></div>"""
    return page("platform", "Analisis Platform", "Perbandingan IG vs TikTok, keterbatasan data", isi, d)


def pretty(a, b):
    if not a or not b:
        return "—"
    return f"{a/b:.1f}x"


def h_target(d):
    b = d["bobot"]
    amb = "".join(f"<tr><td>{a['label']}</td><td class='num'>≥ {a['min']}</td></tr>" for a in d["ambang"])
    isi = f"""<div class="grid2">
<div class="card"><h2>Bobot skor kinerja</h2>
<form method="post" action="/target">
<table><tbody>
{''.join(f'<tr><td>{lbl}</td><td style="text-align:right"><input type="number" name="{k}" value="{b[k]}" min="0" max="100" style="width:80px"> %</td></tr>' for k, lbl in [("konten","Konten publikasi"),("jangkauan","Jangkauan/tayangan"),("engagement","Engagement"),("kualitas","Kualitas konten (manual)"),("pmb","Promosi PMB")])}
<tr><td class="mut">Total</td><td class="num mut">{sum(b[k] for k in ('konten','jangkauan','engagement','kualitas','pmb'))} %</td></tr>
</tbody></table>
<div style="margin-top:12px"><button type="submit">Simpan bobot</button></div>
<div class="kecil mut" style="margin-top:8px">Menyimpan bobot baru membuat versi baru. Skor periode
lama tidak diubah — supaya dosen yang kemarin “Sangat Baik” tidak berubah status secara retroaktif.</div>
</form></div>
<div class="card"><h2>Ambang status</h2><table><tbody>{amb}</tbody></table>
<div class="kecil mut" style="margin-top:10px">Ambang diubah di <code>config.json</code> agar
perubahannya tercatat di versi berkas, bukan lewat klik yang tidak berjejak.</div></div>
</div>
<div class="card"><h2>Target bulanan (dasar normalisasi konten)</h2>
<table><thead><tr><th>Metrik</th><th>Target</th></tr></thead><tbody>
<tr><td>Post relevan per dosen</td><td class="num">{d['target']['post']}</td></tr>
<tr><td>Tayangan TikTok</td><td class="num">{rupiah(d['target']['views'])}</td></tr>
<tr><td>Interaksi</td><td class="num">{rupiah(d['target']['engagement'])}</td></tr>
<tr><td>Post promosi PMB</td><td class="num">{d['target']['pmb']}</td></tr>
</tbody></table></div>"""
    return page("target", "Target &amp; Penilaian", "Bobot skor, ambang status, target bulanan", isi, d)


def h_status(d):
    w = WARNA_STATUS
    warna_log = {"ok": "#15803d", "gagal": "#b91c1c", "private": "#a16207",
                 "kosong": "#a16207", "notfound": "#b91c1c"}
    rows = "".join(
        f"<tr><td>{l['platform']}</td><td>@{l['username']}</td>"
        f"<td><span class='badge' style='background:{warna_log.get(l['status'], '#6b7280')}'>"
        f"{l['status'].upper()}</span></td><td class='kecil'>{l['pesan']}</td></tr>"
        for l in d["log"]) or "<tr><td colspan=4 class='mut'>belum ada log</td></tr>"
    ok = sum(1 for l in d["log"] if l["status"] == "ok")
    perhatian = "".join(f"<li><b>{p['teks']}</b> — {p['detail']}</li>" for p in d["perhatian"])
    isi = f"""{'<div class="warn"><b>Perlu ditindak:</b><ul>' + perhatian + '</ul></div>' if perhatian else ''}
<div class="info">Arti status: <b>OK</b> = data berhasil diambil (bukan berarti akun sudah
diverifikasi). <b>PRIVATE</b> = akun dikunci. <b>GAGAL</b> = provider menolak/error.
<b>KOSONG</b> = akun terbaca tapi tidak ada post dikembalikan. Verifikasi identitas
dilakukan di <a href="/data-dosen">Data Dosen</a>.</div>
<div class="kpi">
  <div class="card"><div class="lbl">Akun diproses</div><div class="val">{len(d['log'])}</div></div>
  <div class="card"><div class="lbl">Berhasil</div><div class="val" style="color:#15803d">{ok}</div></div>
  <div class="card"><div class="lbl">Gagal</div><div class="val" style="color:#b91c1c">{len(d['log'])-ok}</div></div>
  <div class="card"><div class="lbl">Snapshot terakhir</div><div class="val" style="font-size:16px">{d['snapshot'] or '—'}</div></div>
</div>
<div class="card"><h2>Status pengumpulan terakhir</h2>
<table><thead><tr><th>Platform</th><th>Akun</th><th>Status</th><th>Keterangan</th></tr></thead>
<tbody>{rows}</tbody></table></div>"""
    return page("status", "Status Pengumpulan", "Hijau/merah per akun — ini yang menjawab “kok kosong?”", isi, d)


def h_data_dosen(d):
    import sqlite3 as sq
    c = sq.connect(DB)
    rows_a = c.execute("""select a.nama,a.platform,a.username,a.terverifikasi,
        (select count(*) from post p where p.akun_id=a.id) from akun a order by a.nama,a.platform""").fetchall()
    tr = "".join(
        f"<tr><td>{n}</td><td>{p}</td><td>@{u}</td><td class='num'>{cnt}</td>"
        f"<td>{'<span class=badge style=background:#15803d>terverifikasi</span>' if v else '<span class=badge style=background:#a16207>belum</span>'}</td>"
        f"<td>{'' if v else f'<form class=inline method=post action=/data-dosen><input type=hidden name=aksi value=verif><input type=hidden name=platform value={p}><input type=hidden name=username value={u}><button class=ghost>Tandai benar</button></form>'}</td></tr>"
        for n, p, u, v, cnt in rows_a)
    isi = f"""<div class="info">Verifikasi = admin memastikan akun ini benar milik dosen tersebut.
Wajib untuk 80 akun: username mirip dan typo adalah kesalahan yang pasti terjadi.</div>
<div class="grid2">
<div class="card"><h2>Akun terpantau</h2>
<table><thead><tr><th>Dosen</th><th>Platform</th><th>Username</th><th>Post</th><th>Verifikasi</th><th></th></tr></thead>
<tbody>{tr or '<tr><td colspan=6 class=mut>belum ada akun</td></tr>'}</tbody></table></div>
<div class="card"><h2>Tambah akun</h2>
<form method="post" action="/data-dosen">
<table><tbody>
<tr><td>Nama dosen</td><td><input name="nama" required style="width:100%"></td></tr>
<tr><td>Platform</td><td><select name="platform"><option>instagram</option><option>tiktok</option></select></td></tr>
<tr><td>Username</td><td><input name="username" required placeholder="tanpa @"></td></tr>
</tbody></table>
<div style="margin-top:12px"><button type="submit">Tambah</button></div>
<div class="kecil mut" style="margin-top:8px">Tidak perlu password atau OAuth. Cukup username publik.
Postingan harus publik; akun private tidak terbaca.</div></form></div>
</div>"""
    return page("data-dosen", "Data Dosen", "Daftar akun + verifikasi identitas", isi, d)


def h_laporan(d):
    jml = len(d["dosen"])
    isi = f"""<div class="card"><h2>Ekspor</h2>
<table><thead><tr><th>Berkas</th><th>Isi</th><th></th></tr></thead><tbody>
<tr><td>kinerja.csv</td><td class="mut kecil">Skor per dosen + komponen + nilai mentah, periode {d['periode']}</td>
<td><a href="/export/kinerja.csv"><button class="ghost">Unduh</button></a></td></tr>
<tr><td>post.csv</td><td class="mut kecil">Semua post mentah: platform, tanggal, tag, like, komentar, tayangan</td>
<td><a href="/export/post.csv"><button class="ghost">Unduh</button></a></td></tr>
<tr><td>status.csv</td><td class="mut kecil">Log pengumpulan terakhir</td>
<td><a href="/export/status.csv"><button class="ghost">Unduh</button></a></td></tr>
</tbody></table>
<div class="kecil mut" style="margin-top:10px">{jml} dosen dalam laporan ini. CSV dibuka di Excel;
PDF cetak-layar belum dibuat.</div></div>"""
    return page("laporan", "Laporan", "Ekspor untuk lampiran rapat", isi, d)


# ---------------- server ----------------
def csv_kinerja():
    d = summary()
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["dosen", "periode", "konten", "post_total", "relevan", "like", "komentar",
                "tayangan", "pmb", "skor", "status", "konten_n", "jangkauan_n", "engagement_n",
                "kualitas_n", "pmb_n"])
    for x in d["dosen"]:
        k = x["komponen"]
        w.writerow([x["nama"], d["periode"], x["post_periode"], x["post"], x["relevan"],
                    x["likes"], x["comments"], x["views"], x["pmb"],
                    x["skor"] if x["skor"] is not None else "", x["status"],
                    k["konten"], k["jangkauan"] or "", k["engagement"] or "",
                    k["kualitas"] or "", k["pmb"] or ""])
    return out.getvalue()


def csv_post():
    c = sqlite3.connect(DB)
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["platform", "dosen", "username", "tanggal", "tipe", "relevan", "tag",
                "like", "komentar", "tayangan", "caption"])
    for r in c.execute("""select p.platform,a.nama,a.username,p.posted_at,p.tipe,p.relevan,p.tags,
        m.likes,m.comments,m.views,p.caption from post p join akun a on a.id=p.akun_id
        left join metrik m on m.post_id=p.post_id and m.platform=p.platform
        and m.captured_at=(select max(captured_at) from metrik where post_id=p.post_id and platform=p.platform)"""):
        w.writerow([*r[:10], (r[10] or "").replace("\n", " ")[:300]])
    return out.getvalue()


def csv_status():
    c = sqlite3.connect(DB)
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["waktu", "platform", "username", "status", "pesan"])
    for r in c.execute("select * from kolektor_log order by id desc limit 500"):
        w.writerow([r[5], r[1], r[2], r[3], r[4]])
    return out.getvalue()


class H(BaseHTTPRequestHandler):
    def kirim(self, body, ctype="text/html; charset=utf-8", code=200, nama=None):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        if nama:
            self.send_header("Content-Disposition", f'attachment; filename="{nama}"')
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        d = summary()
        if d.get("kosong"):
            return self.kirim("<h1>Belum ada data</h1><p>Jalankan <code>python3 collect.py</code> dulu.</p>")
        rute = {"/": (h_dashboard, "dashboard"), "/dashboard": (h_dashboard, "dashboard"),
                "/kinerja": (h_kinerja, "kinerja"),
                "/platform": (h_platform, "platform"), "/target": (h_target, "target"),
                "/status": (h_status, "status"), "/data-dosen": (h_data_dosen, "data-dosen"),
                "/laporan": (h_laporan, "laporan")}
        if u.path in rute:
            fn, _ = rute[u.path]
            return self.kirim(fn(d))
        if u.path == "/export/kinerja.csv":
            return self.kirim(csv_kinerja(), "text/csv; charset=utf-8", nama="kinerja.csv")
        if u.path == "/export/post.csv":
            return self.kirim(csv_post(), "text/csv; charset=utf-8", nama="post.csv")
        if u.path == "/export/status.csv":
            return self.kirim(csv_status(), "text/csv; charset=utf-8", nama="status.csv")
        if u.path == "/api/summary":
            return self.kirim(json.dumps(d).encode(), "application/json; charset=utf-8")
        self.kirim("<h1>404</h1><p>Halaman <code>" + u.path + "</code> tidak ada. "
                   "<a href='/'>Kembali ke dashboard</a></p>", code=404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        form = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()}
        u = urlparse(self.path)
        if u.path == "/target":
            cfg = json.load(open(os.path.join(HERE, "config.json")))
            lama = cfg["bobot"]
            baru = {k: int(form.get(k, 0) or 0) for k in
                    ("konten", "jangkauan", "engagement", "kualitas", "pmb")}
            versi = lama.get("versi", "v1")
            num = int(versi.lstrip("v") or 1)
            cfg["bobot"] = {"versi": f"v{num+1}", **baru}
            cfg["bobot_lama"] = cfg.get("bobot_lama", []) + [lama]
            json.dump(cfg, open(os.path.join(HERE, "config.json"), "w"), indent=2, ensure_ascii=False)
            return self.kirim('<meta http-equiv=refresh content="0;url=/target">', code=303)
        if u.path == "/data-dosen":
            c = sqlite3.connect(DB)
            if form.get("aksi") == "verif":
                c.execute("update akun set terverifikasi=1 where platform=? and username=?",
                          (form["platform"], form["username"]))
            elif form.get("nama"):
                c.execute("insert or ignore into akun(nama,platform,username) values(?,?,?)",
                          (form["nama"], form["platform"], form["username"].lstrip("@")))
            c.commit()
            return self.kirim('<meta http-equiv=refresh content="0;url=/data-dosen">', code=303)
        self.kirim("404", code=404)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8099))
    print(f"http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
