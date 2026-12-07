"""Helper tampilan: format angka, donut SVG, warna status. Tanpa dependency."""
import math

NAVY = "#0B2A5B"
ORANGE = "#F97316"
PALET = ["#F97316", "#2563eb", "#8b5cf6", "#0d9488", "#db2777", "#64748b"]
WARNA_STATUS = {"hijau": "#15803d", "hijau-muda": "#4d7c0f", "kuning": "#a16207",
                "merah": "#b91c1c", "abu": "#6b7280"}
WARNA_LOG = {"ok": "#15803d", "gagal": "#b91c1c", "private": "#a16207",
             "kosong": "#a16207", "notfound": "#b91c1c"}


def rupiah(n):
    return f"{n:,}".replace(",", ".")


def pct(v):
    return "—" if v is None else f"{v:+d}%"


def donut(parts, size=150, tebal=22):
    """parts: [(label, nilai, warna)] -> (svg, total)."""
    total = sum(p[1] for p in parts) or 1
    cx = cy = size / 2
    r = (size - tebal) / 2
    sudut = -90.0
    busur = []
    for _label, nilai, warna in parts:
        if nilai <= 0:
            continue
        d = nilai / total * 360
        if d >= 359.99:  # segmen penuh: arc 360 derajat tidak bisa digambar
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
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
            + "".join(busur) + "</svg>"), total


def tren_svg(tren, lebar=46, tinggi=120):
    """Bar chart sederhana dari [(minggu, post)]."""
    if not tren:
        return None
    mx = max([t["post"] for t in tren] + [1])
    bars = "".join(
        f'<text x="{i*lebar+lebar/2}" y="{104-t["post"]/mx*80}" fill="#111827" '
        f'font-size="10" text-anchor="middle">{t["post"]}</text>'
        f'<rect x="{i*lebar+10}" y="{108-t["post"]/mx*80}" width="26" '
        f'height="{max(2, t["post"]/mx*80)}" fill="{ORANGE}" rx="3"/>'
        for i, t in enumerate(tren))
    labels = "".join(
        f'<span style="width:{lebar}px;text-align:center;flex:none">{t["minggu"][-2:]}</span>'
        for t in tren)
    return {
        "svg": (f'<svg viewBox="0 0 {len(tren)*lebar} {tinggi}" style="width:100%;'
                f'height:{tinggi}px">{bars}'
                f'<line x1="0" y1="108" x2="{len(tren)*lebar}" y2="108" stroke="#e3e6eb"/></svg>'),
        "labels": labels,
        "total": sum(t["post"] for t in tren),
    }
