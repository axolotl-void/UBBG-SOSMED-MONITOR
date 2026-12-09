"""Telusuri asal angka kartu KPI: tayangan 9 dan interaksi 260."""
import sys
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import db

c = db.buka()
q = """
select a.nama, a.platform, p.post_id, p.relevan, p.tags,
       m.likes, m.comments, m.views, m.shares
from post p
join akun a on a.id = p.akun_id
left join metrik m on m.post_id = p.post_id and m.platform = p.platform
where p.posted_at >= '2026-12-01'
"""
rows = [dict(zip(("nama","plat","pid","rel","tags","likes","comments","views","shares"), r))
        for r in c.execute(q)]

rel = [r for r in rows if r["rel"]]

print("=== SEMUA POST DES 2026 ===")
print(f"{'dosen':22}{'plat':7}{'rel':4}{'like':>5}{'kom':>5}{'views':>7}{'share':>6}  tags")
for r in sorted(rows, key=lambda x: (x["plat"], x["nama"])):
    print(f"{(r['nama'] or '')[:20]:22}{r['plat']:7}{r['rel']:^4}"
          f"{r['likes'] or 0:>5}{r['comments'] or 0:>5}"
          f"{r['views'] if r['views'] is not None else '-':>7}"
          f"{r['shares'] or 0:>6}  {r['tags'] or ''}")

print("\n=== YANG DIHITUNG KARTU (hanya relevan=1) ===")
for r in rel:
    print(f"  {r['nama'][:22]:24}{r['plat']:9}{r['pid']:20} "
          f"like={r['likes']} kom={r['comments']} views={r['views']} share={r['shares']}")

like = sum((r["likes"] or 0) for r in rel)
kom = sum((r["comments"] or 0) for r in rel)
sh = sum((r["shares"] or 0) for r in rel)
print(f"\ninteraksi = like {like} + komentar {kom} + share {sh} = {like+kom+sh}")

views_rel = [(r["nama"], r["pid"], r["views"]) for r in rel if r["views"]]
print(f"\ntayangan (hanya post relevan yang punya views): {views_rel}")
print(f"total tayangan SEMUA post TikTok: {sum((r['views'] or 0) for r in rows if r['plat']=='tiktok')}")

print("\n=== KALAU SEMUA POST DIHITUNG (tanpa filter hashtag) ===")
like2 = sum((r["likes"] or 0) for r in rows)
kom2 = sum((r["comments"] or 0) for r in rows)
sh2 = sum((r["shares"] or 0) for r in rows)
print(f"interaksi = {like2+kom2+sh2}  (like {like2} + kom {kom2} + share {sh2})")
print(f"tayangan  = {sum((r['views'] or 0) for r in rows)}")
c.close()
