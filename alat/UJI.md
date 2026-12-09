# Uji lengkap — UBBG Monitoring

Jalankan berurutan. Semua harus hijau sebelum deploy.

```bash
cd ~/03_Proyek/UBBG-SOSMED-MONITOR
PORT=8110 python3 app.py &          # server harus hidup untuk uji browser

bash alat/jalankan_semua.sh         # jalankan SEMUA uji, cetak ringkasan
```

`jalankan_semua.sh` adalah cara termudah: satu perintah, satu tabel hasil,
exit code 0 hanya kalau semuanya lolos.

## Daftar uji

| Berkas | Menjaga |
|---|---|
| `test_app.py` | rute, animasi, aksesibilitas, CSRF, XSS, inisial, bobot segar (272 cek) |
| `audit_halaman.py` | 10 halaman 200, CSS inline terpakai, tag seimbang, tanpa token rusak |
| `uji_interaksi.py` | anon ditolak, 404 aman, CSRF, akun duplikat, impor, ekspor, filter |
| `uji_ketahanan.py` | inisial aneh, link berbahaya, rupiah None/negatif, DB kosong, config rusak |
| `uji_db_kosong.py` | deploy baru (belum ada tabel) tidak 500 — 17 cek |
| `uji_tampilan.py` | error JS, overflow, teks terpotong, tombol tanpa label — 390/768/1440/1920 |
| `uji_bobot.py` | simpan bobot benar-benar mengubah skor; total != 100 ditolak |
| `uji_wal.py` | SQLite WAL: penulis paralel tidak memblokir pembaca |
| `uji_deploy.py` | DB di `data/`, login, dashboard, 4 berkas sensitif balas 404 |
| `uji_pengaturan.py` | kelola akun pengguna, ganti sandi wajib sandi sendiri (31 cek) |
| `uji_navbar.py` | `/cari` (dosen/tag/halaman), panel notif, 10 halaman punya panel |
| `uji_baca.py` | notifikasi: badge turun saat dibaca, per pengguna, sidik berubah |
| `uji_notif.py` | tiap butir notif menuju tujuan BERBEDA + saringannya bekerja |
| `uji_total.py` | total konten per akun & per dosen, tanpa ditto/0/0 |
| `uji_token_alur.py` | token API: simpan/uji/hapus lewat UI |
| `uji_token_bocor.py` | token utuh tidak pernah terkirim ke browser |
| `uji_token_peran.py` | perilaku panel token per peran (Ketua Prodi/Admin/Operator/Pimpinan) |
| `ukur.py` | alat bantu screenshot/DOM untuk uji tampilan (dipakai `uji_tampilan.py`) |

## Skrip operasional

| Berkas | Guna |
|---|---|
| `collect_jadwal.sh` | wrapper cron collector (dipanggil crontab) |
| `pasang_jadwal.sh` | pasang jadwal cron (IG 3×/hari, TikTok 2×/minggu) |
| `jalankan_semua.sh` | jalankan seluruh uji + ringkasan |
| `bersihkan.sh` | hapus `__pycache__`, DB uji, berkas sampah |
| `bersih_screenshot.sh` | hapus screenshot yang tidak dirujuk README |

## Catatan penting

- `uji_db_kosong.py` memakai port **8111** dan `UBBG_DB` env, jadi tidak
  bentrok dengan server utama di 8110 dan tidak menyentuh `ubbg.db`.
- Uji yang mengubah state (`uji_baca.py`) membersihkan penandanya sendiri di
  awal, jadi aman dijalankan berulang.
- Semua uji memulihkan state-nya sendiri: `config.json` dan `akun` dikembalikan.
  Kalau uji terhenti paksa, cek `git status` — `config.json` harus bersih.
- `uji_tampilan.py` butuh Chrome dengan `--remote-debugging-port=9333`.
