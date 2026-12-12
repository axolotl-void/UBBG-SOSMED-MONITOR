#!/bin/bash
# Collector terjadwal — UBBG Sosmed Monitor.
#
# Jadwal produksi (lihat crontab):
#   IG     : 07:00, 14:00, 19:00 tiap hari   (3x)
#   TikTok : 19:00 Senin & Kamis             (2x/minggu)
#   FB     : 19:00 tiap hari                 (1x, gelombang yang sama dgn IG 19:00)
#
# Kenapa dulu dipisah: TikTok 17x lebih mahal per item daripada Instagram.
# Menjalankan keduanya tiap 3 jam menghabiskan kredit $5 dalam 3 hari.
#
# CATATAN BIAYA FB: $0,007/post (dengan filter tanggal) = 23x Instagram.
# 1x sehari untuk 6 akun x 12 post = ~$0,50/hari -> ~$15/bulan. Itu 3x kredit
# FREE (~$5). Klien memilih 1x sehari (bukan 3x) supaya tidak habis 3 hari.
# Kalau kredit tetap kurang: turunkan hasilLimit FB atau pindahkan ke 2x/minggu.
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
  fb)     satu facebook ;;
  # `semua` = SATU putaran penuh semua platform. Dipakai manual.
  # Jadwal harian memanggil `ig` dan `fb` sebagai entri cron TERPISAH
  # (07:00/14:00 IG, 19:00 IG+FB) supaya FB tidak ikut 3x sehari.
  semua)  satu instagram; satu tiktok; satu facebook ;;
  lengkap) satu instagram; satu tiktok; satu facebook ;;
  *)
    echo "pakai: $0 {ig|tiktok|fb|semua|lengkap}" >&2
    exit 2
    ;;
esac
