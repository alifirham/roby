#!/bin/bash
# Muat turun tick XAUUSD (Dukascopy, dari repo GitHub Touhid-HZ) dan tukar ke M1.
# Guna: ./fetch_data.sh 2023 2024 2025 2026     (perlu git + python3 + pandas)
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
D=${XAU_DATA:-$HERE/data}
mkdir -p "$D/m1" "$D/raw"
for Y in "$@"; do
  R="$D/raw/t$Y"
  [ -d "$R" ] || git clone -q --depth 1 --filter=blob:none --no-checkout "https://github.com/Touhid-HZ/xauusd-tick-data-$Y.git" "$R"
  for f in $(git -C "$R" ls-tree -r HEAD --name-only | grep 'tick/.*csv.gz'); do
    out="$D/m1/$(basename "$f" .csv.gz).csv"
    [ -s "$out" ] && continue
    git -C "$R" -c gc.auto=0 checkout HEAD -- "$f" && python3 -I "$HERE/ticks_to_m1.py" "$R/$f" "$out" && rm -f "$R/$f"
    echo "siap $out"
  done
done
