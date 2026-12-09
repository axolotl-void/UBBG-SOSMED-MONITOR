"""Uji browser: login developer, cek tersembunyi dari UI, tidak bisa dihapus."""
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
                                  max_size=16 * 1024 * 1024) as ws:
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
        await send("Network.clearBrowserCache")
        await send("Emulation.setDeviceMetricsOverride", width=1440, height=1000,
                   deviceScaleFactor=1, mobile=False)

        print("=== login sebagai developer ===")
        await send("Page.navigate", url=B + "/login")
        await asyncio.sleep(2.5)
        await ev("""(()=>{
          const u=document.querySelector('input[name=user]');
          const p=document.querySelector('input[name=sandi]');
          if(u&&p){u.value='developer';p.value='SandiDeveloperUji2026!';
            document.querySelector('form').submit();}
        })()""")
        await asyncio.sleep(3.5)
        jalur = await ev("location.pathname")
        user = await ev("""(() => {
            const a = document.querySelector('[class*=avatar], .pengguna');
            return (document.body.innerText.match(/Developer[^\\n]{0,30}/)||['-'])[0];
        })()""")
        print("  halaman:", jalur, "| teks:", user)

        print("\n=== halaman Pengaturan: developer tersembunyi? ===")
        await send("Page.navigate", url=B + "/pengaturan")
        await asyncio.sleep(2.5)
        r = await ev("""(() => {
            const t = document.body.innerText;
            const baris = [...document.querySelectorAll('tbody tr')]
                .map(tr => tr.innerText.replace(/\\s+/g,' ').trim().slice(0,50));
            return {baris, ada_developer: /\\bdeveloper\\b/i.test(
                        baris.join(' ')),
                    jumlah_baris: baris.length};
        })()""")
        print(" ", json.dumps(r, indent=1, ensure_ascii=False)[:400])

        print("\n=== developer bisa buka halaman pengelola? ===")
        for h in ("/dashboard", "/target", "/data-dosen", "/pengaturan"):
            await send("Page.navigate", url=B + h)
            await asyncio.sleep(1.8)
            p = await ev("location.pathname")
            print(f"  {h:16} -> {p}")


asyncio.run(main())
