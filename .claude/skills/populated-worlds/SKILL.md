---
name: populated-worlds
description: Build rich, lived-in Blender worlds headless — crowds of distinct dressed people animated with real motion capture, scattered vegetation/rocks/debris, Poly Haven props, ground and sky — via the tools/worldkit Python package. Use for any reel shot that needs people, life, density or variety (the pyramid reel was rejected for being empty and repetitive).
---

# Populated worlds (tools/worldkit)

> **Toolkit rule:** read the `reel-toolkit` skill first. Every new feature goes into the blender-worldkit engine (or a setting kit) as generic, reusable code; the reel keeps only its content.

Headless (`blender -b --python`) building blocks, all free/open assets, verified on Blender 4.5.17:

| Module | What it gives | Backed by |
|---|---|---|
| `worldkit.people` | random, dressed, rigged humans (`make_person(seed, location, yaw_deg)`) | MPFB 2.0.18 + MakeHuman system assets + skins01 (CC0) |
| `worldkit.mocap` | bake any CMU BVH clip onto an MPFB person (`load_clip`, `apply_clip`, `find_cycle`) | CMU mocap, cgspeed BVH (free) |
| `worldkit.crowd` | many people with clips, random phase/speed, ground snapping (`populate`) | people + mocap |
| `worldkit.scatter` | scatter layers: density, spacing, scale, slope/height masks, keep-out zones, wind, every OpenScatter option via `raw=` | OpenScatter 1.0.6 GN engine (GPL-3) |
| `worldkit.polyhaven` | cached models / HDRIs / PBR materials (`model`, `model_collection(max_polys=)`, `world_hdri`, `material`, `search`, `decimate`) | Poly Haven API (CC0) |
| `worldkit.finish` | CPU render presets, handheld camera, haze/bloom/lens look (`render_preset`, `handheld`, `look`) | Eevee/Cycles, Camera Shakify 0.5.1 (GPL) |
| `tools/post/reelpost.py` | frames → finished mp4: RIFE in-betweens, upscale, grade, grain | rife-ncnn-vulkan, static ffmpeg 7.0.2 |

Example that exercises everything: `tools/worldkit/examples/yard.py` (11-person yard, 3 scatter layers, props; `before`/`after`/`preview` modes).

```python
import sys; sys.path.insert(0, "/home/hkerroum/Documents/engineering-reels/tools")
from worldkit import crowd, polyhaven as ph, scatter
rocks = ph.model_collection(["boulder_01", "namaqualand_boulder_02"], "src_rocks")
scatter.layer("rocks", ground, rocks, density=0.05, min_distance=3, scale=(0.5, 1.4), avoid=path_mesh)
C = {"walk": crowd.Clip("08_01"), "lift": crowd.Clip("26_10", root_motion=False)}
crowd.populate([(x, y, yaw_deg, "walk"), ...], C, frame_end=240, seed=4, ground=ground)
```

## Rules learned the hard way

- **yaw_deg is the heading.** Clips are turned so the performer starts facing the rig's front (-Y); yaw 0 walks to -Y, yaw 90 to +X. Walks run ≈1.4 m/s.
- **Loops use the clip's best cycle** (`find_cycle`), not the whole clip: no pose snap per lap. Non-loop clips hold their last pose.
- **CMU files start with an added T-pose frame**; `load_clip` drops it. Clip samples are pickled in `assets/mocap/cache` (versioned `.v2.pkl`).
- **Clothes:** MakeHuman system outfits are whole `*suit*` sets; `people.default_spec(outfits="casual,work,sport")` forces the full-body slot (MPFB's default leaves ~75% of people in shoes only). Outfits are modern — period shots (antiquity, etc.) need custom garments or BlenderKit/Sketchfab clothing.
- **OpenScatter samples the "Emitter" input**, not "Surface Object"; `scatter.layer` sets both. Source collections can stay hidden (instances still render).
- **Walkers keep their start height**: keep walk paths on gentle ground or make the path flat.
- Each person costs ~5 s to build and a lot of RAM/disk (a saved 11-person .blend ≈ 340 MB). Use `subdiv=False` for mid/background people, subdiv only for heroes near camera.
- **Scatter cost = instances × polygons.** Poly Haven scans are 5k–100k faces; 1,900 scattered stones ≈ 38 M polygons made a 360×640 preview take 22 s/frame (2.4 s without scatter). Always pass `max_polys` to `polyhaven.model_collection` for scattered sources (grass 1200, stones 400, boulders 6000) and `cull_distance` to `scatter.layer` (≈25 m for small stuff): 22 s → 6 s.

## CPU render pipeline (no GPU on this laptop: i5-1345U + Iris Xe)

1. In the scene script: `finish.render_preset(scene, "final")` (720×1280, **every 2nd frame**, Eevee 32 samples, no ray tracing, persistent data; `"preview"` = 360×640/8 samples, `"hero"` = 1080×1920 every frame), `finish.handheld(cam, "INVESTIGATION", 0.45)` (Camera Shakify recorded shake), `finish.look(scene, haze=0.35, bloom=0.3, dispersion=0.012)` (mist-pass haze with the sky kept clean via transparent film + Environment pass, bloom, lens dispersion).
2. Render frames to `OUT/frames/####.png`.
3. `python3 tools/post/reelpost.py OUT/frames OUT/clip.mp4 --step 2 [--audio voice.wav]`: RIFE v4.6 (ncnn-vulkan on the Intel GPU) restores the skipped frames, Lanczos+unsharp to 1080×1920, S-curve grade, 1 px chromatic aberration, vignette, temporal grain, H.264 CRF 17 + faststart.

Measured on `examples/yard.py` (11 people, 3 scatter layers, 2026-11-30): **before** 546 s/frame (1280×720, every frame, untuned) → **after** 25.6 s per rendered frame = **12.8 s per final frame (~40×)**; post 35 s per second of video. A 1-minute reel ≈ 5 h render + 35 min post — one overnight run. RIFE in-betweens hold limb shapes (slight ghosting on fast hands only).

Pitfalls: rife-ncnn-vulkan 20221029 **segfaults on symlinked inputs** (reelpost hard-links/copies). Real-ESRGAN was tested and dropped: x4plus = 3.7 min/frame here, and the fast animevideov3 model smears textures into a painted look. The finish is subtle: it removes the "game" sheen but doesn't save a weak composition — design 9:16 shots with people filling the frame (the yard test camera leaves half the frame empty ground).

## Clip library (assets/mocap/cmu, index in index.txt — 2,500+ clips)

Downloaded: walks 07_01, 08_01, 16_15, 02_01, heavy walk 17_08, bend+lift 26_10, scoop 02_06, sweep 13_23, pull 18_03, conversation pair 18_08 / 19_08 (same scene, two subjects — place facing each other), traffic/point 13_27, sit 13_04, chores mix 15_04. Fetch more: `https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/master/data/<SSS>/<SS_TT>.bvh` (search `index.txt` first; whole repo is 1 GB — never clone it).

## Also installed (GUI use)

- **BlenderKit 3.21.8** add-on (48k+ free models/materials; needs login in the GUI; headless errors about `blenderkitUI` are harmless).
- **OpenScatter** UI panel (N-panel) for hand-tuned layers.
- **BlenderMCP** (tools/blender_mcp_addon.py) for Sketchfab / Hyper3D one-off props.

## Not installed, and why (2026-11-29)

- Infinigen: needs its own Blender + many GB; disk was at 99% then (420 GB free since 2026-11-30 — reconsider).
- Stable Audio Open Small (CPU sound effects): gated on Hugging Face, needs the user's own HF account + token.
- KIRI Scatter: Blender 5.0+ only. Mixaify / Retarget add-on: Blender 5 only.
- CrowdMixer CE: removed from extensions.blender.org (404).
- Mixamo: needs an Adobe login; CMU mocap replaces it (MPFB's `cmu_mb` rig matches its bone names exactly).

Apply with the other reel skills: storyboard first (science-documentary-scenario), art direction (space-art-direction), camera moves (crane-shot, slow-zoom, dolly-rotate), polyhaven-* in GUI sessions.
