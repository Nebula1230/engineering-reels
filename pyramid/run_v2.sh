#!/bin/bash
# Version 2: motion-captured (Mixamo) hauling crews in segments A (hook) and D (wet sand).
# Waits for the v1 chain, re-renders A and D at final quality, reuses the other 7 segments, reassembles.
#   systemd-inhibit --what=sleep:idle ./run_v2.sh      log: out_build/final_v2/run.log
cd "$(dirname "$0")"
while pgrep -f "run_final_build.sh" > /dev/null; do sleep 30; done
B=../tools/blender-4.5.17-linux-x64/blender
O=out_build/final_v2
mkdir -p $O
set -e
echo "$(date +%T) start v2"
for s in B C E F G H I; do ln -sfn ../final/$s $O/$s; done
for s in A D; do
  mkdir -p $O/$s
  $B -b -P blender/build_reel_v2.py -- $s $O/$s --samples ${SAMPLES:-24} --scale 100 --resume > $O/$s.log 2>&1
  echo "$(date +%T) segment $s: $(ls $O/$s/f_*.png | wc -l) frames"
done
python3 post_build.py edit $O out_build/pyramid_build_base_v2.mp4
python3 post_build.py final out_build/pyramid_build_base_v2.mp4 out_build/pyramid_build_instagram_v2.mp4
../wankel/node_modules/ffmpeg-static/ffmpeg -i out_build/pyramid_build_instagram_v2.mp4 2>&1 | grep -E "Duration|Stream"
echo "$(date +%T) ALL DONE v2 out_build/pyramid_build_instagram_v2.mp4"
