#!/bin/bash
# Final Instagram/TikTok render of "How do you build THIS with copper tools?" (SCENARIO_build.md).
# Renders the 9 segments at 1080x1920 (resumable), joins them (whip/cuts/flash/wipe), adds the text layer,
# voice and music. Run under systemd-inhibit so the laptop doesn't sleep.
#   systemd-inhibit --what=sleep:idle --why="reel render" ./run_final_build.sh
#   log: out_build/final/run.log      result: out_build/pyramid_build_instagram.mp4
cd "$(dirname "$0")"
B=../tools/blender-4.5.17-linux-x64/blender
O=out_build/final
SAMPLES=${SAMPLES:-24}
mkdir -p $O
set -e
for s in A B C D E F G H I; do
  mkdir -p $O/$s
  $B -b -P blender/build_reel.py -- $s $O/$s --samples $SAMPLES --scale 100 --resume > $O/$s.log 2>&1
  echo "$(date +%T) segment $s: $(ls $O/$s/f_*.png | wc -l) frames"
done
python3 post_build.py edit $O out_build/pyramid_build_base.mp4
[ "$(ls out_build/overlay/o_*.png 2>/dev/null | wc -l)" -ge 1860 ] || node overlay_build.mjs
[ -f out_build/music_pad.wav ] || ../tools/piper-venv/bin/python music_build.py
python3 post_build.py final out_build/pyramid_build_base.mp4 out_build/pyramid_build_instagram.mp4
../wankel/node_modules/ffmpeg-static/ffmpeg -i out_build/pyramid_build_instagram.mp4 2>&1 | grep -E "Duration|Stream"
echo "$(date +%T) ALL DONE out_build/pyramid_build_instagram.mp4"
