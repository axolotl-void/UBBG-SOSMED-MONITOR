"""Cek konsistensi: kelengkapan (relevan/total) vs total_post."""
import sys
sys.path.insert(0, "/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR")
import summary as s

d = s.summary()
print(f"{'dosen':26}{'relevan':>8}{'total_post':>11}{'rasio':>8}{'post_periode':>14}")
for x in d["dosen"]:
    print(f"{x['nama'][:24]:26}{x['kelengkapan'][0]:>8}{x['total_post']:>11}"
          f"{x['kelengkapan'][0]}/{x['kelengkapan'][1]:>6}{x['post_periode']:>14}")
print()
print("CATATAN: kelengkapan[1] = d['post'] (SEMUA post tersimpan, termasuk")
print("sebelum periode). total_post = post bulan ini saja. Kalau beda, rasio")
print("kelengkapan menyesatkan.")
