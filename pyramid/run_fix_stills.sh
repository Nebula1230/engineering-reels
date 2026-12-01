#!/bin/bash
# Low-res verification stills of the bug fixes (2026-11-30), one Blender run per segment.
cd "$(dirname "$0")"
B=../tools/blender-4.5.17-linux-x64/blender
O=out_build/test_fix
declare -A FR=([A]=30,66,90,105,165,240 [B]=300,420 [C]=510,570,640,655 [D]=675,720,870 [E]=1000,1060 [F]=1095,1125,1170,1260,1320 [G]=1380,1420,1445 [H]=1450,1530,1620 [I]=1680,1800)
for s in ${SEGS:-A B C D E F G H I}; do
  mkdir -p $O/$s
  $B -b -P blender/build_reel_v2.py -- $s $O/$s --samples 8 --scale 40 --only ${FR[$s]} > $O/$s.log 2>&1
  echo "$(date +%T) $s: $(ls $O/$s/f_*.png 2>/dev/null | wc -l) stills $(grep -c Traceback $O/$s.log) tracebacks"
done
echo STILLS DONE
