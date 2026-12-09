#!/bin/bash
# Pasang jadwal collector ke crontab macOS.
#
# IG     : 07:00, 14:00, 19:00 setiap hari  (3x)
# TikTok : 19:00 Senin & Kamis              (2x/minggu)
#
# Total per minggu: IG 21x + TikTok 2x. Biaya terukur ~$1,89/minggu,
# masuk kuota gratis $5/bulan.
set -eu

AKAR="/Users/yogiprasetyasadewa/03_Proyek/UBBG-SOSMED-MONITOR"
SKRIP="$AKAR/alat/collect_jadwal.sh"
PY="$(command -v python3)"
TANDA="# UBBG-SOSMED-MONITOR"

[ -x "$SKRIP" ] || { echo "skrip tidak ada/eksekusi: $SKRIP" >&2; exit 1; }

# cadangkan crontab lama
crontab -l 2>/dev/null > /tmp/crontab.backup.$(date +%s) || true

# buang entri lama kita, pertahankan milik orang lain
crontab -l 2>/dev/null | grep -v "$TANDA" > /tmp/cron.tmp || true

cat >> /tmp/cron.tmp <<EOF

# $TANDA — collector IG 3x sehari, TikTok 2x seminggu
0 7,14,19 * * * UBBG_PYTHON=$PY "$SKRIP" ig >> "$AKAR/log/cron.out" 2>&1 $TANDA
0 19 * * 1,4 UBBG_PYTHON=$PY "$SKRIP" tiktok >> "$AKAR/log/cron.out" 2>&1 $TANDA
EOF

crontab /tmp/cron.tmp
rm -f /tmp/cron.tmp
echo "=== CRONTAB TERPASANG ==="
crontab -l | grep -A3 "$TANDA"
