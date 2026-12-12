# Jadwal pengambilan data

Skrip: `alat/collect_jadwal.sh` · Log: `log/collect.log` · Cron: `crontab -l`

## Jadwal aktif (tahap testing, minggu 1)

| Platform | Jam | Frekuensi | Biaya/minggu |
|---|---|---|---|
| Instagram | 07:00, 14:00, 19:00 | 3× sehari | $1,64 |
| TikTok | 19:00 Senin & Kamis | 2× seminggu | $0,25 |
| Facebook | 19:00 | 1× sehari | ±$3,50 |

Total: **±$5,39/minggu** (±$23/bulan) — **di atas** kuota gratis $5/bulan.

### Kenapa Facebook hanya 1× sehari

Facebook $0,007/post (dengan filter tanggal) = **23× Instagram**. Kalau FB
disamakan penuh dengan IG (3× sehari), 6 akun × 12 post = ~$0,50/jalan →
**~$45/bulan**, kredit FREE habis dalam ~3 hari dan SEMUA scan berhenti.

1× sehari = ~$0,50/hari → **~$15/bulan**. Ini pilihan klien (opsi C).

Kalau kredit tetap kurang, urutan penurunan yang paling tidak merugikan:
1. Turunkan `resultsLimit` FB (12 → 4 post): biaya FB jadi ~$5/bulan.
2. Pindahkan FB ke 2× seminggu (Senin & Kamis, bareng TikTok): ~$4/bulan.
3. Turunkan frekuensi IG 3× → 2× sehari: hemat ~$0,55/minggu.

Pasang / perbarui:

```bash
bash alat/pasang_jadwal.sh
```

Copot:

```bash
crontab -l | grep -v 'UBBG-SOSMED-MONITOR' | crontab -
```

## Kenapa IG dan TikTok dipisah

Harga per item berbeda 17×:

| Platform | Harga | 30 akun × 12 post |
|---|---|---|
| Instagram | $0,000217/post | $0,078 |
| TikTok | $0,00373/item | $1,343 |

Kalau keduanya dijalankan tiap 3 jam: $1,42 × 21 scan = **$29,84/minggu** —
kredit $5 habis di hari ketiga.

## Batas kuota gratis

- Kredit **$5/bulan**, bukan batas jumlah akun.
- Batas per scan agar aman 7 hari: **$0,193**.
- TikTok 30 akun sekali scan = $1,34 → **hanya bisa 3× sebulan**.

## Setelah langganan $19 masuk

Ubah jadwal di `alat/pasang_jadwal.sh`:

```cron
0 7,14,19 * * *  ... ig
0 7,19    * * *  ... tiktok      # TikTok 2× sehari
```

$19 = 3,8× kredit gratis → cukup untuk 160 akun (80 dosen) 2× sebulan,
atau 30 dosen IG+TT 3× sehari.

## Kalau pindah ke server kampus

1. Salin proyek, `pip install -r requirements.txt`
2. Set `UBBG_DB` dan `APIFY_TOKEN` (lihat `DEPLOY.md`)
3. Pasang cron yang sama; ganti `UBBG_PYTHON` ke path venv server:

```cron
0 7,14,19 * * * UBBG_PYTHON=/var/www/ubbg/venv/bin/python /var/www/ubbg/alat/collect_jadwal.sh ig
```

4. Verifikasi: `tail -f log/collect.log` setelah jam 07:00.

## Memantau kesehatan

```bash
# ringkasan snapshot terakhir
python3 -c "import db;c=db.buka();[print(r) for r in c.execute(
  'select platform,max(captured_at),count(*) from metrik group by platform')]"

# kegagalan terakhir
grep -E 'GAGAL|Traceback' log/collect.log | tail -20
```

Kalau satu akun gagal (timeout Apify), jalankan ulang — collector memakai
`insert or replace`, jadi tidak ada data ganda.
