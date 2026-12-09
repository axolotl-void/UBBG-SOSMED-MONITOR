"""Uji alur rubrik ujung-ke-ujung lewat browser nyata (bukan test client)."""
import asyncio
import json
import urllib.request

import websockets

PORT = "9333"
B = "http://127.0.0.1:8110"


def targets():
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=5) as r:
        return json.load(r)


async def main():
    t = next(x for x in targets() if x["type"] == "page")
    async with websockets.connect(t["webSocketDebuggerUrl"],
                                  max_size=32 * 1024 * 1024) as ws:
        i = [0]

        async def send(m, **p):
            i[0] += 1
            await ws.send(json.dumps({"id": i[0], "method": m, "params": p}))
            while True:
                msg = json.loads(await ws.recv())
                if msg.get("id") == i[0]:
                    if "error" in msg:
                        raise RuntimeError(msg["error"])
                    return msg.get("result", {})

        async def ev(e):
            r = await send("Runtime.evaluate", expression=e, returnByValue=True,
                           awaitPromise=True, userGesture=True)
            return r.get("result", {}).get("value")

        await send("Runtime.enable")
        await send("Page.enable")
        await send("Emulation.setDeviceMetricsOverride", width=1440, height=1000,
                   deviceScaleFactor=1, mobile=False)
        await send("Page.navigate", url=B + "/kinerja")
        await asyncio.sleep(3)

        if await ev("location.pathname") == "/login":
            print("perlu login dulu")
            return

        awal = await ev("""(() => {
            const b = document.querySelector('.nilai-kualitas .badge-pil');
            return b ? b.innerText.trim() : 'tidak ada';
        })()""")
        print("badge awal:", awal)

        # buka detail, set select ke 3, klik simpan
        await ev("""(() => {
            document.querySelectorAll('details.rincian').forEach(d => d.open = true);
        })()""")
        await asyncio.sleep(0.4)

        hasil = await ev("""(() => {
            const form = document.querySelector('form[action="/kinerja/nilai"]');
            const sel = form.querySelector('select');
            sel.value = '3';
            form.querySelector('button').click();
            return {dipilih: sel.value, nama: form.querySelector('input[name=nama]').value};
        })()""")
        print("dikirim:", hasil)
        await asyncio.sleep(3)

        jalur = await ev("location.pathname")
        akhir = await ev("""(() => {
            document.querySelectorAll('details.rincian').forEach(d => d.open = true);
            const b = document.querySelector('.nilai-kualitas .badge-pil');
            const sel = document.querySelector('form[action="/kinerja/nilai"] select');
            return {badge: b ? b.innerText.trim() : 'tidak ada',
                    terpilih: sel ? sel.value : null,
                    flash: (document.querySelector('.flash, .pesan')||{}).innerText || ''};
        })()""")
        print("setelah simpan:", akhir)

        # verifikasi DB
        import subprocess
        out = subprocess.run(
            ["python3", "-c",
             "import db;c=db.buka_siap();"
             "print(c.execute('select periode,nama,butir_lolos,dinilai_oleh from kualitas').fetchall())"],
            cwd="/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR",
            capture_output=True, text=True)
        print("DB:", out.stdout.strip())

        # bersihkan
        subprocess.run(
            ["python3", "-c",
             "import db;c=db.buka_siap();c.execute('delete from kualitas');c.commit()"],
            cwd="/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
        print("(dibersihkan)")


asyncio.run(main())
