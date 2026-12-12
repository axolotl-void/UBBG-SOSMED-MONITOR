#!/bin/bash
# Pasang jadwal collector ke crontab macOS.
#
# IG     : 07:00, 14:00, 19:00 setiap hari  (3x)
# TikTok : 19:00 Senin & Kamis              (2x/minggu)
# FB     : 19:00 setiap hari                (1x, menumpang gelombang IG 19:00)
#
# FB sengaja 1x, bukan 3x: $0,007/post = 23x Instagram. 3x sehari untuk
# 6 akun x 12 post = ~$45/bulan, kredit FREE habis ~3 hari.
# 1x sehari = ~$15/bulan.
#
# Total per minggu (IG+TT saja): ~$1,89. Dengan FB 1x/hari: +~$3,50.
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

# $TANDA — collector IG 3x sehari, TikTok 2x seminggu, FB 1x sehari
0 7,14,19 * * * UBBG_PYTHON=$PY "$SKRIP" ig >> "$AKAR/log/cron.out" 2>&1 $TANDA
0 19 * * 1,4 UBBG_PYTHON=$PY "$SKRIP" tiktok >> "$AKAR/log/cron.out" 2>&1 $TANDA
0 19 * * * UBBG_PYTHON=$PY "$SKRIP" fb >> "$AKAR/log/cron.out" 2>&1 $TANDA
EOF

crontab /tmp/cron.tmp
rm -f /tmp/cron.tmp
echo "=== CRONTAB TERPASANG ==="
crontab -l | grep -A3 "$TANDA"
