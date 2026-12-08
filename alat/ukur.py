#!/usr/bin/env python3
"""Ukur UI di Chrome terpisah (port unik) lalu cetak JSON satu baris.

Dipakai agent paralel: tiap agent dapat port sendiri supaya tidak saling
mengganggu tab.

Usage:
  python3 ukur.py --port 9401 --path /dashboard --width 1280 --height 900 \
      --js "(() => ({docW: document.documentElement.scrollWidth}))()"
"""
import argparse, asyncio, base64, json, os, shutil, subprocess, sys, tempfile, time
import urllib.request

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def start_chrome(port: int, profile: str) -> subprocess.Popen:
    proc = subprocess.Popen(
        [CHROME, "--headless=new", f"--remote-debugging-port={port}",
         f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
         "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
         "--window-size=1280,1000", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1)
            return proc
        except Exception:
            time.sleep(0.25)
    raise RuntimeError(f"Chrome tidak siap di port {port}")


class Cdp:
    def __init__(self, ws, mid=0):
        self.ws, self.mid = ws, mid

    async def send(self, method, **params):
        self.mid += 1
        await self.ws.send(json.dumps({"id": self.mid, "method": method, "params": params}))
        while True:
            msg = json.loads(await self.ws.recv())
            if msg.get("id") == self.mid:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    async def ev(self, expr):
        r = await self.send("Runtime.evaluate", expression=expr, returnByValue=True,
                            awaitPromise=True)
        return r.get("result", {}).get("value")


async def run(args):
    import websockets
    profile = tempfile.mkdtemp(prefix=f"chrm-{args.port}-")
    proc = start_chrome(args.port, profile)
    try:
        tabs = json.loads(urllib.request.urlopen(
            f"http://127.0.0.1:{args.port}/json").read())
        page = next(t for t in tabs if t["type"] == "page")
        async with websockets.connect(page["webSocketDebuggerUrl"],
                                      max_size=64 * 1024 * 1024) as ws:
            c = Cdp(ws)
            await c.send("Runtime.enable")
            await c.send("Page.enable")
            await c.send("Emulation.setDeviceMetricsOverride", width=args.width,
                         height=args.height, deviceScaleFactor=1,
                         mobile=args.width < 600)
            if args.width < 600:
                await c.send("Emulation.setTouchEmulationEnabled", enabled=True,
                             maxTouchPoints=5)
            await c.send("Page.navigate", url=f"http://127.0.0.1:8110{args.path}")
            await asyncio.sleep(args.tunggu)
            hasil = await c.ev(args.js)
            if args.shot:
                r = await c.send("Page.captureScreenshot", format="png",
                                 captureBeyondViewport=args.panjang)
                open(args.shot, "wb").write(base64.b64decode(r["data"]))
            print(json.dumps(hasil, ensure_ascii=False))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--path", default="/dashboard")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=900)
    p.add_argument("--js", required=True)
    p.add_argument("--shot", default="")
    p.add_argument("--panjang", action="store_true")
    p.add_argument("--tunggu", type=float, default=2.5)
    asyncio.run(run(p.parse_args()))
