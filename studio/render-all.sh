#!/bin/bash
# Authoring workflow. The Android product build uses checked-in source sheets.
set -euo pipefail
cd "$(dirname "$0")/.."
dest="${1:?Pass an absolute work directory}"
[[ "$dest" == /* ]] || { echo "Use an absolute directory" >&2; exit 1; }
mkdir -p "$dest"/{source,boot,final} Setup/assets/intro
for name in remote globe wifi account clock display done grid gear sound;do
 res=1080; samples=124; quality=95
 case "$name" in
  remote) res=1350; quality=96; samples=185 ;;
  globe) samples=132 ;;
  clock) samples=128 ;;
  grid|gear) res=920; samples=78 ;;
  sound) res=1050; samples=80 ;;
 esac
 blender -b -t "${THREADS:-8}" --python-exit-code 1 -P studio/render.py -- "$name" \
   --size "$res" --samples "$samples" --source "$dest/source" --out "$dest/final"
 ffmpeg -threads 2 -v error -i "$dest/final/$name.png" -vf scale=864:864:flags=lanczos \
   -c:v libwebp -quality "$quality" -compression_level 6 -y "Setup/assets/intro/$name.webp"
done
blender -b -t "${THREADS:-5}" --python-exit-code 1 -P studio/render.py -- boot \
 --samples 12 --source "$dest/source" --out "$dest/boot"
bash studio/pack-boot.sh "$dest/boot"
python3 boot/build.py
