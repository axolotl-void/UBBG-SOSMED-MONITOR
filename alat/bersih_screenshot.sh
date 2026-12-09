#!/bin/bash
# Hapus screenshot yang tidak dirujuk README.md.
# Banyak di antaranya iterasi desain lama (login-desktop.png punya 11 versi di
# riwayat) yang hanya menambah 25 MB tanpa dipakai dokumentasi.
set -e
cd "$(dirname "$0")/.." || exit 1

DIRUJUK=$(grep -oE "docs/screenshots/[A-Za-z0-9._-]+\.png" README.md | sort -u)

dihapus=0
for f in docs/screenshots/*.png; do
  [ -f "$f" ] || continue
  if printf '%s\n' "$DIRUJUK" | grep -qxF "$f"; then
    continue
  fi
  git rm -q --cached "$f" 2>/dev/null || true
  rm -f "$f"
  dihapus=$((dihapus+1))
done

echo "screenshot dihapus: $dihapus"
echo "tersisa:"
ls -1 docs/screenshots | sed 's/^/  /'
echo
echo "ukuran docs/: $(du -sh docs | cut -f1)"
