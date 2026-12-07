# UBBG Sosmed Monitor

Dashboard monitoring kinerja dosen **Universitas Bina Bangsa Getsempena** di Instagram & TikTok.
Kaprodi dan BTIk bisa memantau like, komentar, tayangan, dan konsistensi publikasi tiap dosen —
**tanpa meminta password akun siapa pun**.

<div align="center">

![Dashboard](docs/screenshots/dashboard.png)

</div>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white">
  <img alt="Flask" src="https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white">
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white">
  <img alt="Tests" src="https://img.shields.io/badge/tests-53%20passing-2ea44f">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-blue">
</p>

---

## Masalah yang diselesaikan

Dosen UBBG wajib mempublikasikan kegiatan kampus di media sosial. Selama ini tidak ada cara
mengukur apakah itu benar-benar dilakukan, dan seberapa besar jangkauannya. Menghitung manual
untuk **80 dosen × 2 platform** tidak mungkin.

Aplikasi ini mengambil data publik tiap dosen secara otomatis, menyimpannya sebagai **snapshot
harian**, lalu menghitung skor kinerja yang bisa dipertanggungjawabkan di rapat.

**Yang tidak perlu:** password dosen, OAuth, atau instalasi aplikasi di HP dosen.
Cukup **username publik**. Postingan harus publik.

---

## Yang sudah terbukti jalan

Angka di bawah ini **bukan contoh** — hasil pengambilan nyata dari akun dosen UBBG
(7 Desember 2026):

| Metrik | Hasil |
|---|---|
| Akun terpantau | 7 akun (4 dosen + 1 akun resmi pembanding) |
| Post tertarik | 77 post (47 Instagram, 30 TikTok) |
| Lolos filter hashtag | 26 post |
| Snapshot metrik tersimpan | 77 baris |
| Ukuran database | 80 KB |
| Request paralel (4 worker Gunicorn) | 20 request → semua 200, rata-rata 25 ms |

### Biaya nyata (diukur, bukan ditaksir)

| Kebutuhan | Actor Apify | Harga/item |
|---|---|---|
| IG profil + 12 post terakhir | `apify/instagram-profile-scraper` | **$0,000217** |
| TikTok akun + metrik | `apidojo/tiktok-scraper` | **$0,0003** |
| TikTok alternatif (12× lebih mahal) | `clockworks/tiktok-scraper` | $0,00373 |

Proyeksi **80 dosen (80 IG + 80 TikTok)**, scan dua minggu sekali:

```
≈ $0,3 / bulan   →  masuk free tier Apify ($5/bulan)  →  Rp0
```

Masih muat 8× lipat dari kuota gratis.

---

## Tangkapan layar

| Kinerja Dosen | Status Pengumpulan |
|---|---|
| ![Kinerja](docs/screenshots/kinerja.png) | ![Status](docs/screenshots/status.png) |

| Target & Penilaian | Data Dosen |
|---|---|
| ![Target](docs/screenshots/target.png) | ![Data Dosen](docs/screenshots/data-dosen.png) |

---

## Cara kerja

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐     ┌────────────┐
│  collector  │────▶│    Apify     │────▶│   SQLite    │────▶│  dashboard │
│ (cron 02:00)│     │ IG + TikTok  │     │  snapshot   │     │   Flask    │
└─────────────┘     └──────────────┘     └─────────────┘     └────────────┘
      │                                         ▲
      │  filter hashtag resmi (lokal, gratis)    │
      └─────────────────────────────────────────┘
```

1. **Collector** memanggil Apify untuk tiap username → dapat 12 post terakhir + metriknya.
2. **Filter hashtag** dijalankan di server (OR, tanpa biaya tambahan).
3. **Snapshot** masuk SQLite, append-only — tren butuh riwayat, bukan angka hari ini.
4. **Dashboard** menghitung KPI, tren, dan skor dari DB. Nol angka hardcode.

---

## Skor dihitung bagaimana

Nilai tiap komponen **0–100 = capaian terhadap target bulanan**, bukan peringkat antar dosen.
Ini disengaja: kalau dinormalisasi ke dosen tertinggi, dosen yang cuma posting sekali otomatis
dapat 100 dan dosen rajin jadi rugi.

| Komponen | Bobot | Dasar nilai |
|---|---|---|
| Konten publikasi | 25% | post relevan / target 8 post |
| Jangkauan/tayangan | 20% | tayangan TikTok / target 5.000 |
| Engagement | 20% | like + komentar + share / target 300 |
| Kualitas konten | 20% | rubrik manual 4 butir (sampel 3 post) |
| Promosi PMB | 15% | post bertag PMB / target 2 |

```
skor = Σ(nilai × bobot) / Σ(bobot yang ada datanya)
```

**Komponen tanpa data tidak diisi 0.** Bobotnya dibuang lalu dinormalisasi ulang. Dosen tanpa
akun TikTok tidak dihukum di komponen jangkauan. Setiap skor bisa dibuka rinciannya — angka
tanpa cara hitung tidak akan dipercaya dosen.

Mengubah bobot membuat **versi baru**; skor periode lama tidak berubah retroaktif.

---

## Keterbatasan yang jujur

Ini bukan daftar "nanti dikerjakan". Ini batas nyata yang membentuk desain aplikasi.

| Keterbatasan | Sebab | Sikap aplikasi |
|---|---|---|
| **Facebook tidak tersedia** | Profil pribadi tidak terbaca API, bahkan berbayar | Ditampilkan `—` + keterangan, bukan 0 |
| **IG tidak punya views untuk foto** | Platform tidak mempublikasikan | Kolom tayangan hanya diisi TikTok |
| **Sebagian IG sembunyikan like** | Pemilik akun menonaktifkan | Ditandai "disembunyikan", bukan dianggap 0 |
| **"Kegiatan kampus" tidak bisa dideteksi otomatis** | Tidak ada API-nya | Wajib hashtag resmi + centang manual |
| **Angka berubah setelah diambil** | Like bisa naik/turun | Snapshot per waktu, bukan timpa |
| **Tanpa provider berbayar, mustahil** | IG menutup semua jalur publik | Diuji: 404 di 4 jalur berbeda |

### Hashtag resmi (hasil analisis 77 post nyata)

```
#ubbg  #ubbgbermutu  #ubbgmaju  #kampusberdampak  #diktisaintekberdampak
```

Plus tag PMB: `#pmbubbg` `#penerimaanmahasiswabaru`

> ⚠️ `#ubgg` (satu b) **salah tulis**. Tag yang benar-benar dipakai dosen adalah `#ubbg` (dua b).
> Kalau prodi memaksakan `#ubgg`, hasil filter akan nol selama-lamanya.

---

## Stack

| Lapisan | Teknologi | Alasan |
|---|---|---|
| Bahasa | Python 3.10+ | Sudah dipakai di lingkungan kampus |
| Web | Flask 3.1 | Micro-framework: cukup untuk 7 halaman, tidak memaksa struktur |
| Template | Jinja2 | Auto-escape XSS — penting karena ada input user |
| Database | SQLite 3 | Satu file 80 KB, tanpa server DB |
| Produksi | Gunicorn + Nginx + systemd | Standar deploy Python |
| Frontend | HTML + CSS + SVG dari Python | Tanpa npm, tanpa build step, halaman langsung jadi |

**Tidak ada React, tidak ada bundler, tidak ada node_modules.** Total 1.569 baris
(termasuk template & CSS).

---

## Struktur proyek

```
.
├── app.py               lapisan HTTP Flask: 7 rute, form, ekspor CSV
├── summary.py           query + hitung skor + agregasi periode
├── collect.py           ambil Apify → snapshot SQLite, catat log per akun
├── chart.py             donut SVG, bar chart tren, format angka
├── nilai_kualitas.py    input rubrik manual (kualitas konten)
├── config.json           hashtag resmi, bobot skor, target, ambang status
├── templates/           base + 7 halaman Jinja
├── static/style.css     seluruh tampilan
├── test_app.py          53 self-check, tanpa jaringan & tanpa pytest
├── DEPLOY.md            langkah VPS: venv, gunicorn, nginx, certbot, cron
└── requirements.txt     flask, gunicorn
```

### Skema database

```sql
akun(id, nama, platform, username, terverifikasi)
post(platform, post_id, akun_id, posted_at, caption, tipe, relevan, relevan_manual, tags)
metrik(platform, post_id, captured_at, likes, comments, views, shares, like_disembunyikan)
kolektor_log(id, platform, username, status, pesan, waktu)
kualitas(periode, nama, butir_lolos, dinilai_oleh, waktu)
```

`metrik` **append-only**, primary key `(platform, post_id, captured_at)`.
Ini inti kredibilitas: tanpa riwayat, tidak ada tren dan tidak ada bukti.

---

## Menjalankan

```bash
git clone <repo-url> && cd ubbg-monitor

python3 -m venv venv
./venv/bin/pip install -r requirements.txt

echo 'TOKEN_APIFY_ANDA' > .env.TOKEN && chmod 600 .env.TOKEN
./venv/bin/python collect.py          # ambil snapshot pertama

PORT=8110 ./venv/bin/python app.py    # http://127.0.0.1:8110
```

Self-check:

```bash
python3 test_app.py        # 53 check
python3 app.py --cek       # daftar rute terdaftar
```

Produksi (4 worker):

```bash
gunicorn -w 4 -b 127.0.0.1:8110 app:app
```

Panduan deploy lengkap: **[DEPLOY.md](DEPLOY.md)** — systemd, Nginx, HTTPS Let's Encrypt, cron.

---

## Halaman

| Rute | Isi |
|---|---|
| `/dashboard` | KPI, donut platform, tren 8 minggu, peringkat, banner "Perlu ditindak" |
| `/kinerja` | Peringkat + **rincian perhitungan** tiap dosen |
| `/platform` | Perbandingan IG vs TikTok + keterbatasan data |
| `/target` | Ubah bobot skor (ber-versi), ambang status, target bulanan |
| `/data-dosen` | Daftar akun, tambah manual, **impor massal CSV**, verifikasi identitas |
| `/status` | Status pengumpulan per akun (ok / private / gagal / kosong) |
| `/laporan` | Ekspor CSV: kinerja, post mentah, log pengumpulan |
| `/api/summary` | JSON untuk integrasi lain |

---

## Temuan teknis selama pengembangan

Dicatat karena semuanya memakan waktu untuk ditemukan:

1. **Tanpa provider berbayar, angka mustahil diambil.** IG membalas 404 di
   `i.instagram.com/api/v1/.../web_profile_info`, redirect ke login di HTML, 403 di mirror
   pihak ketiga (imginn/picuki/greatfon), dan login wall di Jina Reader. TikTok kena WAF
   `slardarWAF` dari IP datacenter.
2. **`apidojo/tiktok-scraper` hanya memproses profil PERTAMA** dari array — harus satu run
   per akun. `clockworks` bisa batch tapi 12× lebih mahal.
3. **Python 3.10 framework build punya bug `re.IGNORECASE`** — gagal match ASCII
   (`re.findall("ubgg", "#UBBG", re.I)` → `[]`). Filter hashtag memakai parser manual
   `split("#")`, bukan regex.
4. **IG menyembunyikan like** dengan nilai `-1` di 9 dari 47 post. Ditandai terpisah;
   menganggapnya 0 akan menuduh dosen tidak dapat like padahal disembunyikan pemilik akun.
5. **Donut SVG pecah kalau satu segmen 100%** — busur 360° tidak bisa digambar sebagai `arc`.
   Ditangani dengan `<circle>`.
6. **Link FB yang dikirim admin bisa salah orang.** Dari 3 link, satu menunjuk profil pribadi
   orang lain, bukan Page UBBG. Karena itu ada halaman verifikasi akun.

---

## Yang belum dikerjakan

- [ ] **Login admin** — prasyarat sebelum dipasang di domain publik
- [ ] Cron terjadwal untuk collector (sekarang manual)
- [ ] Ekspor PDF untuk lampiran rapat
- [ ] Notifikasi dosen yang belum posting
- [ ] Halaman dosen (lihat skor sendiri) — **keputusan kebijakan, bukan teknis**

> ⚠️ **Sebelum domain publik:** aplikasi ini belum punya login. Siapa pun yang tahu URL bisa
> melihat skor semua dosen. Pakai basic-auth Nginx sementara (lihat DEPLOY.md) atau akses dari
> jaringan kampus saja.

---

## Lisensi

MIT. Data dosen tidak termasuk — itu milik universitas.

<p align="center"><sub>Dibuat untuk Program Studi Ilmu Komputer · FSTIK UBBG</sub></p>
