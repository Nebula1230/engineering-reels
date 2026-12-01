#!/bin/sh
# Colour grade of the raw Eevee render (no render budget left): per-channel curves.
# Lifts the orange mid-tones to a saturated orange, pushes dark lanes to deep red, crushes the brown haze to near-black.
FF=~/Documents/engineering-reels/wankel/node_modules/ffmpeg-static/ffmpeg
cd "$(dirname "$0")"
$FF -y -loglevel error -i cover_raw_render.png -vf "format=gbrp,curves=r='0/0 0.21/0.11 0.45/0.62 0.59/0.82 0.76/0.96 1/1':g='0/0 0.12/0.045 0.35/0.36 0.5/0.57 0.88/0.92 1/1':b='0/0 0.06/0.018 0.12/0.07 0.24/0.19 1/1',format=rgb24" -frames:v 1 cover.png
