#!/bin/bash
# Bersihkan berkas yang tidak dipakai. Semua yang dihapus di sini TIDAK
# dirujuk kode: dicek dengan grep nama berkas di seluruh .py/.html/.js/.md.
set -e
cd "$(dirname "$0")/.." || exit 1

echo "=== SEBELUM ==="
du -sh . | cut -f1

# 1. __pycache__ (selalu dibuat ulang, tidak perlu disimpan)
find . -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
find . -name "*.pyc" -delete 2>/dev/null || true
find . -name ".DS_Store" -delete 2>/dev/null || true

# 2. DB uji sisa test_app.py (bukan database aplikasi)
rm -f ujitest.db ujitest.db-wal ujitest.db-shm

# 3. screenshot nyasar di akar (semua screenshot resmi ada di docs/screenshots/)
rm -f ui-nav-dashboard.png

# 4. skrip debug sekali-pakai (nama = /tmp, isinya menunjuk path /tmp)
rm -f alat/telusur_kpi.py alat/ukur_kpi.py alat/ukur_bar.py \
      alat/hitung_total.py alat/total_per_akun.py alat/cek_konsisten.py

# CATATAN: DEPLOY.md SENGAJA TIDAK dihapus. Isinya panduan VPS kampus
# (nginx+gunicorn), sedangkan DEPLOY-CPANEL.md panduan shared hosting
# LiteSpeed. Dua jalur berbeda, dua dokumen berbeda.

echo "=== SESUDAH ==="
du -sh . | cut -f1
echo
echo "sisa isi akar:"
ls -1 | head -40
