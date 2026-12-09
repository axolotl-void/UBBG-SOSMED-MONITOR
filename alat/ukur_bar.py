"""Ukur lebar bar skor: harus proporsional dengan nilainya."""
import asyncio, json, urllib.request
import websockets

PORT = "9333"

def targets():
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=5) as r:
        return json.load(r)

async def main():
    t = next(x for x in targets() if x["type"] == "page" and "8110" in x["url"])
    async with websockets.connect(t["webSocketDebuggerUrl"], max_size=40*1024*1024) as ws:
        i = [0]
        async def send(m, **p):
            i[0] += 1
            await ws.send(json.dumps({"id": i[0], "method": m, "params": p}))
            while True:
                msg = json.loads(await ws.recv())
                if msg.get("id") == i[0]:
                    if "error" in msg: raise RuntimeError(msg["error"])
                    return msg.get("result", {})
        async def ev(e):
            r = await send("Runtime.evaluate", expression=e, returnByValue=True,
                           awaitPromise=True, userGesture=True)
            return r.get("result", {}).get("value")

        await send("Runtime.enable"); await send("Page.enable")
        await send("Emulation.setDeviceMetricsOverride", width=1440, height=1000,
                   deviceScaleFactor=1, mobile=False)
        await send("Page.navigate", url="http://127.0.0.1:8110/dashboard")
        await asyncio.sleep(3)

        print(json.dumps(await ev("""[...document.querySelectorAll('.baris-rings')].map(r=>{
          const skor = r.querySelector('.skor').textContent.trim();
          const track = r.querySelector('.bar-track');
          const isi = track ? track.firstElementChild : null;
          const tr = track ? track.getBoundingClientRect() : null;
          const ir = isi ? isi.getBoundingClientRect() : null;
          return {
            skor,
            trackW: tr ? Math.round(tr.width) : 0,
            isiW: ir ? Math.round(ir.width) : 0,
            isiStyleW: isi ? isi.style.width : '-',
            warna: isi ? isi.style.background : '-'
          };
        })"""), indent=1, ensure_ascii=False))

asyncio.run(main())
