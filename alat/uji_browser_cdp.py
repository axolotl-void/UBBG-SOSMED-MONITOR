"""Uji browser nyata lewat CDP: interaksi & layout yang tak teruji via HTTP."""
import asyncio
import json
import urllib.request

import websockets

PORT = "9333"
B = "http://127.0.0.1:8110"
HAL = ["/dashboard", "/kinerja", "/platform", "/target", "/data-dosen",
       "/status", "/laporan", "/postingan", "/pengaturan", "/developer"]
masalah = []


def cek(nama, ok, bukti=""):
    print(f"  {'OK   ' if ok else 'GAGAL'} {nama:54} {bukti}")
    if not ok:
        masalah.append(f"{nama} {bukti}")


def targets():
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list",
                                timeout=5) as r:
        return json.load(r)


async def main():
    t = next(x for x in targets() if x["type"] == "page")
    async with websockets.connect(t["webSocketDebuggerUrl"],
                                 max_size=80 * 1024 * 1024) as ws:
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
        await send("Emulation.setDeviceMetricsOverride", width=1440, height=900,
                   deviceScaleFactor=1, mobile=False)

        # login
        await send("Page.navigate", url=B + "/login")
        await asyncio.sleep(2)
        await ev("""(()=>{
          const u=document.querySelector('input[name=user]');
          const p=document.querySelector('input[name=sandi]');
          if(u&&p){u.value='kaprodi';p.value='UjiCoba12345';
            document.querySelector('form').submit();}
        })()""")
        await asyncio.sleep(3)
        jalur = await ev("location.pathname")
        cek("login berhasil", jalur != "/login", str(jalur))

        print("\n=== 1. OVERFLOW di 4 lebar ===")
        for w, h in ((1920, 1080), (1440, 900), (768, 1024), (390, 844)):
            await send("Emulation.setDeviceMetricsOverride", width=w, height=h,
                       deviceScaleFactor=1, mobile=(w < 500))
            for rute in HAL:
                await send("Page.navigate", url=B + rute)
                await asyncio.sleep(1.1)
                ov = await ev("""(() => ({
                    sw: document.documentElement.scrollWidth,
                    cw: document.documentElement.clientWidth}))()""")
                if ov and ov["sw"] > ov["cw"] + 1:
                    cek(f"{rute} overflow {w}px", False,
                        f"{ov['sw']}>{ov['cw']}")
            print(f"  {w}px: {len(HAL)} halaman")

        await send("Emulation.setDeviceMetricsOverride", width=1440, height=900,
                   deviceScaleFactor=1, mobile=False)

        print("\n=== 2. SIDEBAR ===")
        await send("Page.navigate", url=B + "/dashboard")
        await asyncio.sleep(2)
        tautan = await ev("""(() => [...document.querySelectorAll('aside a, nav a')]
            .filter(a => a.getBoundingClientRect().height > 0)
            .map(a => ({t: a.textContent.trim(), h: Math.round(a.getBoundingClientRect().height),
                        w: Math.round(a.getBoundingClientRect().width)})))()""")
        berlabel = [x for x in tautan if x["t"]]
        cek("sidebar punya tautan berlabel", len(berlabel) >= 9,
            f"{len(berlabel)}")
        kecil = [x for x in berlabel if x["h"] < 28]
        cek("semua tautan tinggi >= 28px", not kecil, str(kecil)[:80])

        print("\n=== 3. PENCARIAN ===")
        # input pencarian global ber-id "cari-global" (tanpa name)
        fokus = await ev("""(() => {
            const inp = document.getElementById('cari-global');
            if (!inp) return 'tidak ada input';
            inp.focus();
            return document.activeElement === inp ? 'fokus' : 'gagal';
        })()""")
        cek("input pencarian ada & bisa fokus", fokus == "fokus", str(fokus))

        # ketik sungguhan lewat Input.insertText supaya event-nya asli
        await send("Input.insertText", text="lili")
        await asyncio.sleep(1.8)
        hasil = await ev("""(() => {
            const p = document.getElementById('cari-panel')
                   || document.querySelector('[id*=cari-panel], .cari-hasil, #hasil-cari');
            if (!p) return {ada:false};
            const cs = getComputedStyle(p);
            return {ada:true, butir: p.querySelectorAll('a').length,
                    tampil: cs.display !== 'none' && cs.visibility !== 'hidden'
                            && cs.opacity !== '0',
                    teks: p.textContent.replace(/\s+/g,' ').trim().slice(0,90)};
        })()""")
        cek("pencarian 'lili' menampilkan hasil", bool(hasil and hasil.get("ada")
            and hasil.get("butir", 0) >= 1 and hasil.get("tampil")),
            str(hasil)[:110])

        print("\n=== 4. NOTIFIKASI ===")
        await send("Page.navigate", url=B + "/dashboard")
        await asyncio.sleep(2)
        n = await ev("""(() => {
            const b = document.querySelector('.badge, [class*=badge]');
            const t = document.querySelector('#lonceng, [class*=lonceng], [aria-label*=otif]');
            return {badge: b ? b.textContent.trim() : null, ada_tombol: !!t};
        })()""")
        cek("tombol lonceng ada", bool(n and n["ada_tombol"]), str(n))

        print("\n=== 5. TABEL: tombol per baris ===")
        await send("Page.navigate", url=B + "/data-dosen")
        await asyncio.sleep(2)
        baris = await ev("""(() => [...document.querySelectorAll('tbody tr')]
            .slice(0,4).map(r => [...r.querySelectorAll('button,a')]
            .map(b => b.textContent.trim()).filter(Boolean)))()""")
        cek("setiap baris punya aksi", bool(baris) and all(len(x) for x in baris),
            str(baris)[:110])

        print("\n=== 6. KONTRAS ===")
        k = await ev("""(() => {
            function lum(c) {
                const m = c.match(/[\\d.]+/g);
                if (!m) return null;
                const [r,g,b] = m.slice(0,3).map(Number).map(v => {
                    v/=255; return v<=0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055,2.4);
                });
                return 0.2126*r+0.7152*g+0.0722*b;
            }
            const bad = [];
            for (const el of document.querySelectorAll('h1,h2,h3,td,p,th')) {
                const tx = el.textContent.trim();
                if (!tx) continue;
                const s = getComputedStyle(el);
                let bg = s.backgroundColor, node = el;
                while (node && (bg === 'rgba(0, 0, 0, 0)' || !bg)) {
                    node = node.parentElement;
                    if (node) bg = getComputedStyle(node).backgroundColor;
                }
                const l1 = lum(s.color), l2 = lum(bg || 'rgb(255,255,255)');
                if (l1 === null || l2 === null) continue;
                const rr = (Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05);
                if (rr < 3.0) bad.push({t: tx.slice(0,24), r: +rr.toFixed(2)});
            }
            return bad.slice(0,6);
        })()""")
        cek("tidak ada teks kontras < 3.0", not k, str(k)[:130])


asyncio.run(main())
print(f"\n=== RINGKASAN ===\nmasalah: {len(masalah)}")
for m in masalah[:12]:
    print(f"  - {m}")
