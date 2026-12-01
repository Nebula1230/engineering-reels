#!/bin/bash
# Full render + post for the time-machine reel. Max 2 Blender processes at once. Safe to re-run (resumes).
#   ./run_all.sh            (log: out/logs/run_all.log)
cd "$(dirname "$0")"
B=../tools/blender-4.5.17-linux-x64/blender
mkdir -p out/logs
render() {   # shot samples
  $B -b --factory-startup -P blender/tm_engine.py -- --shot "$1" --render --resume --samples "$2" >> "out/logs/render_$1.log" 2>&1
  echo "$(date +%T) shot $1 done ($(ls out/shots/$1 | wc -l) frames)"
}
# two balanced queues (~1940 frames each); solid shots get more samples than self-luminous ones
q1() { render sun 16; render voyager 24; render neighbourhood 16; render andromeda 16; render cmb 16; render ridge 24; render ending 24; }
q2() { while pgrep -f build_voyager.py > /dev/null; do sleep 30; done   # another Blender job is running: keep max 2
       render moon 24; render jupiter 24; render proxima 16; render betelgeuse 16; render galaxy 16; render deepfield 16; }
echo "$(date +%T) start"
q1 & q2 & wait
echo "$(date +%T) renders finished"
python3 post.py edit && node overlay.mjs && python3 post.py final && echo "$(date +%T) DONE out/timemachine_reel_voice.mp4"
