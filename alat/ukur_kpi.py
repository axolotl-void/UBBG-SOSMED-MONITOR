"""Ukur: apakah catatan meter melampaui kartu? apakah tinggi kartu seragam?"""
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

        for w, h in ((1440, 1000), (1024, 900), (768, 900), (390, 844)):
            await send("Emulation.setDeviceMetricsOverride", width=w, height=h,
                       deviceScaleFactor=1, mobile=w < 600)
            await send("Page.navigate", url="http://127.0.0.1:8110/dashboard")
            await asyncio.sleep(3)
            hasil = await ev("""(()=>{
              const kartu=[...document.querySelectorAll('.stat')];
              const out = kartu.map(k=>{
                const kr = k.getBoundingClientRect();
                const cat = k.querySelector('.meter-catatan');
                const p = k.querySelector('.bawah > div');
                const ket = [];
                if (cat) {
                  const cr = cat.getBoundingClientRect();
                  if (cr.bottom > kr.bottom + 0.5) ket.push('CATATAN_KELUAR ' + Math.round(cr.bottom - kr.bottom));
                  if (cat.scrollHeight > cat.clientHeight + 1) ket.push('CATATAN_TERPOTONG');
                }
                if (p && p.scrollWidth > p.clientWidth + 1) ket.push('HINT_TERPOTONG');
                return {label: k.querySelector('.label').textContent.trim(),
                        tinggi: Math.round(kr.height), tinggiIsi: Math.round(k.scrollHeight),
                        masalah: ket};
              });
              const tinggi = [...new Set(out.map(x=>x.tinggi))];
              return {lebar: innerWidth, kartu: out, tinggiUnik: tinggi,
                      seragam: tinggi.length === 1};
            })()""")
            print(f"\n=== {w}x{h} ===")
            print("  tinggi unik:", hasil["tinggiUnik"], "seragam:", hasil["seragam"])
            for k in hasil["kartu"]:
                m = ("  !! " + ", ".join(k["masalah"])) if k["masalah"] else ""
                print(f"  {k['label'][:22]:24} tinggi={k['tinggi']:4} isi={k['tinggiIsi']:4}{m}")

asyncio.run(main())
