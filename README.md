# UBBG Sosmed Monitor

Dashboard monitoring kinerja dosen UBBG di Instagram & TikTok.
**Semua angka berasal dari data nyata** (Apify), bukan data contoh.

## Jalankan

```bash
cd ~/03_Proyek/UBBG-SOSMED-MONITOR
python3 collect.py            # ambil snapshot (butuh .env.TOKEN)
PORT=8110 python3 app.py      # http://127.0.0.1:8110
python3 test_app.py           # self-check, tanpa jaringan
python3 nilai_kualitas.py     # daftar dosen yang perlu dinilai manual
python3 nilai_kualitas.py "Lili Kasmini" 3   # nilai 3 dari 4 butir
```

Ganti `PORT` kalau 8099 dipakai proses lain (di mesin ini dipakai php).

## Halaman

| Rute | Isi |
|---|---|
| `/` | KPI, distribusi platform, tren mingguan, kinerja platform, komposisi skor, peringkat |
| `/kinerja` | Peringkat + rincian perhitungan tiap dosen (klik "rincian") |
| `/platform` | Perbandingan IG vs TikTok + keterbatasan data |
| `/target` | Ubah bobot skor, lihat ambang status & target bulanan |
| `/data-dosen` | Daftar akun, tambah akun, verifikasi identitas |
| `/status` | Status pengumpulan per akun (hijau/merah) — menjawab "kok kosong?" |
| `/laporan` | Ekspor CSV (kinerja, post mentah, log) |
| `/api/summary` | JSON untuk integrasi lain |

## Biaya (diukur, bukan diestimasi — 7 Des 2026)

| Kebutuhan | Actor | Harga/item |
|---|---|---|
| IG profil + 12 post | `apify/instagram-profile-scraper` | $0,000217 |
| TikTok akun + metrik | `apidojo/tiktok-scraper` | $0,0003 |
| TikTok alternatif | `clockworks/tiktok-scraper` | $0,00373 (12× lebih mahal) |

80 dosen (80 IG + 80 TikTok), scan 2 minggu sekali ≈ **$0,3/bulan**.
Free tier Apify $5/bulan → Rp0, masih muat 8× lipat.

## Cara skor dihitung

Nilai tiap komponen 0–100 = **capaian terhadap target bulanan**, bukan peringkat antar dosen.
Ini disengaja: kalau dinormalisasi ke dosen tertinggi, dosen yang cuma posting 1× otomatis dapat 100.

```
konten      : post relevan bulan ini / 8          (target)
jangkauan   : tayangan TikTok / 5.000
engagement  : like+komentar+share / 300
kualitas    : rubrik manual 4 butir / 4 × 100     (sampel 3 post terbaik)
pmb         : post bertag PMB / 2
```

Skor akhir = Σ(nilai × bobot) / Σ(bobot yang ada datanya).

**Komponen tanpa data tidak diisi 0** — bobotnya dibuang lalu dinormalisasi ulang.
Dosen tanpa akun TikTok tidak dihukum di komponen jangkauan.

Bobot (`config.json`): konten 25, jangkauan 20, engagement 20, kualitas 20, PMB 15.
Mengubah bobot lewat `/target` membuat **versi baru**; skor periode lama tidak berubah.

## Hashtag resmi

Filter OR, tanpa biaya tambahan. Diambil dari caption **83 post nyata** dosen:

```
#ubbg  #ubbgbermutu  #ubbgmaju  #kampusberdampak  #diktisaintekberdampak
```

Plus tag PMB: `#pmbubbg`, `#penerimaanmahasiswabaru`

Catatan: `#ubgg` (satu b) **salah tulis**. Tag asli `#ubbg` (dua b).

## Temuan lapangan yang membentuk desain ini

1. **Tanpa provider berbayar, angka tidak bisa diambil.** IG 404 di semua jalur publik
   (`web_profile_info`, HTML, mirror imginn/picuki/greatfon). TikTok profil kena WAF.
2. **`apidojo/tiktok-scraper` hanya memproses profil PERTAMA** dari array — satu run
   per akun. `clockworks` bisa batch tapi 12× lebih mahal.
3. **IG menyembunyikan like** (`likesCount: -1`) di 9 dari 47 post. Ditandai
   `like_disembunyikan`, tidak dianggap 0.
4. **FB profil pribadi tidak terbaca**, bahkan berbayar → keluar dari lingkup.
5. **Python 3.10 framework build punya bug `re.IGNORECASE`** (gagal match ASCII).
   Filter tag pakai parser manual `split("#")`, bukan regex.

## Skema DB (SQLite)

```
akun(id, nama, platform, username, terverifikasi)
post(platform, post_id, akun_id, posted_at, caption, tipe, relevan, relevan_manual, tags)
metrik(platform, post_id, captured_at, likes, comments, views, shares, like_disembunyikan)
kolektor_log(platform, username, status, pesan, waktu)
kualitas(periode, nama, butir_lolos, dinilai_oleh, waktu)
skor(periode, nama, bobot_versi, ...)
```

`metrik` append-only, PK `(platform, post_id, captured_at)` — tren butuh riwayat, bukan angka hari ini.

## Belum dikerjakan

- Cron scheduler (masih manual `collect.py`)
- Import massal 80 username dari CSV
- Login admin (sekarang terbuka di localhost)
- PDF ekspor (baru CSV)
- Notifikasi dosen belum posting
- Deploy ke VPS kampus
