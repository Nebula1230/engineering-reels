#!/bin/bash
# Pack what the GPU machine needs for the pyramid reel into one file (code, textures, Mixamo motions).
#   ./make_bundle.sh   → ../out_build/pyramid_gpu_bundle.tar.gz   (unpack it into /teamspace/studios/this_studio/reels)
# The Mixamo FBX files are licensed to you: keep the bundle private (never in a public repo).
# The engine (blender-worldkit, branch gpu-engine) downloads its own Poly Haven skies/textures on the GPU machine.
set -e
cd "$(dirname "$0")/../.."                       # engineering-reels
STAGE=$(mktemp -d)
mkdir -p "$STAGE/pyramid/blender" "$STAGE/pyramid/gpu" "$STAGE/pyramid/assets/mixamo" "$STAGE/pyramid/assets/cmu"
cp pyramid/blender/{build_reel_v2,build_still,kit,people,mixamo,reel_gpu,agents,world_hq,detail_hq,story_gpu,atmos_hq,dem_hq}.py "$STAGE/pyramid/blender/"
for f in water_hq; do [ -f "pyramid/blender/$f.py" ] && cp "pyramid/blender/$f.py" "$STAGE/pyramid/blender/"; done
cp assets/mocap/cmu/*.bvh "$STAGE/pyramid/assets/cmu/"
cp pyramid/geometry.py "$STAGE/pyramid/"
cp pyramid/gpu/{job.json,README.md} "$STAGE/pyramid/gpu/"
mkdir -p "$STAGE/pyramid/gpu/cache"                            # the baked crowd library (saves ~6 min and the MPFB skins on the GPU box)
cp pyramid/gpu/cache/agents_v5.blend "$STAGE/pyramid/gpu/cache/"
cp -r pyramid/assets/polyhaven "$STAGE/pyramid/assets/"
cp -r pyramid/assets/dem "$STAGE/pyramid/assets/"                # real elevation (NASA SRTM, public domain), cleaned cache
cp -r pyramid/assets/gen3d_photos "$STAGE/pyramid/assets/"         # CC0 museum photos -> scripts/gen3d.sh -> assets/gen3d
mkdir -p "$STAGE/pyramid/assets/sketchfab"                     # human-made models: CC0 only, unless INCLUDE_CC_BY=1
for d in pyramid/assets/sketchfab/*/; do
  lic=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['license'])" "$d/info.json" 2>/dev/null || echo "?")
  if [ "$lic" = "cc0" ] || { [ "$lic" = "by" ] && [ "${INCLUDE_CC_BY:-0}" = "1" ]; }; then cp -r "$d" "$STAGE/pyramid/assets/sketchfab/"; fi
done
cp assets/external/mixamo/*.fbx "$STAGE/pyramid/assets/mixamo/"
OUT=pyramid/out_build/pyramid_gpu_bundle.tar.gz
tar -czf "$OUT" -C "$STAGE" pyramid
rm -rf "$STAGE"
echo "$OUT: $(du -h "$OUT" | cut -f1)"
