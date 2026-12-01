#!/bin/bash
# Instagram/TikTok version: full 1080x1920 render of every segment (resumable), edit with space-transitions,
# then text layer + voice + ducked music (post.py final). One Blender at a time (Iris Xe): waits for run_test.sh.
#   ./run_final.sh        log: out/final/run_final.log      result: out/pyramid_instagram.mp4
# Keep the laptop plugged in with suspend disabled (space-reel-pipeline: a sleep stalls the render).
cd "$(dirname "$0")"
B=../tools/blender-4.5.17-linux-x64/blender
FF=../wankel/node_modules/ffmpeg-static/ffmpeg
T=../.claude/skills/space-transitions/scripts/transitions.py
O=out/final
SAMPLES=${SAMPLES:-32}
mkdir -p $O
while pgrep -f run_test.sh > /dev/null; do sleep 30; done            # the preview first (it shares the GPU)
echo "$(date +%T) start final render (samples $SAMPLES)"
set -e
for s in A B C1 C2 D1 E F1 F2 G1 G2; do
  mkdir -p $O/$s
  $B -b -P blender/build_anim.py -- $s $O/$s --samples $SAMPLES --scale 100 --resume > $O/$s.log 2>&1
  echo "$(date +%T) segment $s: $(ls $O/$s/f_*.png | wc -l) frames"
done
[ "$(ls $O/D2/f_*.png 2>/dev/null | wc -l)" = 105 ] || ../tools/piper-venv/bin/python density_image.py $O/D2 --sequence 39.5,43.0,41.6
mkdir -p $O/clips
for s in A B C1 C2 D1 D2 E F1 F2 G1 G2; do
  $FF -v error -y -framerate 30 -pattern_type glob -i "$O/$s/f_*.png" -vf "format=yuv420p" -c:v libx264 -crf 14 $O/clips/$s.mp4
done
python3 $T chain $O/pyramid_base.mp4 \
  $O/clips/A.mp4 cut $O/clips/B.mp4 cut $O/clips/C1.mp4 dissolve $O/clips/C2.mp4 dissolve $O/clips/D1.mp4 \
  dissolve $O/clips/D2.mp4 cut $O/clips/E.mp4 whip $O/clips/F1.mp4 cut $O/clips/F2.mp4 cut $O/clips/G1.mp4 \
  dissolve $O/clips/G2.mp4
[ "$(ls out/overlay/o_*.png 2>/dev/null | wc -l)" -ge 1860 ] || node overlay.mjs
python3 post.py final $O/pyramid_base.mp4 out/pyramid_instagram.mp4
$FF -i out/pyramid_instagram.mp4 2>&1 | grep -E "Duration|Stream"
echo "$(date +%T) ALL DONE out/pyramid_instagram.mp4"
