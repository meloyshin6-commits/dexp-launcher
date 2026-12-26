#!/bin/bash
# Authoring workflow. The Android product build uses checked-in source sheets.
set -euo pipefail
cd "$(dirname "$0")/.."
dest="${1:?Pass an absolute work directory}"
[[ "$dest" == /* ]] || { echo "Use an absolute directory" >&2; exit 1; }
mkdir -p "$dest"/{source,boot,final} Setup/assets/intro
for name in remote globe wifi account clock display done grid gear sound;do
 res=1080; samples=124; quality=95
 filter="scale=864:864:flags=lanczos"
 case "$name" in
  remote) res=1350; quality=96; samples=185 ;;
  globe) samples=132 ;;
  clock) samples=128 ;;
  account|grid)
   res=1024; samples=88; quality=96
   # Smooth noise in the refractive layers while leaving the alpha contour intact.
   filter="format=gbrap,bilateral=sigmaS=2.5:sigmaR=.135:planes=7,$filter,format=bgra" ;;
  gear) res=920; samples=78 ;;
  sound) res=1050; samples=80 ;;
 esac
 blender -b -t "${THREADS:-8}" --python-exit-code 1 -P studio/render.py -- "$name" \
   --size "$res" --samples "$samples" --source "$dest/source" --out "$dest/final"
 ffmpeg -threads 2 -v error -i "$dest/final/$name.png" -vf "$filter" \
   -c:v libwebp -quality "$quality" -compression_level 6 -y "Setup/assets/intro/$name.webp"
done
# Keep this pass offline. Both textures are bundled with Home.
mkdir -p home/assets/dock
for name in cover mosaic; do
 case "$name" in
  cover) size=1120; samples=96; width=704 ;;
  mosaic) size=512; samples=84; width=192 ;;
 esac
 blender -b -t "${THREADS:-8}" --python-exit-code 1 -P studio/render.py -- "$name" \
   --size "$size" --samples "$samples" --source "$dest/source" --out "$dest/final"
 ffmpeg -threads 2 -v error -i "$dest/final/$name.png" \
   -vf "format=gbrap,bilateral=sigmaS=2.1:sigmaR=.132:planes=7,scale=$width:-1:flags=lanczos,format=bgra" \
   -c:v libwebp -quality 95 -compression_level 5 -y "home/assets/dock/$name.webp"
done
blender -b -t "${THREADS:-5}" --python-exit-code 1 -P studio/render.py -- boot \
 --samples 12 --source "$dest/source" --out "$dest/boot"
bash studio/pack-boot.sh "$dest/boot"
python3 boot/build.py
