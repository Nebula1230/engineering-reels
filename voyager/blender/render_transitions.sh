#!/bin/bash
# Re-renders only the frames inside the cut windows (edit.json "cuts") for every shot in the edit,
# after backing up the frames it replaces to out/pre_transitions/shot_<X>/.
set -e
cd "$(dirname "$0")/.."
B=../tools/blender-4.5.17-linux-x64/blender
for X in $(node -e "console.log(JSON.parse(require('fs').readFileSync('blender/edit.json')).shots.map(s=>s[0]).join(' '))"); do
  mkdir -p out/pre_transitions/shot_$X
  for n in $(node -e "const e=JSON.parse(require('fs').readFileSync('blender/edit.json'));const k=e.shots.findIndex(s=>s[0]==='$X');const L=Math.round(e.shots[k][1]*30),w=12,r=[];if(k>0)for(let i=1;i<=w;i++)r.push(i);if(k<e.cuts.length)for(let i=L-w+1;i<=L;i++)r.push(i);console.log(r.join(' '))"); do
    b=$(printf 'f_%04d.png' $n); [ -e out/pre_transitions/shot_$X/$b ] || cp -p out/shot_$X/$b out/pre_transitions/shot_$X/$b
  done
  $B -b --factory-startup -P blender/build_voyager.py -- --shot $X --transitions "$@" 2>&1 | grep -E "^FRAME|Error|Traceback"
done
echo TRANSITIONS DONE
