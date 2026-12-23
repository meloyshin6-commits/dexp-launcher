#!/bin/bash
# Rendered source sheets, not runtime assets. Keep edges on pixel boundaries.
set -euo pipefail
out="$(cd "$(dirname "$0")/.." && pwd)/boot/frames"
mkdir -p "$out"
cd "${1:?Pass Blender boot output folder}"
for ((s=0;s<10;s++));do
 files=()
 for ((j=1;j<=6;j++));do files+=("$(printf 'frame-%04d.png' $((6*s+j)))");done
 magick montage "${files[@]}" -tile 2x3 -background black -geometry +0+0 -strip -quality 97 "$out/$s.webp"
done
frames=()
for ((i=61;i<=108;i++));do frames+=("$(printf 'frame-%04d.png' "$i")");done
magick montage "${frames[@]}" -tile 6x8 -background black -geometry +0+0 -strip -quality 99 "$out/lights.webp"
