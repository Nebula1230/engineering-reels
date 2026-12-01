#!/bin/bash
cd "$(dirname "$0")"
B=../tools/blender-4.5.17-linux-x64/blender
O=out_build/test_fix2
declare -A FR=([A]=75,90,105,165 [B]=300 [E]=1000 [G]=1420,1445 [H]=1450,1620 [I]=1680)
for s in B E G H I A; do
  mkdir -p $O/$s
  $B -b -P blender/build_reel_v2.py -- $s $O/$s --samples 8 --scale 40 --only ${FR[$s]} > $O/$s.log 2>&1
  echo "$(date +%T) $s: $(ls $O/$s/f_*.png 2>/dev/null | wc -l) stills $(grep -c Traceback $O/$s.log) tracebacks"
done
echo STILLS DONE
