#!/bin/bash
# Version 3 (2026-11-30): all 9 segments re-rendered with the bug fixes (Nile z-fighting, hook crane + procession,
# fields patchwork, no route bar / dust smudge / black nights, horizon, white casing, Khafre fill), new text layer.
#   systemd-inhibit --what=sleep:idle ./run_v3.sh      log: out_build/final_v3/run.log
cd "$(dirname "$0")"
B=../tools/blender-4.5.17-linux-x64/blender
O=out_build/final_v3
mkdir -p $O
set -e
echo "$(date +%T) start v3"
for s in B C E F G H I D A; do
  mkdir -p $O/$s
  $B -b -P blender/build_reel_v2.py -- $s $O/$s --samples ${SAMPLES:-24} --scale 100 --resume > $O/$s.log 2>&1
  echo "$(date +%T) segment $s: $(ls $O/$s/f_*.png | wc -l) frames"
done
rm -rf out_build/overlay && node overlay_build.mjs
python3 post_build.py edit $O out_build/pyramid_build_base_v3.mp4
python3 post_build.py final out_build/pyramid_build_base_v3.mp4 out_build/pyramid_build_instagram_v3.mp4
../wankel/node_modules/ffmpeg-static/ffmpeg -i out_build/pyramid_build_instagram_v3.mp4 2>&1 | grep -E "Duration|Stream"
echo "$(date +%T) ALL DONE v3 out_build/pyramid_build_instagram_v3.mp4"
