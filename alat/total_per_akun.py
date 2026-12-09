"""Total konten per akun & per dosen (gabungan platform)."""
import sys
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import db

c = db.buka()
print("=== PER AKUN ===")
print(f"{'dosen':26}{'platform':11}{'username':22}{'total':>6}{'Des 2026':>9}{'relevan':>8}")
for r in c.execute("""
    select a.nama, a.platform, a.username,
           count(p.post_id) as total,
           sum(case when p.posted_at >= '2026-12-01' then 1 else 0 end) as des,
           sum(case when p.relevan = 1 then 1 else 0 end) as rel
    from akun a left join post p on p.akun_id = a.id
    group by a.id order by a.nama, a.platform"""):
    print(f"{(r[0] or '')[:24]:26}{r[1]:11}{r[2]:22}{r[3]:>6}{r[4] or 0:>9}{r[5] or 0:>8}")

print("\n=== PER DOSEN (gabungan platform) ===")
print(f"{'dosen':28}{'akun':>5}{'total':>7}{'Des':>5}{'relevan':>9}")
tot = 0
for r in c.execute("""
    select a.nama, count(distinct a.id) as n_akun,
           count(p.post_id) as total,
           sum(case when p.posted_at >= '2026-12-01' then 1 else 0 end) as des,
           sum(case when p.relevan = 1 then 1 else 0 end) as rel
    from akun a left join post p on p.akun_id = a.id
    group by a.nama order by total desc"""):
    tot += r[2] or 0
    print(f"{(r[0] or '')[:26]:28}{r[1]:>5}{r[2]:>7}{r[3] or 0:>5}{r[4] or 0:>9}")
print(f"\ntotal semua: {tot}")
c.close()
