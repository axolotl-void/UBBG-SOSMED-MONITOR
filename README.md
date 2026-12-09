<div align="center">

<img src="docs/screenshots/alur.svg" alt="Alur UBBG Monitoring: username publik → Apify scraper → snapshot SQLite → skor kinerja" width="100%">

<br>

# UBBG Monitoring

**Dashboard kinerja media sosial dosen — Universitas Bina Bangsa Getsempena**

Mengukur apakah dosen benar-benar mempublikasikan kegiatan kampus di Instagram & TikTok,
lalu mengubahnya jadi skor yang bisa dipertanggungjawabkan di rapat prodi.

<br>

<img alt="Python" src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white">
<img alt="Flask" src="https://img.shields.io/badge/Flask-3.1-000000?style=for-the-badge&logo=flask&logoColor=white">
<img alt="SQLite" src="https://img.shields.io/badge/SQLite-3-003B57?style=for-the-badge&logo=sqlite&logoColor=white">
<img alt="Tests" src="https://img.shields.io/badge/273%20cek-lolos-2ea44f?style=for-the-badge">
<img alt="Lisensi" src="https://img.shields.io/badge/lisensi-MIT-blue?style=for-the-badge">

<br>

<a href="docs/screenshots/dashboard.png"><img src="docs/screenshots/hero-kecil.png" alt="Dashboard UBBG Monitoring" width="100%"></a>

<sub>Klik gambar untuk ukuran penuh · data nyata dari akun dosen, bukan mockup</sub>
<sub>Nama &amp; username dosen **diblur** — data orang, repo ini publik</sub>

</div>

---

## Kenapa ini ada

Dosen wajib mempublikasikan kegiatan kampus di media sosial. Masalahnya: **tidak ada cara mengukur**
apakah itu benar-benar dilakukan, dan seberapa besar jangkauannya. Menghitung manual untuk
**80 dosen × 2 platform** tidak mungkin dilakukan tiap bulan.

Aplikasi ini mengambil data **publik** tiap dosen secara otomatis, menyimpannya sebagai snapshot,
lalu menghitung skor kinerja per dosen.

**Yang tidak diperlukan:** password dosen, OAuth, atau memasang aplikasi di HP dosen.
Cukup **username publik** — atau tempel URL profilnya.

> Postingan harus publik. Akun private tidak terbaca, dan itu ditandai jelas di halaman Status,
> bukan dianggap nol.

---

## Yang benar-benar dihitung

Satu hal yang sering salah pada dashboard sejenis: **semua angka dicampur tanpa keterangan**.
Di sini setiap kartu menyebut sumbernya.

| Kartu | Isi | Catatan |
|---|---|---|
| **Dosen terpantau** | dosen yang punya post relevan bulan ini | bukan jumlah akun terdaftar |
| **Konten relevan** | post yang lolos filter hashtag resmi | dasar perhitungan skor |
| **Interaksi** | like + komentar + share, **semua** post bulan ini | termasuk yang tanpa hashtag |
| **Tayangan** | total view TikTok | Instagram tidak mempublikasikan views untuk foto |

Perbedaan itu disengaja: **hashtag mengukur kepatuhan, view mengukur jangkauan.** Mencampur
keduanya membuat angka tidak bisa dipertanggungjawabkan.

### Skor kinerja

Lima komponen dengan bobot yang bisa diubah dari halaman **Target & Penilaian**:

```
Konten publikasi    25%    jumlah post relevan vs target bulanan
Jangkauan/tayangan  22%    total view (TikTok)
Engagement          23%    like + komentar + share
Kualitas konten     15%    penilaian manual
Promosi PMB         15%    post dengan hashtag penerimaan mahasiswa
```

Total bobot **wajib 100** — kalau tidak, penyimpanan ditolak. Komponen yang tidak punya data
otomatis dikeluarkan dari perhitungan, bobotnya dinormalisasi ulang, dan dosen tidak dihukum
karena data yang platformnya memang tidak menyediakan.

---

## Fitur

<table>
<tr>
<td width="50%" valign="top">

**Pemantauan**
- Dashboard KPI dengan tren mingguan
- Peringkat dosen + rincian perhitungan skor
- Analisis per platform (IG / TikTok)
- Distribusi konten & komposisi bobot
- Total konten, like, komentar, view per dosen

**Data**
- Tambah akun dari username, `@handle`, atau URL profil
- Impor massal `nama,instagram,tiktok`
- Filter hashtag resmi (bisa diubah)
- Link langsung ke tiap postingan asli

</td>
<td width="50%" valign="top">

**Operasional**
- Collector terjadwal (cron): IG 3×/hari, TikTok 2×/minggu
- Log pengumpulan + status per akun
- Notifikasi "perlu ditindak" yang menandai sudah dibaca
- Ekspor CSV (pemisah `;` — langsung rapi di Excel Indonesia)

**Keamanan**
- Login multi-peran (Ketua Prodi, Administrator, Operator, Pimpinan)
- CSRF protection, tanpa XSS pada parameter
- Token API hanya di server — tidak pernah dikirim ke browser
- Ganti sandi wajib memasukkan sandi sendiri

</td>
</tr>
</table>

---

## Tangkapan layar

<div align="center">

### Kinerja Dosen
<a href="docs/screenshots/kinerja.png"><img src="docs/screenshots/kinerja.png" alt="Halaman Kinerja Dosen" width="100%"></a>

<sub>Peringkat + rincian tiap komponen skor, bisa dibuka per dosen</sub>

<br><br>

<table>
<tr>
<td width="50%"><a href="docs/screenshots/platform.png"><img src="docs/screenshots/platform.png" alt="Analisis Platform"></a><br><sub><b>Analisis Platform</b></sub></td>
<td width="50%"><a href="docs/screenshots/target.png"><img src="docs/screenshots/target.png" alt="Target dan Penilaian"></a><br><sub><b>Target &amp; Penilaian</b></sub></td>
</tr>
<tr>
<td width="50%"><a href="docs/screenshots/data-dosen.png"><img src="docs/screenshots/data-dosen.png" alt="Data Dosen"></a><br><sub><b>Data Dosen</b></sub></td>
<td width="50%"><a href="docs/screenshots/status.png"><img src="docs/screenshots/status.png" alt="Status Pengumpulan"></a><br><sub><b>Status Pengumpulan</b></sub></td>
</tr>
<tr>
<td width="50%"><a href="docs/screenshots/postingan.png"><img src="docs/screenshots/postingan.png" alt="Link Postingan"></a><br><sub><b>Link Postingan</b></sub></td>
<td width="50%"><a href="docs/screenshots/laporan.png"><img src="docs/screenshots/laporan.png" alt="Laporan"></a><br><sub><b>Laporan</b></sub></td>
</tr>
</table>

<br>

<img src="docs/screenshots/hp-dashboard.png" alt="Tampilan HP" width="290">

<sub>Tampilan HP — sidebar jadi bilah bawah, kartu menyesuaikan</sub>

</div>

---

## Pasang & jalankan

```bash
git clone https://github.com/axolotl-void/UBBG-SOSMED-MONITOR.git
cd UBBG-SOSMED-MONITOR

python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# token Apify: simpan di .env.TOKEN, permission 600
echo "APIFY_TOKEN=apify_api_xxxxxxxx" > .env.TOKEN
chmod 600 .env.TOKEN

# akun pertama
python3 auth.py tambah --user kaprodi --nama "Ketua Prodi" --sandi "ganti-ini"

PORT=8110 python3 app.py     # http://127.0.0.1:8110
```

Ambil data pertama kali:

```bash
python3 collect.py --platform instagram
python3 collect.py --platform tiktok
```

Pasang jadwal otomatis:

```bash
bash alat/pasang_jadwal.sh      # IG 07:00/14:00/19:00, TikTok Senin & Kamis 19:00
```

---

## Struktur

```
app.py              rute & halaman          (10 halaman)
summary.py          hitung KPI, skor, tren
collect.py          pengambil data Apify
chart.py            SVG chart (tanpa library)
db.py               koneksi SQLite WAL
auth.py             akun & login
kredensial.py       token API (masked)
akun_input.py       normalisasi username/URL
notif.py            penanda notifikasi dibaca
nilai_kualitas.py   penilaian manual (UI + CLI)
config.json         hashtag, bobot, target
templates/          14 template Jinja2
static/             CSS + JS
alat/               uji & skrip operasional
```

---

## Uji

```bash
PORT=8110 python3 app.py &
bash alat/jalankan_semua.sh
```

Satu perintah, **15 suite**, tabel ringkas di akhir. Mencakup:

`test_app.py` 273 cek · `audit_halaman` · `uji_tampilan` (4 lebar layar) ·
`uji_navbar` · `uji_baca` · `uji_notif` · `uji_total` · `uji_pengaturan` ·
`uji_crud` · `uji_interaksi` · `uji_ketahanan` · `uji_db_kosong` ·
`uji_bobot` · `uji_wal` · `uji_deploy`

Rincian tiap suite ada di [`alat/UJI.md`](alat/UJI.md).

---

## Angka nyata

Bukan contoh — hasil pengambilan sungguhan dari akun dosen UBBG:

| | |
|---|---|
| Akun terpantau | 9 akun (5 dosen + 1 akun resmi pembanding) |
| Post tersimpan | 20 post sejak 1 Des 2026 |
| Snapshot metrik | 139 baris |
| Interaksi terhitung | 146 (130 like, 8 komentar, 8 share) |
| Tayangan TikTok | 1.776 |
| Ukuran DB | 152 KB |
| Baris kode | ~9.000 |
| Uji otomatis | 15 suite, 273 cek |

### Biaya (diukur, bukan ditaksir)

| Aktor | Harga/item | Catatan |
|---|---|---|
| `apify/instagram-profile-scraper` | **$0,000217** /post | 17× lebih murah |
| `clockworks/tiktok-scraper` | **$0,00373** /item | satu-satunya yang kirim `playCount` |

30 dosen, 12 post/akun, IG 3×/hari + TikTok 2×/minggu ≈ **$3/minggu** — masuk kuota gratis $5.
Rincian hitungan: [`JADWAL.md`](JADWAL.md).

---

## Batasan yang jujur

Ini bagian yang biasanya disembunyikan. Di sini ditulis.

| Batasan | Sebab |
|---|---|
| **Views hanya dari TikTok** | Aktor Instagram tidak mengembalikan field views sama sekali — diverifikasi pada respons nyata, bukan tebakan |
| **Facebook belum tersedia** | API publik tidak membaca profil pribadi; halaman ditandai "belum tersedia", bukan 0 |
| **Akun private tidak terbaca** | Batasan platform, bukan aplikasi |
| **Bukan real-time** | Platform tidak punya notifikasi publik. Tercepat = polling. Angka = snapshot terakhir, waktunya tertera di header |
| **Data mulai 1 Des 2026** | Post lebih tua sengaja tidak diambil: web mulai dipakai Desember, dan tanpa batas ini skor bisa dihitung dari post bertahun lalu |
| **Satu post = satu pemilik** | Post kolaborasi Instagram tampil di dua profil; DB menyimpan satu baris, jadi hanya terhitung untuk satu dosen |
| **Skor dosen tanpa data = 0** | Ditandai "Perlu Perhatian", bukan disembunyikan |
| **Screenshot diblur** | Nama & username dosen disamarkan di dokumentasi. Angka, skor, dan struktur data tetap asli |

---

## Lisensi

MIT — lihat [LICENSE](LICENSE).

<div align="center">
<br>

**Dibuat untuk FSTIK, Universitas Bina Bangsa Getsempena**

<sub>Yogi Prasetya Sadewa · NIM 23210060 · S1 Ilmu Komputer</sub>

</div>
