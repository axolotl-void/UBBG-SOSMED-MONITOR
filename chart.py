"""Helper tampilan: donut SVG, line chart area, sparkline, format angka."""

NAVY = "#1e3a8a"
# Identitas UBBG: biru #1e3a8a + oranye. Grafik memakai biru sebagai aksen
# utama; oranye hanya untuk seri kedua agar tetap terbedakan dari biru.
# Jangan pakai #f97316 untuk garis yang bertemu teks putih — 2,9:1 gagal AA.
AKSEN = "#1e3a8a"
AKSEN_TERANG = "#2b4fa8"
VIOLET = AKSEN   # alias lama, dipakai beberapa pemanggil
ORANGE = "#ea580c"
# Urutan palet: biru UBBG dulu, lalu oranye, baru warna pendukung. Dua seri
# pertama adalah yang paling sering muncul (donut komposisi skor: 25% & 22%).
PALET = ["#1e3a8a", "#ea580c", "#0EA5E9", "#22C55E", "#F59E0B", "#EC4899"]

# Warna brand platform: supaya segmen donut & logo di legenda memakai warna
# yang sama. Satu sumber warna, bukan dua.
WARNA_PLATFORM = {
    "instagram": "#C13584",   # magenta IG (gradient disederhanakan jadi satu warna)
    "tiktok": "#111827",      # hitam TikTok
    "facebook": "#1877F2",    # biru Facebook
    "youtube": "#FF0000",
}

WARNA_STATUS = {"hijau": "#15803d", "hijau-muda": "#4d7c0f", "kuning": "#a16207",
                "merah": "#b91c1c", "abu": "#6b7280"}
# 'private' dan 'kosong' DIBERI WARNA BERBEDA. Dulu dua-duanya amber, sehingga
# di halaman Status "akun private" dan "akun belum posting" tidak bisa
# dibedakan tanpa membaca teks — padahal tindak lanjutnya berbeda.
WARNA_LOG = {"ok": "#22c55e", "gagal": "#ef4444", "private": "#f59e0b",
             "kosong": "#3730a3", "notfound": "#ef4444"}
# nada lembut untuk badge (bg, teks)
NADA = {
    "hijau": ("#dcfce7", "#15803d"),
    "hijau-muda": ("#ecfccb", "#3f6212"),
    "kuning": ("#fef3c7", "#a16207"),
    "merah": ("#fee2e2", "#b91c1c"),
    "abu": ("#f1f5f9", "#475569"),
    "netral": ("#e9ebf1", "#48494b"),
    "biru": ("#dbeafe", "#1d4ed8"),
}


def rupiah(n):
    # None berarti "belum diukur", bukan nol. Menampilkan 0 akan menyesatkan
    # (mis. like disembunyikan IG). Versi lama crash: f"{None:,}".
    return "—" if n is None else f"{n:,}".replace(",", ".")


def pct(v):
    return "—" if v is None else f"{v:+d}%"


def _arc(cx, cy, r, a1, a2, besar):
    x1, y1 = cx + r * __import__("math").cos(a1), cy + r * __import__("math").sin(a1)
    x2, y2 = cx + r * __import__("math").cos(a2), cy + r * __import__("math").sin(a2)
    return f"M {x1:.2f} {y1:.2f} A {r} {r} 0 {besar} 1 {x2:.2f} {y2:.2f}"


def donut(parts, size=150, tebal=20, celah=2.0):
    """parts: [(label, nilai, warna)] -> (svg, total). Cincin dengan celah halus.

    Setiap busur diberi pathLength="1" + class="busur" supaya bisa dianimasikan
    tergambar dari nol lewat stroke-dashoffset di CSS.
    """
    import math
    total = sum(p[1] for p in parts) or 1
    cx = cy = size / 2
    r = (size - tebal) / 2
    sudut = -90.0
    busur = []
    nyata = [(n, v, w) for n, v, w in parts if v > 0]
    for i, (_label, nilai, warna) in enumerate(nyata):
        d = nilai / total * 360
        gap = celah if len(nyata) > 1 else 0
        if d >= 359.99:
            # lingkaran penuh: PAKAI <path> 359.99°, bukan <circle>.
            # <circle> + stroke-linecap:round menggambar kedua ujung bertumpuk
            # di jam 3 dan terlihat seperti "celah putih / segmen pecah".
            a1 = math.radians(sudut)
            a2 = math.radians(sudut + 359.99)
            busur.append(f'<path d="{_arc(cx, cy, r, a1, a2, 1)}" fill="none" '
                         f'stroke="{warna}" stroke-width="{tebal}" '
                         f'pathLength="1" class="busur busur-{i}"/>')
            sudut += d
            continue
        a1 = math.radians(sudut + gap / 2)
        a2 = math.radians(sudut + d - gap / 2)
        besar = 1 if d > 180 else 0
        busur.append(f'<path d="{_arc(cx, cy, r, a1, a2, besar)}" fill="none" '
                     f'stroke="{warna}" stroke-width="{tebal}" stroke-linecap="round" '
                     f'pathLength="1" class="busur busur-{i}"/>')
        sudut += d
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}" '
            f'role="img">' + "".join(busur) + "</svg>"), total


def tren_svg(tren, lebar=720, tinggi=300, kunci="post", warna=VIOLET, id_="tren",
             pakai_grid=True):
    """Line chart dengan area gradient + titik. viewBox ≈2,4:1 supaya masih terbaca
    di layar HP (bukan cuma pas di desktop lebar)."""
    if not tren:
        return None
    nilai = [t[kunci] for t in tren]
    mx = max(nilai + [1]) * 1.15  # headroom supaya titik puncak tidak menempel tepi
    # ruang bawah khusus untuk label minggu, supaya tidak menempel tepi kartu
    pad_atas, pad_bawah, pad_x = 30, 44, 34
    w, h = lebar, tinggi
    n = len(tren)
    # font tetap 13 unit viewBox: desktop skala ~1.0 (≈13px), HP skala 0.88 (≈11.5px).
    # Jangan diskalakan ikut lebar viewBox — itu justru memperkecil teks di HP.
    fs = 13
    langkah = (w - pad_x * 2) / max(n - 1, 1)

    def X(i):
        return pad_x + i * langkah

    def Y(v):
        return (h - pad_bawah) - (v / mx) * (h - pad_atas - pad_bawah)

    titik = [(X(i), Y(v)) for i, v in enumerate(nilai)]
    garis = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in titik)
    area = f"{garis} L {titik[-1][0]:.1f} {h - pad_bawah} L {titik[0][0]:.1f} {h - pad_bawah} Z"

    # jarak elemen dalam unit viewBox — tetap, tidak diskalakan
    r_titik = 4
    lebar_garis = 2.2
    # Titik diberi class + nomor supaya bisa dianimasikan berdenyut bergilir.
    # Hanya titik yang punya nilai > 0 yang berdenyut; nilai 0 dibiarkan diam
    # (kalau semua berdenyut, mata tidak tahu mana yang penting).
    titik_svg = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r_titik}" fill="#fff" '
        f'stroke="{warna}" stroke-width="{lebar_garis + 0.3}" '
        f'class="titik-data{" titik-hidup" if v > 0 else ""} titik-{i}">'
        f'<title>{t["minggu"]}: {v} {kunci}</title></circle>'
        for i, ((x, y), v, t) in enumerate(zip(titik, nilai, tren)))
    label = "".join(
        f'<text x="{X(i):.1f}" y="{h - 12:.1f}" font-size="{fs}" '
        f'fill="#8c8d91" text-anchor="middle">{t["minggu"][-2:]}</text>'
        for i, t in enumerate(tren))
    nilai_svg = "".join(
        f'<text x="{x:.1f}" y="{y - 13:.1f}" font-size="{fs}" '
        f'font-weight="600" fill="#3d3d3f" text-anchor="middle">{v}</text>'
        for (x, y), v in zip(titik, nilai))

    # grid bisa dimatikan kalau chart dipakai sebagai sparkline besar
    grid_svg = ""
    if pakai_grid:
        langkah_y = max(1, int(mx / 4))
        grid = []
        for i in range(0, 8):
            v = langkah_y * i
            if v > mx:
                break
            y = Y(v)
            grid.append(
                f'<line x1="{pad_x}" y1="{y:.1f}" x2="{w - pad_x}" y2="{y:.1f}" '
                f'stroke="#eaecf3" stroke-width="1.4"/>'
                f'<text x="{pad_x - 8}" y="{y + 5:.1f}" font-size="{fs}" '
                f'fill="#a6a7ab" text-anchor="end">{v}</text>')
        grid.append(f'<text x="{pad_x - 8}" y="{pad_atas - 12}" '
                    f'font-size="{fs}" fill="#a6a7ab" text-anchor="end">post</text>')
        grid_svg = "".join(grid)

    return {
        "svg": (f'<svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;'
                f'aspect-ratio:{w}/{h}" class="chart" role="img" '
                f'aria-label="Tren {kunci} per minggu">'
                f'<defs><linearGradient id="g{id_}" x1="0" y1="0" x2="0" y2="1">'
                f'<stop offset="0%" stop-color="{warna}" stop-opacity=".28"/>'
                f'<stop offset="100%" stop-color="{warna}" stop-opacity="0"/>'
                f'</linearGradient></defs>'
                f'{grid_svg}'
                f'<path d="{area}" fill="url(#g{id_})" class="area-chart"/>'
                f'<path d="{garis}" fill="none" stroke="{warna}" stroke-width="2.2" '
                f'stroke-linejoin="round" stroke-linecap="round" pathLength="1" '
                f'class="garis-utama"/>'
                f'{nilai_svg}{titik_svg}{label}</svg>'),
        "total": sum(nilai),
    }


def sparkline(deret, lebar=120, tinggi=34, warna=VIOLET):
    """Sparkline mini tanpa sumbu, untuk kartu statistik. deret: list angka."""
    deret = [v or 0 for v in (deret or [])]
    if len(deret) < 2:
        return ""
    if not any(deret):  # semua nol: abu-abu, jangan hijau (hijau = positif)
        warna = "#cbd5e1"
    mx = max(deret + [1])
    mn = min(deret)
    span = (mx - mn) or 1
    n = len(deret)
    langkah = lebar / max(n - 1, 1)
    titik = [(i * langkah, tinggi - 3 - ((v - mn) / span) * (tinggi - 6))
             for i, v in enumerate(deret)]
    garis = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in titik)
    area = f"{garis} L {lebar} {tinggi} L 0 {tinggi} Z"
    uid = "s" + str(abs(hash(tuple(deret))) % 99999)
    return (f'<svg viewBox="0 0 {lebar} {tinggi}" class="spark" aria-hidden="true">'
            f'<defs><linearGradient id="{uid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{warna}" stop-opacity=".30"/>'
            f'<stop offset="100%" stop-color="{warna}" stop-opacity="0"/>'
            f'</linearGradient></defs>'
            f'<path d="{area}" fill="url(#{uid})"/>'
            f'<path d="{garis}" fill="none" stroke="{warna}" stroke-width="1.8" '
            f'stroke-linejoin="round" stroke-linecap="round"/></svg>')
