#!/bin/bash
# Second render chain for v3, from the other end (A, D, I) in parallel with run_v3.sh (resume makes them meet safely).
cd "$(dirname "$0")"
B=../tools/blender-4.5.17-linux-x64/blender
O=out_build/final_v3
for s in A D I; do
  mkdir -p $O/$s
  $B -b -P blender/build_reel_v2.py -- $s $O/$s --samples 12 --scale 100 --resume > $O/${s}_b.log 2>&1
  echo "$(date +%T) chain b segment $s: $(ls $O/$s/f_*.png | wc -l) frames"
done
