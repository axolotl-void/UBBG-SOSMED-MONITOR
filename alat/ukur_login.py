"""Ukur cacat login mobile yang bisa diukur, bukan dikira-kira.

Yang diuji:
1. Kontras WCAG placeholder & footnote (rasio nyata, bukan "kelihatan pucat")
2. Apakah ada isi terpotong (scrollHeight vs tinggi elemen terakhir)
3. Logo: huruf "U" atau logo UBBG? (sidebar sudah pakai logo, login belum?)
4. Tombol MASUK: kontras teks vs latar
5. Apakah panel ilustrasi menutupi/menempel
"""
import asyncio
import json
import urllib.request

import websockets

PORT = "9333"
B = "http://127.0.0.1:8110"


def target_list():
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=5) as r:
        return json.load(r)


JS = r"""
(() => {
  // ---------- hitung kontras WCAG ----------
  function rgb(s) {
    const m = s.match(/[\d.]+/g);
    return m ? m.slice(0, 3).map(Number) : null;
  }
  function lum([r, g, b]) {
    const f = c => { c /= 255; return c <= 0.03928 ? c/12.92
                                                : Math.pow((c+0.055)/1.055, 2.4); };
    return 0.2126*f(r) + 0.7152*f(g) + 0.0722*f(b);
  }
  function rasio(fg, bg) {
    const a = lum(rgb(fg)), b = lum(rgb(bg));
    const hi = Math.max(a, b), lo = Math.min(a, b);
    return +((hi + 0.05) / (lo + 0.05)).toFixed(2);
  }
  // latar efektif: naik ke atas sampai ketemu warna tak transparan
  function latar(el) {
    let n = el;
    while (n && n !== document.documentElement) {
      const c = getComputedStyle(n).backgroundColor;
      const m = c.match(/[\d.]+/g);
      if (m && (m.length < 4 || Number(m[3]) > 0.9)) return c;
      n = n.parentElement;
    }
    return getComputedStyle(document.body).backgroundColor;
  }

  const out = {};

  // 1. placeholder — ::placeholder tidak punya elemen, pakai warna dari CSS
  const inp = document.querySelector('.field input');
  const warnaPlaceholder = getComputedStyle(inp, '::placeholder').color;
  out.placeholder = {
    warna: warnaPlaceholder,
    latar: latar(inp),
    rasio: rasio(warnaPlaceholder, latar(inp))
  };

  // 2. teks kecil: footnote & label
  const kaki = document.querySelector('.kaki-form');
  out.footnote = {
    warna: getComputedStyle(kaki).color,
    latar: latar(kaki),
    ukuran: getComputedStyle(kaki).fontSize,
    rasio: rasio(getComputedStyle(kaki).color, latar(kaki))
  };
  const tautan = document.querySelector('.field .tautan');
  out.tautan_lupa = tautan ? {
    teks: tautan.innerText.trim(),
    warna: getComputedStyle(tautan).color,
    rasio: rasio(getComputedStyle(tautan).color, latar(tautan))
  } : null;

  // 3. tombol MASUK
  const btn = document.querySelector('.masuk-btn');
  const cs = getComputedStyle(btn);
  out.tombol = {
    teks: btn.innerText.trim(),
    warna: cs.color,
    latar_gradien: cs.backgroundImage.slice(0, 60),
    tinggi: Math.round(btn.getBoundingClientRect().height),
    lebar: Math.round(btn.getBoundingClientRect().width)
  };

  // 4. LOGO: huruf atau gambar?
  const lambang = document.querySelector('.merek .lambang');
  out.logo = {
    isi: lambang.innerText.trim(),
    ada_img: !!lambang.querySelector('img, svg'),
    tag: lambang.firstElementChild ? lambang.firstElementChild.tagName : null,
    w: Math.round(lambang.getBoundingClientRect().width),
    h: Math.round(lambang.getBoundingClientRect().height)
  };

  // 5. ada isi terpotong?
  const semua = [...document.querySelectorAll('body *')];
  let paling_bawah = 0, el_bawah = null;
  semua.forEach(e => {
    const r = e.getBoundingClientRect();
    if (r.height > 0 && r.bottom > paling_bawah) { paling_bawah = r.bottom; el_bawah = e; }
  });
  out.potong = {
    scroll_h: document.documentElement.scrollHeight,
    layar_h: window.innerHeight,
    elemen_terbawah: el_bawah ? (el_bawah.className || el_bawah.tagName) : null,
    bawah_elemen: Math.round(paling_bawah),
    lewat_layar: Math.round(paling_bawah - window.innerHeight),
    bisa_scroll: document.documentElement.scrollHeight > window.innerHeight
  };

  // 6. panel ilustrasi di HP
  const pg = document.querySelector('.panel-gambar');
  const pgs = getComputedStyle(pg);
  const pgr = pg.getBoundingClientRect();
  out.panel_gambar = {
    tampil: pgs.display !== 'none',
    tinggi: Math.round(pgr.height),
    min_height: pgs.minHeight,
    pratinjau_tinggi: Math.round(
      document.querySelector('.pratinjau').getBoundingClientRect().height),
    pb_judul_display: getComputedStyle(
      document.querySelector('.pb-judul')).display
  };

  out.luber = document.documentElement.scrollWidth
              - document.documentElement.clientWidth;

  return out;
})()
"""


async def main():
    t = next(x for x in target_list() if x["type"] == "page")
    async with websockets.connect(t["webSocketDebuggerUrl"],
                                  max_size=32 * 1024 * 1024) as ws:
        i = [0]

        async def send(m, **p):
            i[0] += 1
            await ws.send(json.dumps({"id": i[0], "method": m, "params": p}))
            while True:
                g = json.loads(await ws.recv())
                if g.get("id") == i[0]:
                    return g.get("result", {})

        async def ev(e):
            r = await send("Runtime.evaluate", expression=e, returnByValue=True,
                           awaitPromise=True)
            return r.get("result", {}).get("value")

        await send("Runtime.enable")
        await send("Network.enable")
        await send("Network.setCacheDisabled", cacheDisabled=True)
        await send("Network.clearBrowserCookies")
        await send("Emulation.setDeviceMetricsOverride", width=390, height=844,
                   deviceScaleFactor=2, mobile=True)
        await send("Page.navigate", url=B + "/login")
        await asyncio.sleep(4)

        r = await ev(JS)
        print(json.dumps(r, indent=1, ensure_ascii=False))


asyncio.run(main())
