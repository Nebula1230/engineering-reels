#!/bin/bash
# Low-res test of the whole 62 s film: render every segment (resumable), make one clip per segment,
# assemble with space-transitions/transitions.py (cuts, dissolves, whip). One Blender at a time (Iris Xe).
#   ./run_test.sh            log: out/anim_test/run_test.log
cd "$(dirname "$0")"
B=../tools/blender-4.5.17-linux-x64/blender
FF=../wankel/node_modules/ffmpeg-static/ffmpeg
T=../.claude/skills/space-transitions/scripts/transitions.py
O=out/anim_test
set -e
for s in A B C1 C2 D1 E F1 F2 G1 G2; do
  mkdir -p $O/$s
  $B -b -P blender/build_anim.py -- $s $O/$s --samples 12 --resume > $O/$s.log 2>&1
  echo "$(date +%T) segment $s: $(ls $O/$s/f_*.png | wc -l) frames"
done
[ "$(ls $O/D2/f_*.png 2>/dev/null | wc -l)" = 105 ] || ../tools/piper-venv/bin/python density_image.py $O/D2 --sequence 39.5,43.0,41.6
mkdir -p $O/clips
for s in A B C1 C2 D1 D2 E F1 F2 G1 G2; do
  $FF -v error -y -framerate 30 -pattern_type glob -i "$O/$s/f_*.png" -vf "scale=540:960,format=yuv420p" \
      -c:v libx264 -crf 18 $O/clips/$s.mp4
done
python3 $T chain $O/pyramid_full62s_test.mp4 \
  $O/clips/A.mp4 cut $O/clips/B.mp4 cut $O/clips/C1.mp4 dissolve $O/clips/C2.mp4 dissolve $O/clips/D1.mp4 \
  dissolve $O/clips/D2.mp4 cut $O/clips/E.mp4 whip $O/clips/F1.mp4 cut $O/clips/F2.mp4 cut $O/clips/G1.mp4 \
  dissolve $O/clips/G2.mp4
$FF -i $O/pyramid_full62s_test.mp4 2>&1 | grep -E "Duration|Video"
echo "$(date +%T) ALL DONE $O/pyramid_full62s_test.mp4"
