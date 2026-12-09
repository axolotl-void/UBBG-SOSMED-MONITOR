#!/bin/bash
# Collector terjadwal — UBBG Sosmed Monitor.
#
# Jadwal produksi (lihat crontab):
#   IG     : 07:00, 14:00, 19:00 tiap hari
#   TikTok : 19:00 tiap Senin & Kamis  (2x/minggu)
#
# Kenapa dipisah: TikTok 17x lebih mahal per item daripada Instagram.
# Menjalankan keduanya tiap 3 jam menghabiskan kredit $5 dalam 3 hari.
set -u

AKAR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$AKAR" || exit 1

# PYTHON bisa dioverride di crontab (server kampus beda path).
PY="${UBBG_PYTHON:-$(command -v python3)}"
LOG="$AKAR/log/collect.log"
mkdir -p "$AKAR/log"

satu() {
  local platform="$1"
  local mulai
  mulai=$(date '+%Y-%m-%d %H:%M:%S')
  echo "=== $mulai  $platform ===" >> "$LOG"
  if "$PY" collect.py --platform "$platform" >> "$LOG" 2>&1; then
    echo "--- selesai $platform OK ---" >> "$LOG"
  else
    echo "--- GAGAL $platform (exit $?) ---" >> "$LOG"
    return 1
  fi
}

case "${1:-}" in
  ig)     satu instagram ;;
  tiktok) satu tiktok ;;
  semua)  satu instagram; satu tiktok ;;
  *)
    echo "pakai: $0 {ig|tiktok|semua}" >&2
    exit 2
    ;;
esac
