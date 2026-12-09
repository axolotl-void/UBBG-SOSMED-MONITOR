"""Uji menyeluruh 8 halaman: error JS, overflow, elemen rusak, aksesibilitas dasar.

Prinsip: satu masalah = satu baris. Jangan laporan panjang, cukup temuan nyata.
"""
import asyncio, json, sys, tempfile, shutil, urllib.request
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR/alat")
import websockets
from ukur import start_chrome, Cdp

HALAMAN = [
    ("dashboard", "/dashboard"),
    ("kinerja", "/kinerja"),
    ("platform", "/platform"),
    ("target", "/target"),
    ("data-dosen", "/data-dosen"),
    ("status", "/status"),
    ("laporan", "/laporan"),
    ("postingan", "/postingan"),
    ("pengaturan", "/pengaturan"),
    ("developer", "/developer"),
]

LEBAR = [(390, 844, True), (768, 1024, False), (1440, 900, False), (1920, 1080, False)]

async def main():
    port = 9800
    prof = tempfile.mkdtemp(prefix="chrm-test-")
    proc = start_chrome(port, prof)
    temuan = []
    try:
        tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json").read())
        page = next(t for t in tabs if t["type"] == "page")
        async with websockets.connect(page["webSocketDebuggerUrl"], max_size=128*1024*1024) as ws:
            c = Cdp(ws)
            await c.send("Runtime.enable"); await c.send("Page.enable")
            await c.send("Log.enable")

            # login sekali
            await c.send("Emulation.setDeviceMetricsOverride", width=1440, height=900,
                         deviceScaleFactor=1, mobile=False)
            await c.send("Page.navigate", url="http://127.0.0.1:8110/login")
            await asyncio.sleep(1.5)
            await c.ev("""(() => {document.getElementById('user').value='kaprodi';
              document.getElementById('sandi').value='UjiCoba12345';
              document.querySelector('form[action="/login"]').submit(); return 1})()""")
            await asyncio.sleep(2.5)

            # pasang penangkap error SEBELUM navigasi halaman
            await c.send("Page.addScriptToEvaluateOnNewDocument", source="""
                window.__errs = [];
                window.addEventListener('error', e =>
                    window.__errs.push((e.message||'') + ' @ ' + (e.filename||'') + ':' + (e.lineno||0)));
                window.addEventListener('unhandledrejection', e =>
                    window.__errs.push('promise: ' + (e.reason && e.reason.message || e.reason)));
            """)

            for lebar, tinggi, mobile in LEBAR:
                await c.send("Emulation.setDeviceMetricsOverride", width=lebar, height=tinggi,
                             deviceScaleFactor=1, mobile=mobile)
                for nama, rute in HALAMAN:
                    await c.send("Page.navigate", url="http://127.0.0.1:8110" + rute)
                    await asyncio.sleep(1.6)
                    r = await c.ev("""(() => {
                      const out = {};
                      out.errs = window.__errs || [];
                      out.docW = document.documentElement.scrollWidth;
                      out.vw = window.innerWidth;
                      out.overflowX = out.docW - out.vw;
                      // elemen yang melewati tepi kanan viewport
                      const lebar = [];
                      document.querySelectorAll('body *').forEach(e => {
                        const b = e.getBoundingClientRect();
                        if (b.width > 0 && b.right > out.vw + 2 && getComputedStyle(e).position !== 'fixed') {
                          lebar.push(e.tagName + '.' + String(e.className||'').split(' ')[0]
                                     + ' @' + Math.round(b.right));
                        }
                      });
                      out.melewati = lebar.slice(0, 4);
                      out.jumlahMelewati = lebar.length;
                      // teks yang terpotong (ellipsis) — hanya yang tidak wajar
                      const potong = [];
                      document.querySelectorAll('h1, h2, .nilai, .angka, td, .nama').forEach(e => {
                        if (e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).textOverflow !== 'ellipsis'
                            && e.clientWidth > 0) {
                          potong.push((e.innerText||'').trim().slice(0, 24) + ' (' + e.clientWidth + '<' + e.scrollWidth + ')');
                        }
                      });
                      out.terpotong = potong.slice(0, 4);
                      // tombol tanpa teks dan tanpa aria-label
                      // innerText kosong untuk elemen yang sedang tidak
                      // ditampilkan (mis. isi <details> tertutup), padahal
                      // tombolnya BERteks. textContent tetap membacanya, jadi
                      // dipakai sebagai cadangan supaya tidak lapor palsu.
                      out.tombolKosong = [...document.querySelectorAll('button, a.tombol, a.ikon-tombol')]
                        .filter(e => e.offsetParent !== null && e.getClientRects().length > 0)
                        .filter(e => !e.innerText.trim() && !e.textContent.trim()
                                     && !e.getAttribute('aria-label')
                                     && !e.getAttribute('title') && !e.querySelector('svg title'))
                        .length;
                      // input tanpa label
                      out.inputTanpaLabel = [...document.querySelectorAll('input:not([type=hidden]), select, textarea')]
                        .filter(e => !e.getAttribute('aria-label') && !e.getAttribute('placeholder')
                                     && !document.querySelector('label[for="' + e.id + '"]')
                                     && !e.closest('label'))
                        .map(e => e.name || e.id || e.type).slice(0, 4);
                      out.h1 = (document.querySelector('h1')||{}).innerText || null;
                      return out;
                    })()""")
                    tag = f"{nama}@{lebar}"
                    if r.get("errs"):
                        temuan.append((tag, "JS error: " + "; ".join(r["errs"][:2])))
                    if r.get("overflowX", 0) > 2:
                        temuan.append((tag, f"overflow horizontal {r['overflowX']}px -> {r['melewati']}"))
                    if r.get("terpotong"):
                        temuan.append((tag, f"teks terpotong: {r['terpotong']}"))
                    if r.get("tombolKosong"):
                        temuan.append((tag, f"{r['tombolKosong']} tombol tanpa teks/aria-label"))
                    if r.get("inputTanpaLabel"):
                        temuan.append((tag, f"input tanpa label: {r['inputTanpaLabel']}"))
                    if not r.get("h1"):
                        temuan.append((tag, "tidak ada <h1>"))

    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except Exception: proc.kill()
        shutil.rmtree(prof, ignore_errors=True)

    print(f"=== {len(temuan)} temuan ===")
    for tag, m in temuan:
        print(f"  {tag:<22} {m}")
    if not temuan:
        print("  (bersih)")
    return 1 if temuan else 0

asyncio.run(main())
