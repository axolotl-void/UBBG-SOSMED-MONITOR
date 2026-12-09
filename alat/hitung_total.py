"""Hitung total views & interaksi: hanya relevan vs SEMUA post dosen."""
import sys
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import db, summary as smod

pemb = {a["nama"].strip().lower() for a in smod.CFG["accounts"] if a.get("pembanding")}

c = db.buka()
q = """
select a.nama, a.platform, p.post_id, p.relevan,
       m.likes, m.comments, m.views, m.shares
from post p
join akun a on a.id = p.akun_id
left join metrik m on m.post_id=p.post_id and m.platform=p.platform
  and m.captured_at=(select max(captured_at) from metrik
                     where post_id=p.post_id and platform=p.platform)
where p.posted_at >= '2026-12-01'
"""
rows = [dict(zip(("nama","plat","pid","rel","likes","comments","views","shares"), r))
        for r in c.execute(q)]
c.close()

dosen = [r for r in rows if r["nama"].strip().lower() not in pemb]
rel = [r for r in dosen if r["rel"]]

def total(lst, k):
    return sum((r[k] or 0) for r in lst)

for label, lst in (("HANYA RELEVAN (sekarang)", rel), ("SEMUA POST DOSEN", dosen)):
    print(f"\n=== {label} ===")
    print(f"  post          : {len(lst)}")
    print(f"  interaksi     : {total(lst,'likes')+total(lst,'comments')+total(lst,'shares')}"
          f"  (like {total(lst,'likes')}, kom {total(lst,'comments')}, share {total(lst,'shares')})")
    print(f"  tayangan      : {total(lst,'views')}")
    print(f"  post ber-view : {sum(1 for r in lst if r['views'] is not None)}")
    print(f"  per platform  : ", end="")
    for plat in ("instagram", "tiktok"):
        sub = [r for r in lst if r["plat"] == plat]
        print(f"{plat}={len(sub)} post/{total(sub,'views')} views/{total(sub,'likes')+total(sub,'comments')+total(sub,'shares')} interaksi", end="  ")
    print()
