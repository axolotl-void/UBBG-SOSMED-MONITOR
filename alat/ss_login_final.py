"""Screenshot login mobile final, 2 ukuran."""
import asyncio
import base64
import json
import os
import urllib.request

import websockets

PORT = "9333"
B = "http://127.0.0.1:8110"


def tl():
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=5) as r:
        return json.load(r)


async def main():
    os.makedirs("/tmp/hp", exist_ok=True)
    t = next(x for x in tl() if x["type"] == "page")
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
                           awaitPromise=True)
            return r.get("result", {}).get("value")

        await send("Runtime.enable")
        await send("Page.enable")
        await send("Network.enable")
        await send("Network.setCacheDisabled", cacheDisabled=True)

        for w, h, nama in ((390, 844, "login390"), (375, 667, "loginSE")):
            await send("Network.clearBrowserCookies")
            await send("Emulation.setDeviceMetricsOverride", width=w, height=h,
                       deviceScaleFactor=3, mobile=True)
            await send("Page.navigate", url=B + "/login")
            await asyncio.sleep(4)
            # matikan animasi supaya tidak tertangkap di tengah jalan
            await ev("""(()=>{
              document.querySelectorAll('*').forEach(e=>{
                e.style.animationDuration='0s'; e.style.animationDelay='0s';
              });
              window.scrollTo(0,0);
              return 1})()""")
            await asyncio.sleep(1)
            r = await send("Page.captureScreenshot", format="png")
            open(f"/tmp/hp/{nama}.png", "wb").write(base64.b64decode(r["data"]))
            print(nama, "ok")


asyncio.run(main())
