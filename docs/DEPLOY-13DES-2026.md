Deploy produksi 13 Des 2026 — catatan lengkap
=============================================
Target: https://simsos.zegika.com
Server: 203.161.184.124 · app root /home/zegikaco/simsos-monitor
Docroot: /home/zegikaco/simsos.zegika.com
Venv:    /home/zegikaco/virtualenv/simsos-monitor/3.11

STATUS AKHIR: BERHASIL

Kode terpasang       : a5ab168 (GitHub main)
Landing /            : 200, judul "Kinerja Medsos Dosen, Terukur"
Halaman dalam        : 302 (butuh login) — benar
Aset                 : kartu-sosmed 7/7, landing.css, landing-anim.css, logo, favicon — 200
Kartu postingan      : 10/10 bergambar (naturalWidth 248-352), nol gambar rusak
Angka landing        : 25 akun · 40 konten · 640 interaksi

DB
--
Skema termigrasi otomatis: akun.jenis, post.link, post.thumb, post.thumb_alt
Data utuh: akun 26 · post 40 · metrik 275 · kolektor_log 145 · pengguna 5 · notif_dibaca 15
Integritas: ok
Jenis akun setelah sinkron: prodi 16 · dosen 9 · pembanding 1

THUMBNAIL POST — masalah & solusi
----------------------------------
Masalah: production kosong ("Belum ada post yang bisa ditampilkan").
Sebab: post.thumb NULL semua; collector belum jalan sejak kolom dibuat.

Solusi (tanpa menunggu collector):
1. 25 dari 40 post produksi punya padanan ber-thumb di DB lokal.
2. Unduh 25 gambar dari CDN (8,03 MB) -> kompres 440px q72 -> 0,67 MB.
3. Unggah ke /static/post-thumb/ di server (25/25 -> HTTP 200).
4. UPDATE post.thumb = '/static/post-thumb/<platform>_<post_id>.jpg'.
5. Unggah balik ubbg.db.

PENTING: gambar disimpan LOKAL, tidak bergantung CDN Instagram yang
bertanda tangan waktu dan bisa mati kapan saja.

CARA RESTART PASSENGER (dokumentasi — penting)
-----------------------------------------------
Tidak ada Terminal di cPanel ini. API restart tidak tersedia.
Yang BEKERJA:
  tulis ulang /home/zegikaco/simsos-monitor/tmp/restart.txt
  (ubah isinya, mis. "r<timestamp>") -> Passenger memuat ulang aplikasi.

Yang TIDAK bekerja:
- menyentuh passenger_wsgi.py (bytecode di-cache)
- menulis ulang .htaccess di docroot
- API PassengerApps/restart, Cron/add_line (modul tidak terpasang)
- Application Manager & Setup Python App: aplikasi tidak terdaftar

BACKUP
------
/tmp/backup-prod-ubbg.db     DB produksi sebelum deploy (155.648 B)
/tmp/backup-kode-lama/       app.py collect.py summary.py auth.py db.py dll
/tmp/htaccess-lama.txt       .htaccess (tidak diubah permanen)

SISA PEKERJAAN
--------------
1. 15 dari 40 post BELUM ber-thumb (11 TikTok + 4 IG tanpa padanan lokal).
   Akan terisi sendiri saat collector jalan (cron 17 2 * * 1, Senin 02:17).
2. kualitas = 0 di produksi. Skor komponen 15% kosong untuk semua dosen.
   Isi lewat halaman Kinerja -> rincian -> butir rubrik.
3. Sandi kaprodi masih default pabrik -> WAJIB diganti sebelum serah-terima.
