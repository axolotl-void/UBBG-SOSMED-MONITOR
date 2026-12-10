"""Uji AKHIR tab bar mobile — semua aspek yang pernah gagal."""
import asyncio
import base64
import json
import urllib.request

import websockets

PORT = "9333"
B = "http://127.0.0.1:8110"
masalah = []


def cek(nama, ok, bukti=""):
    print(f"  {'OK   ' if ok else 'GAGAL'} {nama:48} {bukti}")
    if not ok:
        masalah.append(nama)


def targets():
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=5) as r:
        return json.load(r)


async def main():
    t = next(x for x in targets() if x["type"] == "page")
    async with websockets.connect(t["webSocketDebuggerUrl"],
                                  max_size=64 * 1024 * 1024) as ws:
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
                           awaitPromise=True, userGesture=True)
            return r.get("result", {}).get("value")

        await send("Runtime.enable")
        await send("Page.enable")
        await send("Network.enable")
        await send("Network.setCacheDisabled", cacheDisabled=True)

        for lebar in (390, 430):
            print(f"\n=== {lebar}px ===")
            await send("Emulation.setDeviceMetricsOverride", width=lebar,
                       height=844, deviceScaleFactor=3, mobile=True)
            await send("Page.navigate", url=B + "/dashboard")
            await asyncio.sleep(3.5)
            await ev("document.querySelector('.tab-lain').open = true")
            await asyncio.sleep(0.8)

            r = await ev("""(() => {
                const rail = document.querySelector('.rail');
                const d = document.querySelector('.tab-lain');
                const sh = document.querySelector('.sheet-lain');
                const shr = sh.getBoundingClientRect();
                const rr = rail.getBoundingClientRect();
                const scr = getComputedStyle(d, '::before');

                // scrim menutupi tab bar?
                // Scrim ada di ::before milik <details>. elementFromPoint
                // mengembalikan DETAILS (host pseudo), bukan pseudo-nya.
                // Jadi uji: apakah elemen di titik itu BUKAN bagian rail,
                // dan apakah details-nya sedang terbuka (scrim aktif).
                const titik = document.elementFromPoint(window.innerWidth/2, rr.top + 20);
                const tertutup_scrim = !!titik && d.open
                    && (titik === d || d.contains(titik));

                // ikon unik: kumpulkan semua svg di tab + sheet
                // Ikon unik: HANYA yang benar-benar terlihat. Menu yang pindah
                // ke sheet tetap ada di DOM (display:none); tanpa filter ini
                // ikonnya terhitung dua kali — tesnya yang salah, bukan UI.
                const semua = [...document.querySelectorAll(
                    '.rail nav a svg, .tab-lain>summary svg, .sheet-lain a svg')]
                    .filter(s => {
                        const host = s.closest('a, summary');
                        if (!host) return false;
                        const r = host.getBoundingClientRect();
                        return r.width > 0 && r.height > 0;
                    })
                    .map(s => s.innerHTML.replace(/\\s+/g, ''));
                const unik = new Set(semua);

                return {
                  gutter: [Math.round(shr.left),
                           Math.round(window.innerWidth - shr.right)],
                  sheet_w: Math.round(shr.width),
                  dalam_layar: shr.left >= 0 && shr.right <= window.innerWidth,
                  sheet_atas_rail: shr.bottom <= rr.top + 1,
                  scrim_pos: scr.position, scrim_z: scr.zIndex,
                  rail_z: getComputedStyle(rail).zIndex,
                  tab_tertutup_scrim: tertutup_scrim,
                  jumlah_ikon: semua.length, ikon_unik: unik.size,
                  header: document.querySelector('.sheet-kepala')
                          .innerText.replace(/\\s+/g, ' '),
                  tab_putih: [...document.querySelectorAll('.rail a.aktif')].length,
                  luber: document.documentElement.scrollWidth
                         - document.documentElement.clientWidth
                };
            })()""")

            cek("sheet simetris", abs(r["gutter"][0] - r["gutter"][1]) <= 2,
                f"{r['gutter'][0]}/{r['gutter'][1]}")
            cek("sheet dalam layar", r["dalam_layar"], f"w={r['sheet_w']}")
            cek("sheet di atas tab bar", r["sheet_atas_rail"])
            cek("scrim menutupi tab bar", r["tab_tertutup_scrim"],
                f"rail_z={r['rail_z']} scrim_z={r['scrim_z']}")
            cek("semua ikon unik (tak ada kembar)",
                r["ikon_unik"] == r["jumlah_ikon"],
                f"{r['ikon_unik']}/{r['jumlah_ikon']}")
            cek("hitungan menu benar", "6 halaman" in r["header"], r["header"])
            cek("1 tab aktif", r["tab_putih"] == 1, str(r["tab_putih"]))
            cek("tanpa luber", r["luber"] == 0, f"{r['luber']}px")

        # screenshot: sheet terbuka + tab bar normal
        await send("Emulation.setDeviceMetricsOverride", width=390, height=844,
                   deviceScaleFactor=3, mobile=True)
        await send("Page.navigate", url=B + "/dashboard")
        await asyncio.sleep(3)
        r = await send("Page.captureScreenshot", format="png")
        open("/tmp/hp/final_normal.png", "wb").write(base64.b64decode(r["data"]))
        await ev("document.querySelector('.tab-lain').open = true")
        await asyncio.sleep(0.9)
        r = await send("Page.captureScreenshot", format="png")
        open("/tmp/hp/final_sheet.png", "wb").write(base64.b64decode(r["data"]))
        print("\nscreenshot: final_normal.png, final_sheet.png")


asyncio.run(main())
print(f"\nmasalah: {len(masalah)}")
if masalah:
    print("GAGAL:", masalah)
