#!/bin/bash
# Pack what the GPU machine needs for the pyramid reel into one file (code, textures, crowd library, Mixamo motions).
#   ./make_bundle.sh   → ../out_build/pyramid_gpu_bundle.tar.gz   (unpack it into /teamspace/studios/this_studio/reels)
# What goes in is the "bundle" section of job.json (engine: blender-worldkit/scripts/make_bundle.py).
# The Mixamo FBX files are licensed to you: keep the bundle private (never in a public repo).
# INCLUDE_CC_BY=1 also packs the CC BY Sketchfab models (they need a credit line).
set -e
cd "$(dirname "$0")"
ENGINE="${WORLDKIT_REPO:-$HOME/Documents/blender-worldkit-gpu}"
[ "${INCLUDE_CC_BY:-0}" = "1" ] && export WORLDKIT_BUNDLE_LICENSES=cc0,by
python3 "$ENGINE/scripts/make_bundle.py" job.json
