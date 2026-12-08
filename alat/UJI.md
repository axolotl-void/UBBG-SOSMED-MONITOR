# Uji lengkap — UBBG Monitoring

Jalankan berurutan. Semua harus hijau sebelum deploy.

```bash
cd ~/03_Proyek/UBBG-SOSMED-MONITOR
PORT=8110 python3 app.py &          # server harus hidup untuk uji browser

python3 test_app.py                 # 235 self-check
python3 alat/audit_halaman.py       # 8 halaman: status, CSS, token rusak
python3 alat/uji_interaksi.py       # login, CSRF, XSS, form, impor, ekspor, filter
python3 alat/uji_ketahanan.py       # input aneh, DB kosong, config rusak, bobot 250%
python3 alat/uji_db_kosong.py       # 8 halaman dengan DB kosong (port 8111)
python3 alat/uji_tampilan.py        # 8 halaman x 4 lebar: error JS, overflow, label
python3 alat/uji_bobot.py           # bobot: total!=100 ditolak, ==100 diterima
```

## Apa yang dijaga tiap uji

| Berkas | Menjaga |
|---|---|
| `test_app.py` | rute, animasi, aksesibilitas, CSRF, XSS, inisial, bobot segar |
| `audit_halaman.py` | 8 halaman 200, CSS inline terpakai, tag seimbang, tanpa token rusak |
| `uji_interaksi.py` | anon ditolak, 404 aman, CSRF, akun duplikat, impor, ekspor, filter, pesan login tidak bocor |
| `uji_ketahanan.py` | inisial aneh, link berbahaya, rupiah None/negatif, DB kosong, config rusak, bobot 250% |
| `uji_db_kosong.py` | deploy baru (belum ada tabel) tidak 500 |
| `uji_tampilan.py` | error JS, overflow horizontal, teks terpotong, tombol tanpa label — di 390/768/1440/1920 |
| `uji_bobot.py` | simpan bobot benar-benar mengubah skor; total != 100 ditolak |

## Catatan penting

- `uji_db_kosong.py` memakai port **8111** dan `UBBG_DB` env, jadi tidak
  bentrok dengan server utama di 8110 dan tidak menyentuh `ubbg.db`.
- Semua uji memulihkan state-nya sendiri: `config.json` dan `akun` dikembalikan.
  Kalau uji terhenti paksa, cek `git status` — `config.json` harus bersih.
- `uji_tampilan.py` butuh Chrome + `alat/ukur.py` (sudah ada).
