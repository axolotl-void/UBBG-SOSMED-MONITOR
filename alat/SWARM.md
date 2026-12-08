# Swarm 8 Fitur — UBBG Monitoring

Cara pakai: kirim ke Hermes
> baca `alat/SWARM.md` lalu jalankan swarm

---

## PRASYARAT (sudah terpenuhi, jangan diubah)

Tiap halaman punya file template sendiri, jadi 8 agent tidak bentrok:

| # | Fitur | File yang boleh diedit | Rute |
|---|---|---|---|
| 1 | Dashboard | `templates/dashboard.html` | `/dashboard` |
| 2 | Kinerja Dosen | `templates/kinerja.html` | `/kinerja` |
| 3 | Analisis Platform | `templates/platform.html` | `/platform` |
| 4 | Target & Penilaian | `templates/target.html` | `/target` |
| 5 | Data Dosen | `templates/data_dosen.html` | `/data-dosen` |
| 6 | Status Pengumpulan | `templates/status.html` | `/status` |
| 7 | Laporan | `templates/laporan.html` | `/laporan` |
| 8 | Link Postingan | `templates/postingan.html` | `/postingan` |

## FILE READ-ONLY (agent TIDAK boleh menulis)

`static/style.css`, `static/animasi.css`, semua `static/*.js`,
`templates/base.html`, `templates/_stat.html`, `templates/_ikon.html`,
`app.py`, `summary.py`, `chart.py`, `config.json`, `test_app.py`

Alasan: file-file itu dipakai 8 halaman. Kalau agent menulis ke situ,
perubahan satu halaman merusak tujuh lainnya.

## POLA CSS PER HALAMAN

Halaman yang belum punya `{% block gaya %}` cukup menambahkannya.
`base.html` sudah menyediakan blok kosong, jadi tidak perlu menyentuh base.

Contoh yang sudah terbukti (kinerja.html):

```jinja
{% extends 'base.html' %}
{% from '_ikon.html' import ikon %}
{% block judul %}Nama Halaman{% endblock %}

{% block gaya %}
<style>
/* semua CSS khusus halaman ini */
.sesuatu{...}
@media (max-width:760px){ ... }
</style>
{% endblock %}

{% block isi %}
...
{% endblock %}
```

Kalau butuh komponen yang sudah ada, PAKAI ULANG dari `style.css`:
`.kaca` (panel), `.stat` (kartu KPI), `.kepala` + `.aksi` (judul+tombol),
`.tombol` / `.tombol.ghost` / `.tombol.violet`, `.badge-pil`, `.pill`,
`.tabel-bungkus`, `.grid`, `.huruf`, `.mut`, `.kecil`.

Untuk kartu KPI pakai macro bersama, jangan tulis HTML sendiri:

```jinja
{% from '_stat.html' import stat with context %}
{{ stat('dosen', 'Label', nilai, 'keterangan', warna='violet', angka=nilai,
        meter=50, meter_label='3 dari 6') }}
```

## BRIEF TIAP AGENT (6 bagian, urutan ini)

1. **Path**: satu file yang boleh diedit + daftar read-only.
2. **Helper tersedia**: macro `stat`, ikon `_ikon.html`, filter `rupiah`,
   `pct`, `inisial`, `sparkline`.
3. **Isi wajib**: 4–6 butir konkret, termasuk angka yang harus muncul.
4. **Gaya rumah**: token warna `var(--violet)`, `var(--navy)`, `var(--mut)`;
   font size minimal 11px; tanpa emoji; tanpa hardcode hex baru kalau token ada.
5. **Contoh lulus review**: "baca `templates/kinerja.html` dulu" — normalisasi
   mutu tanpa mengulang ceramah 8 kali.
6. **Perintah verifikasi yang harus mencetak OK** + "jangan commit".

## VERIFIKASI PER UNIT

```bash
cd /Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR
python3 alat/audit_halaman.py
```

Harus mencetak `SEMUA BERSIH`. Kalau ada `status 500`, agent merusak Jinja.

Tambahan per halaman (ganti RUTE):

```bash
curl -s -c /tmp/ck.txt -X POST -d "user=kaprodi&sandi=UjiCoba12345" \
  http://127.0.0.1:8110/login -o /dev/null
curl -s -b /tmp/ck.txt http://127.0.0.1:8110/RUTE | grep -c "class=\""
```

## AUDIT SETELAH SWARM (asisten yang lakukan, bukan agent)

1. `python3 alat/audit_halaman.py` → semua 200.
2. `python3 test_app.py` → semua PASS.
3. Ukur di browser: tidak ada overflow horizontal di 5 lebar
   (360 / 390 / 768 / 1280 / 1920).
4. Bandingkan angka antar halaman: KPI dashboard vs tabel kinerja vs
   ringkasan laporan harus konsisten.
5. Cek tidak ada agent yang menyentuh file read-only (`git status`,
   `git diff --stat`).

## JANGAN DIPARALELKAN

Perubahan yang menyentuh komponen bersama TIDAK boleh masuk swarm —
kerjakan sendiri, satu per satu:

- sidebar `.rail`
- topbar
- kartu `.stat` (dasar)
- panel `.kaca`
- `table` / `tr` / `td` dasar
- `.tombol` dasar

Kalau permintaan user menyentuh salah satu di atas, itu **1 pekerjaan
untuk 8 halaman**, bukan 8 pekerjaan paralel.
