#!/bin/bash
# Jalankan semua uji, catat ringkasannya. Dipakai untuk audit menyeluruh.
cd "$(dirname "$0")/.." || exit 1
GAGAL=0
for t in test_app.py alat/audit_halaman.py alat/uji_tampilan.py \
         alat/uji_navbar.py alat/uji_baca.py alat/uji_total.py \
         alat/uji_notif.py alat/uji_pengaturan.py alat/uji_wal.py \
         alat/uji_deploy.py alat/uji_bobot.py alat/uji_ketahanan.py \
         alat/uji_db_kosong.py alat/uji_interaksi.py \
         alat/uji_crud.py; do
  [ -f "$t" ] || { printf "%-24s (tidak ada)\n" "$(basename $t)"; continue; }
  out=$(timeout 240 python3 "$t" 2>&1)
  kode=$?
  fail=$(printf '%s' "$out" | grep -cE '^\s*FAIL|GAGAL|=== [1-9][0-9]* temuan')
  printf "%-24s exit=%-2s fail=%-3s %s\n" "$(basename $t)" "$kode" "$fail" \
    "$(printf '%s' "$out" | grep -oE 'SEMUA PASS|SEMUA BERSIH|[0-9]+ temuan|LULUS|ADA YANG GAGAL' | tail -1)"
  [ "$kode" -ne 0 ] && GAGAL=$((GAGAL+1))
  [ "$fail" -ne 0 ] && GAGAL=$((GAGAL+1))
done
echo "---"
echo "bermasalah: $GAGAL"
