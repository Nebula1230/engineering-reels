#!/bin/bash
# Pack what the GPU machine needs for the pyramid reel into one file (code, textures, Mixamo motions).
#   ./make_bundle.sh   → ../out_build/pyramid_gpu_bundle.tar.gz   (unpack it into /teamspace/studios/this_studio/reels)
# The Mixamo FBX files are licensed to you: keep the bundle private (never in a public repo).
set -e
cd "$(dirname "$0")/../.."                       # engineering-reels
STAGE=$(mktemp -d)
mkdir -p "$STAGE/pyramid/blender" "$STAGE/pyramid/gpu" "$STAGE/pyramid/assets/mixamo" "$STAGE/pyramid/assets/cmu"
cp pyramid/blender/{build_reel_v2,build_still,kit,people,mixamo,reel_gpu,agents,world_hq,detail_hq}.py "$STAGE/pyramid/blender/"
cp assets/mocap/cmu/*.bvh "$STAGE/pyramid/assets/cmu/"
cp pyramid/geometry.py "$STAGE/pyramid/"
cp pyramid/gpu/{job.json,README.md} "$STAGE/pyramid/gpu/"
cp -r pyramid/assets/polyhaven "$STAGE/pyramid/assets/"
cp assets/external/mixamo/*.fbx "$STAGE/pyramid/assets/mixamo/"
OUT=pyramid/out_build/pyramid_gpu_bundle.tar.gz
tar -czf "$OUT" -C "$STAGE" pyramid
rm -rf "$STAGE"
echo "$OUT: $(du -h "$OUT" | cut -f1)"
