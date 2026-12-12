# Paket aset untuk papercards

7 kartu sosial media dari data asli UBBG SOSMED MONITOR, siap dipakai
menggantikan `foto/1..3.jpg` di prototipe `WEB PAPERCARDS/index.html`.

Dibuat 2026-12-13. Sumber: `~/03_Proyek/UBBG-SOSMED-MONITOR/ubbg.db`,
tabel `post` + `metrik` (snapshot 2026-12-12 11:38 UTC).

## Isi

```
foto/kartu-1.jpg .. kartu-7.jpg
kartu.json      — metadata tiap kartu
```

7 kartu, **7 akun berbeda** (1 kartu per akun, tidak ada yang dobel).
Diambil berputar antar akun supaya tidak didominasi satu dosen.

| # | Akun | Platform | Rasio | Ukuran |
|---|---|---|---|---|
| 1 | Keperawatan | Instagram | 0.800 (4:5) | 1080×1350 |
| 2 | Kebidanan.ubbg | Instagram | 0.562 (9:16) | 759×1350 |
| 3 | PGSD.UBBG | Instagram | 0.562 (9:16) | 759×1350 |
| 4 | ILKOM UBBG | Instagram | 0.750 (3:4) | 1012×1350 |
| 5 | Prof. Dr. Lili Kasmini, M.Si | Instagram | 0.562 (9:16) | 759×1350 |
| 6 | Ully Muzakir | Instagram | 0.751 (3:4) | 1014×1350 |
| 7 | Khairuman | Instagram | 1.000 (1:1) | 1350×1350 |

## KEPUTUSAN PENTING — rasio kartu TIDAK seragam

Ini disengaja, bukan kelalaian.

Percobaan pertama memaksa semua kartu ke 760×1350 (9:16, rasio desain
papercards sekarang). Hasilnya: poster 4:5 **kehilangan teks di kiri-kanan**
— nama pembicara terpotong, URL registrasi jadi `tps://`, handle terpotong.
Percobaan kedua memakai `contain` (poster utuh): semua teks aman, tapi muncul
pita kosong 15% atas-bawah, dan itu terbaca sebagai render rusak.

Kesimpulan: satu rasio tidak bisa memuat semua sumber tanpa merusak isi.
Karena itu **kartu mengikuti rasio aslinya**, semua tinggi disamakan 1350px.

### Yang perlu diubah di prototipe

`index.html` baris 318-320 sekarang mengunci satu rasio:

```js
const CARD_PX_W = 760, CARD_PX_H = 1350;
const CARD_H = 360;
const CARD_W = CARD_H * (CARD_PX_W / CARD_PX_H);   // ≈ 202.7
```

Ganti dengan tinggi tetap + lebar per kartu:

```js
// tinggi dunia tetap; lebar mengikuti rasio masing-masing kartu
const CARD_H = 360;
const KARTU = [ /* dari kartu.json */
  { berkas: 'foto/kartu-1.jpg', rasio: 0.800 },
  { berkas: 'foto/kartu-2.jpg', rasio: 0.562 },
  // ...
];
const lebarKartu = (k) => CARD_H * k.rasio;
```

Geometri `PlaneGeometry` di baris 337 sudah punya jalur aspect-aware
(`Math.min(Math.max(CARD_H * aspect, 140), 620)`), jadi tinggal dipakai.

**Konsekuensi yang harus ditangani:** barisan jadi tidak seragam lebarnya.
README lama mencatat "Kartu di barisan = tile seragam" (aturan 6). Dengan
rasio berbeda, itu tidak berlaku lagi — pilih salah satu:

- **A.** Biarkan lebar berbeda, tapi samakan tinggi dan jarak antar kartu
  (paling jujur, terlihat seperti feed asli).
- **B.** Crop ke rasio seragam saat berbaris saja, tampil utuh saat bertebaran
  (lebih rapi tapi ada dua bentuk untuk kartu yang sama).

Aku sarankan **A** — kartu sosial media memang tidak pernah seragam.

## Metadata

`kartu.json` berisi per kartu: `akun`, `handle`, `caption`, `likes`,
`komentar`, `tanggal`, `link`, `w_px`, `h_px`, `rasio`.

Kalau mau menaruh teks di kartu (nama akun / caption), pakai data ini —
jangan mengarang. Caption sudah dipotong 160 karakter + elipsis.

## Ukuran render di sistem tujuan

Kalau nanti dipindah ke landing page UBBG SOSMED MONITOR (yang jadi tujuan
akhir), ukuran terukurnya:

- Desktop 1440/1920: kartu **±247 × 437 px** (grid 5 kolom, konten 1240px)
- Tablet 1024: **±313 × 481 px** (3 kolom)
- HP 390: **±328 × 494 px** (88% lebar, carousel)

Angka itu hasil `getBoundingClientRect()`, bukan perkiraan.

## Catatan asal gambar

Thumbnail berasal dari CDN Instagram (`scontent-*.cdninstagram.com`).
URL-nya **kedaluwarsa** (parameter `oe=` berupa timestamp). Berkas di folder
ini sudah diunduh, jadi aman. Jangan menunjuk URL aslinya langsung.
