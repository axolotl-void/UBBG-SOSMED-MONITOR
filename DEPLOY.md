# Deployment — VPS kampus (Ubuntu/Debian)

Asumsi: aplikasi di `/var/www/ubbg-monitor`, dijalankan user `www-data`, port `8110`.
Ganti `monitoring.namadomain.ac.id` dengan domain yang diberikan BTIk.

## 1. Pasang dependensi sistem

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip nginx
```

## 2. Salin proyek & venv

```bash
sudo mkdir -p /var/www/ubbg-monitor
sudo chown -R $USER:$USER /var/www/ubbg-monitor
# salin berkas proyek (rsync/git/scp), JANGAN salin .env.TOKEN lewat git
rsync -av --exclude='.env.TOKEN' --exclude='*.db' ./ user@vps:/var/www/ubbg-monitor/

cd /var/www/ubbg-monitor
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

## 3. Token & kunci rahasia

```bash
cd /var/www/ubbg-monitor
echo 'TOKEN_APIFY_ANDA' > .env.TOKEN
chmod 600 .env.TOKEN
# kunci sesi Flask (WAJIB diganti, jangan pakai default di kode)
python3 -c "import secrets;print(secrets.token_hex(32))" > .secret_key
chmod 600 .secret_key
```

Di `systemd` nanti: `Environment=SECRET_KEY=<isi .secret_key>`

## 4. Ambil data pertama

```bash
cd /var/www/ubbg-monitor && ./venv/bin/python collect.py
```

Kalau berhasil, `ubbg.db` terisi dan dashboard bisa dibuka.

## 5. systemd (supaya hidup lagi setelah reboot)

`/etc/systemd/system/ubbg-monitor.service`:

```ini
[Unit]
Description=UBBG Sosmed Monitor
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/ubbg-monitor
Environment="SECRET_KEY=ganti-dengan-isi-.secret_key"
ExecStart=/var/www/ubbg-monitor/venv/bin/gunicorn -w 4 -b 127.0.0.1:8110 app:app
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

```bash
sudo chown -R www-data:www-data /var/www/ubbg-monitor
sudo systemctl daemon-reload
sudo systemctl enable --now ubbg-monitor
sudo systemctl status ubbg-monitor
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8110/dashboard
```

Harus balas `200`.

## 6. Nginx

`/etc/nginx/sites-available/ubbg-monitor`:

```nginx
server {
    listen 80;
    server_name monitoring.namadomain.ac.id;

    client_max_body_size 2m;

    location /static/ {
        alias /var/www/ubbg-monitor/static/;
        expires 7d;
    }

    location / {
        proxy_pass http://127.0.0.1:8110;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/ubbg-monitor /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

## 7. HTTPS (wajib, karena ada login nanti)

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d monitoring.namadomain.ac.id
```

Sertifikat diperpanjang otomatis oleh timer systemd. Cek dengan `sudo certbot renew --dry-run`.

## 8. Cron pengambil data

Jam 2 pagi, tiap hari:

```bash
sudo crontab -u www-data -e
```

```cron
0 2 * * * cd /var/www/ubbg-monitor && ./venv/bin/python collect.py >> log/collect.log 2>&1
```

Buat folder log dulu: `sudo mkdir -p /var/www/ubbg-monitor/log && sudo chown www-data /var/www/ubbg-monitor/log`

## 9. Cek setelah deploy

```bash
curl -s -o /dev/null -w "%{http_code}\n" https://monitoring.namadomain.ac.id/dashboard   # 200
curl -s https://monitoring.namadomain.ac.id/export/kinerja.csv | head -2                 # ada header
sudo journalctl -u ubbg-monitor -n 30 --no-pager                                         # tanpa traceback
```

## 10. Kalau DB di luar folder proyek

`summary.py` dan `collect.py` memakai `DB = <folder skrip>/ubbg.db`.
Kalau mau DB di tempat lain (misal `/var/lib/ubbg-monitor/`), ubah satu baris di `summary.py`
dan `collect.py`, atau taruh symlink. Untuk 80 dosen, DB akan tetap di bawah 5 MB — tidak perlu
dipisah.

## Catatan keamanan

- **Belum ada login.** Siapa pun yang bisa buka domain bisa melihat semua skor dosen.
  Jangan pasang domain publik sebelum login selesai — pakai akses IP/jaringan kampus dulu,
  atau lindungi dengan basic-auth Nginx sementara:

```nginx
auth_basic "UBBG Monitoring";
auth_basic_user_file /etc/nginx/.htpasswd;
```

Buat dengan `sudo apt install apache2-utils && sudo htpasswd -c /etc/nginx/.htpasswd admin`

- `.env.TOKEN` (token Apify) tidak boleh masuk git. Sudah ada di `.gitignore`.
- Token Apify memberi akses penuh ke kredit akun. Kalau bocor, buat token baru di
  Apify Console → Settings → API tokens, lalu hapus yang lama.
