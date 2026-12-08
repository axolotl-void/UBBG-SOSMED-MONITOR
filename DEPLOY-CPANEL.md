# Deploy ke cPanel (shared hosting) — jalur cadangan

Dokumen ini untuk **shared hosting cPanel**, mis. `zegikaco` di IDWebhost,
subdomain seperti `monitoring.zegika.com`.

Kalau ada VPS sendiri, pakai `DEPLOY.md` (Gunicorn + Nginx + systemd) — lebih
longgar dan gratis. Dokumen ini untuk keadaan sebaliknya.

---

## 0. Yang WAJIB dicek sebelum mulai

Buka cPanel → cari **"Setup Python App"**.

| Hasil | Artinya |
|---|---|
| Menu ada | lanjut. Python App = Passenger. |
| Menu tidak ada | **berhenti**. Shared hosting tanpa Python App tidak bisa menjalankan Flask, titik. Pilihannya: minta aktifkan ke support, atau pakai VPS. |

Sekalian catat di kolom paket:

- **RAM** — minimal **512 MB**. Paket 256 MB akan kehabisan memori saat app +
  Passenger + cron jalan bersamaan.
- **Versi Python** — pilih **3.10 atau lebih baru** (proyek ini ditulis di 3.10.11).
- **SSH** — kalau belum aktif, minta support mengaktifkan. Tanpa SSH, semua
  langkah di bawah harus lewat Terminal cPanel atau File Manager, dan `pip
  install` sering gagal karena tidak ada shell.
- **Cron** — interval minimum. Paket murah sering membatasi ke 30 menit; itu
  **cukup**, karena collector jalan sekali seminggu.

---

## 1. Susun folder

Struktur yang dipakai (nama folder bebas, tapi ikuti bentuk ini):

```
/home/zegikaco/
├── monitoring.zegika.com/     ← document root (hanya berisi .htaccess)
└── ubbg-monitor/              ← kode aplikasi, DI LUAR document root
    ├── app.py
    ├── passenger_wsgi.py
    ├── requirements.txt
    ├── config.json
    ├── templates/
    ├── static/
    └── data/
        └── ubbg.db            ← database di sini, bukan di document root
```

**Kenapa kode di luar document root:** kalau kode ada di dalam folder yang
di-serve Apache, siapa pun bisa membuka `/.env.TOKEN` atau `/ubbg.db` lewat
URL. Berkas `.db` bisa diunduh utuh.

Unggah lewat File Manager (zip lalu Extract) atau `git clone`.

---

## 2. Buat Python App

cPanel → **Setup Python App** → **Create Application**:

| Kolom | Isi |
|---|---|
| Python version | 3.10+ |
| Application root | `ubbg-monitor` |
| Application URL | `monitoring.zegika.com` |
| Application startup file | `passenger_wsgi.py` |
| Application Entry point | `application` |

Klik **Create**. cPanel menampilkan perintah venv, mis.:

```bash
source /home/zegikaco/virtualenv/ubbg-monitor/3.11/bin/activate && cd /home/zegikaco/ubbg-monitor
```

Salin perintah itu — dipakai terus.

---

## 3. Pasang dependensi

```bash
source /home/zegikaco/virtualenv/ubbg-monitor/3.11/bin/activate
cd /home/zegikaco/ubbg-monitor
pip install -r requirements.txt
```

`requirements.txt` berisi `flask` dan `gunicorn`. **Gunicorn tidak dipakai**
di Passenger (Passenger sudah jadi servernya), tapi tidak berbahaya — cukup
beberapa MB.

---

## 4. Environment variable

Di **Setup Python App** → bagian **Environment variables**, tambahkan:

| Nama | Nilai | Kenapa |
|---|---|---|
| `SECRET_KEY` | string acak panjang | tanpa ini sesi login memakai kunci default yang ada di kode publik |
| `UBBG_DB` | `/home/zegikaco/ubbg-monitor/data/ubbg.db` | supaya web dan collector membaca berkas yang SAMA |
| `APIFY_TOKEN` | token Apify | opsional — kalau kosong, dibaca dari `.env.TOKEN` |

Buat `SECRET_KEY`:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

**Tanpa `UBBG_DB`, collector dan web akan memakai dua DB berbeda** dan dashboard
tidak pernah berubah setelah collect. Gejalanya membingungkan: collect sukses,
angka diam.

---

## 5. Database & izin

```bash
cd /home/zegikaco/ubbg-monitor
mkdir -p data
chmod 755 data
```

Kalau DB mau diunggah dari lokal, taruh di `data/ubbg.db`. Kalau mulai kosong,
`collect.py` akan membuat skemanya sendiri.

Izin yang dibutuhkan:

```bash
chmod 600 .env.TOKEN          # kalau memakai berkas, bukan env
chmod 644 config.json
```

**Kesalahan paling umum:** folder `data/` tidak bisa ditulis proses Passenger →
aplikasi jalan tapi setiap simpan gagal dengan `attempt to write a readonly
database`. Kalau itu muncul, `chmod 755 data` dan pastikan pemiliknya user
cPanel, bukan `root`.

---

## 6. Perbarui `.htaccess` di document root

`/home/zegikaco/monitoring.zegika.com/.htaccess`:

```apache
PassengerAppRoot /home/zegikaco/ubbg-monitor
PassengerBaseURI /
PassengerPython /home/zegikaco/virtualenv/ubbg-monitor/3.11/bin/python
```

Lalu **Restart** aplikasi di Setup Python App.

---

## 7. Cron untuk collector

`collect.py` **tidak** dijalankan Passenger — Passenger hanya melayani HTTP.
Jadwalkan lewat cPanel → **Cron Jobs**:

```
0 2 * * 1 /home/zegikaco/virtualenv/ubbg-monitor/3.11/bin/python /home/zegikaco/ubbg-monitor/collect.py >> /home/zegikaco/ubbg-monitor/data/collect.log 2>&1
```

Artinya: setiap Senin 02:00. Sesuaikan dengan jadwal scan bergilir
(±23 akun/hari).

**Pitfall:** cron cPanel berjalan tanpa environment shell. Jangan mengandalkan
`source activate` di dalam crontab — panggil path python venv secara langsung
seperti di atas.

---

## 8. Verifikasi

Urutannya penting — jangan lompat:

1. **App hidup?** Buka `https://monitoring.zegika.com/login`. Harus tampil
   halaman login, bukan 500.
2. **500?** Baca `~/logs/` atau `stderr.log` di folder app. Penyebab tersering:
   typo di `passenger_wsgi.py`, package belum terpasang, atau `config.json`
   tidak ditemukan.
3. **Bisa login?** Belum ada akun? Buat lewat SSH:
   ```bash
   source .../bin/activate && cd ~/ubbg-monitor
   python3 auth.py tambah --user kaprodi --nama "Ketua Prodi" --peran "Ketua Program Studi"
   ```
4. **DB terbaca?** Buka `/dashboard`. Kalau semua `—`, berarti DB kosong atau
   `UBBG_DB` menunjuk berkas yang salah.
5. **Collector jalan?** Jalankan manual dulu lewat SSH, baru percaya cron:
   ```bash
   UBBG_DB=/home/zegikaco/ubbg-monitor/data/ubbg.db \
   python3 collect.py
   ```
6. **Token aman?** Buka `https://monitoring.zegika.com/.env.TOKEN` — harus
   **404 atau 403**, bukan isi token.

---

## 9. Batasan yang harus diterima

Bukan keluhan — konsekuensi nyata shared hosting:

| Hal | Akibat |
|---|---|
| RAM dibatasi (512 MB di paket menengah) | cukup untuk 2–4 pengguna; bukan untuk puluhan bersamaan |
| Tidak ada akses root | tidak bisa ganti versi SQLite/library sistem |
| Cron minimum 30 menit | tidak bisa polling real-time — memang tidak dibutuhkan |
| Debugging lewat error_log | log dipotong, tidak sepraktis `journalctl` di VPS |
| Deploy ulang | berkas di folder app bisa tertimpa; **DB wajib di `data/`** dan ikut di-backup |

Backup = salin satu berkas:

```bash
cp data/ubbg.db ~/backup/ubbg-$(date +%F).db
```

---

## Checklist cepat

- [ ] Setup Python App ada di cPanel
- [ ] RAM paket ≥ 512 MB
- [ ] SSH (atau Terminal cPanel) aktif
- [ ] Kode di luar document root
- [ ] `data/` bisa ditulis
- [ ] `SECRET_KEY` di-set
- [ ] `UBBG_DB` di-set dan **sama** untuk web + cron
- [ ] `.env.TOKEN` izin 600, dan **404 kalau dibuka lewat URL**
- [ ] Cron memakai path python venv, bukan `source activate`
- [ ] Login berhasil, dashboard menampilkan angka
- [ ] `collect.py` dijalankan manual sekali sebelum mempercayai cron
