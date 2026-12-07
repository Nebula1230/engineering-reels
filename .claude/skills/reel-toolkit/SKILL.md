---
name: reel-toolkit
description: The rule and the map for building reels with blender-worldkit: every new development is generic (engine module, setting kit, or thin project glue), never pyramid-only. Use for ANY reel work in engineering-reels or blender-worldkit — starting a video, adding a feature, fixing a shot, post-production — and before writing any new Blender/post code.
---

# Reel toolkit: build it once, reuse it everywhere

The user's rule (2026-12-01): **every development must be generic and reusable for future videos**. A feature made for one reel goes into the engine (or a setting kit) with parameters. The reel keeps only its content: shots, layout, per-shot settings.

- Engine: `~/Documents/blender-worldkit-gpu` (branch `gpu-engine`, public GPL repo → github.com/Nebula1230/blender-worldkit).
- Reels: `~/Documents/engineering-reels/<video>/` (private: Mixamo files, CC BY models).
- The vision (what any video should reach, the studio rubric /10, the roadmap): `~/Documents/blender-worldkit-gpu/docs/VISION.md`. Read it before planning a new video or capability, and score finished videos with its rubric.
- Reference implementation: `engineering-reels/pyramid` (GPU edition: `blender/reel_gpu.py` + `blender/story_gpu.py`).

## 1. Where new code goes (decide before writing)
| The code is about... | It goes in | Example |
|---|---|---|
| a technique any video could use (camera, water, light, crowds, grading, overlay...) | engine module `worldkit/<topic>.py` or `post/` | `worldkit.water.wake()`, `worldkit.hero` |
| a historical period / place / setting | a **kit**: `worldkit/kits/<setting>/` (e.g. `egypt_ok`) | Old Kingdom boat, kilts, cut stone, crew marks |
| this video's content | the project: shot functions, `CONFIG`, layout, `reel.json` | the Giza site layout, the 10 pyramid shots |

Tests to apply:
- **Project name test:** if a function would need the project's name in it, it isn't generic yet. Pass it in as a parameter, a callback or data.
- **Constants:** hard-coded constants (positions, shot ids, colours) become arguments with sensible defaults.
- **Tables:** per-shot tables live in the project's `CONFIG` / `reel.json`, never inside an engine module.
- **Glue files:** project glue like `atmos_hq.py`, `water_hq.py` and `dem_hq.py` stays thin. It holds a table plus calls to the engine.

## 1b. Results as the smallest reusable units (user rule, 2026-12-01)
Everything a video generates, captures or polishes is saved in the asset library (`worldkit.library`, `<engine>/data/library`), **decomposed into the most unitary elements**, then composed by recipes:
- **People:** body, head, hair, each garment, each prop, each motion (one action = one unit), each face performance, rig. `character/<name>` and `crowd_role/<name>` are recipes listing those units.
- **Worlds:** each material, texture, prop, terrain piece, vegetation type, volume preset, sky, light rig and camera move is its own unit. `set/`, `world/` and `shot_template/` are recipes.
- **Post:** sound effects, music layers, overlay components, grades and realism presets are units.

Every unit records its source (prompt, image, capture, procedural code and params), its licence and licence class, its tags and its versions. `lib.add`, `lib.get`, `lib.search` and `lib.resolve`; `python3 -m worldkit.library search ...`. A later video reuses any single unit, or swaps one without regenerating the rest. Never store a result only inside a project folder or a monolithic .blend. Your own videos go through `scripts/capture.py` (`docs/capture.md`).

## 2. Engine conventions (every module)
- **Self-documenting:** the module docstring shows a 3–6 line usage example, and the module gets a section in `docs/modules.md`. Run headless in Blender 4.5.
- **GPU-friendly:** no per-frame CPU work at render time (no unbaked simulations, no modifiers re-tessellating big meshes). Bake once at build time, or use shaders, instances or the compositor. `render.py` runs `gpu.freeze_for_gpu` on `gpu_*` builds.
- **Deterministic:** seeded `random.Random(seed)` only, so scene fingerprints stay stable.
- **Degrades gracefully:** optional pieces (downloads, addons, assets) log "skipped" instead of crashing the build.
- **Licences:** CC0 / public domain by default (`WORLDKIT_ALLOW_LICENSES`). AI-generated 3D is opt-in (`WORLDKIT_ALLOW_AI`) and labelled in `OUT/CREDITS.md`. Never ship Mixamo or keys in the engine repo.
- **Plug-ins over forks:** a costume, a texture loader or a prop list is a callable or data passed in (`kits.egypt_ok.configure(...)`, `agents.load_or_build(costume=...)`).

## 3. The map (what exists; check here before writing anything new)
| Need | Module | Entry points |
|---|---|---|
| **a whole video as one file** | `worldkit.spec`, `worldkit.registry`, `scripts/video.py` | `video.yaml` (meta, assets.use personal/commercial, kits, worlds, heroes, shots, post, render, bundle) → `video.py check / compile / build / bundle / catalogue`; every capability is a registered plug-in (see `docs/catalogue.md`); add one with `@register(name, params, licence, ...)` in a `plugins.py` |
| shot build order | `worldkit.shot` | `run(project, quality, args)`; project has `FPS, SPANS, SHOTS, CONFIG` and hooks `setup, after_shot, camera, after_camera, ground, water, detail, scatter, dust, preset, atmosphere` |
| camera | `worldkit.camera`, `scripts/job.py --look`, `post/stillcheck.py` | `rig`, `key`, `animate`; `path(keys, ease, settle, breathing, streak)`, `follow(subject, screen, deadzone)` (damped), `smooth`, `frame_check` (safe zone, thirds, headroom; logged by `shot.run` over `cfg["frame_window"]`), `check`; `job.py --look` = 10-min GPU art pass, then automatic still checks |
| follow one object | `worldkit.hero`, `worldkit.decal`, `worldkit.track` | `Hero().make/swap/point/finish`; `decal.image(strokes)`, `decal.material(reveal=)`, `decal.on_face`; tracks → `OUT/tracks.json` (overlay ring) |
| sound | `post/sfx.py`, `post/sfxgen.py`, `post/music.py`, `post/reelcut.py` | per-shot `sound.cues` / beds / silences in `reel.json` (CC0 sources, procedural fallback, optional AI foley), voice prosody, sample music layers, ducked mix at −14 LUFS |
| light cards, settings kits | `worldkit.lighting`, `worldkit/kits/{egypt_ok,medieval_cairo}` | `lighting.card(subject, kind=rim|fill|kicker)`; kits register their own plug-ins |
| sky and light | `worldkit.sky` | `apply(scene, mood=...)`: photographed HDRI, sun matched |
| atmosphere | `worldkit.atmosphere`, `worldkit.volumes` | `atmosphere.apply(scene, preset, regions, camera_far)`: aerial perspective, shafts, mist, shimmer |
| ground | `worldkit.terrain` | `Terrain` landforms (quarry, outcrops, wadi, dunes, mounds), `blend_material`, `DEM` (SRTM, any place on Earth) |
| water | `worldkit.water` | `river(...)`, `wake(boat)`, `bank_strip` |
| vegetation | `worldkit.biome` | palms, trees, papyrus, crops, `grove`, `cover` (arid defaults; pass your own kinds) |
| placement | `worldkit.instancing`, `worldkit.camps`, `worldkit.scatter`, `worldkit.fauna`, `worldkit.clutter` | `instancer(_cells)`, `camps.clutter/features`, OpenScatter layers, `fauna.flock`; `clutter.scatter` (themed props drawn at random from a kit, set down where they fit in a room: clear of solids sampled over `frames` (moving things), lights, the lens `lane`, `keep_out`, each other; standing on something level up to `rise` (floor, step, crate, table, `support` filter); `where` free / wall (slides over skirtings) / hang (`at` heights); any surface of an Escher room in its gravity; effects tagged `wk_fx` ignored; a kit entry's `"life"` moves it and reserves what it sweeps) + `interiors.book_pile` |
| designed vessels | `worldkit.vessels`, plug-in `props.vessel` | turned painted ware from a named silhouette or any profile: real wall, swept handles, hand-painted Geometric bands (meander, zigzag, wave, dots, rays, tongues, lattice, checker), glaze wear; project gives presets only |
| signs of life | `worldkit.life` | looping motions for any prop: `rock` (rocking chair on its rockers, a camera panning), `sway` (hung things), `spin`, `bob`, `scurry` (a rat dashing along a wall and back, facing its way); `swarm` (moths/flies round a lamp outside its bounds, blinking fireflies); `steam` (a rising volume wisp); `reach` = room a motion sweeps (clutter keeps it clear) |
| people | `worldkit.agents`, `worldkit.mocap`, `worldkit.people` | library of bodies × roles cached in a .blend, `person(role, ...)`, costume plug-in; CMU clips (filtered 120→fps), `layer/aim/trim`, seamless loops (`find_cycle` + `seamless`, Mixamo `crossfade_loop`, `loop_seam` QA), baked skirt sway; `person(frames=, idle=role)` (no walking in place); `apply_lod` (GPU builds: decimated skins for people small on screen); bump `agents.MOTION_VERSION` when baking changes |
| assets | `worldkit.polyhaven`, `worldkit.assets`, `worldkit.museum`, `worldkit.gen3d` | Poly Haven, Sketchfab (licence filter), CC0 museum photos, TRELLIS image-to-3D on the GPU |
| render | `worldkit.finish`, `worldkit.gpu`, `worldkit.render`, `scripts/job.py`, `scripts/render_scene.sh` | presets `gpu_preview/fast/final/max/guide`, `--jobs auto`, `--every 2`, next shot built while one renders; motion blur in post for gpu_guide/gpu_preview (`camera.motion_blur_mode`), `gpu.static_deform_off` (deformation blur only on deforming geometry), REPORT.md BVH rebuilds per frame |
| **asset stage** (before shots) | `worldkit.modeling`, `scripts/assets.py`, `job.py --assets` | every object listed in the video's `ASSETS` is modeled alone, deepened (normals, smoothing, bevels, wear/cavity, LODs), checked by numbers (`ASSETS.md`), reviewed on a GPU turntable sheet (`cloud.py launch job.json --assets`), approved (`assets.py approve` → `assets.lock.json`), then placed by shots (`modeling.place`) |
| smooth motion | `post/retime.py`, `post/realism.py` | exact RIFE steps (`-n M·N`), synthetic shutter (180°, per-frame curve), realism frames on a uniform grid (30 fps → 15); audit and numbers: `<engine>/docs/MOTION_AUDIT.md` |
| regression | `worldkit.fingerprint` | `WORLDKIT_FINGERPRINT=1` build → `OUT/fingerprint.json`; `python3 -m worldkit.fingerprint OLD NEW` |
| post | `post/reelpost.py`, `post/reelcut.py`, `post/overlay/`, `post/music.py`, `post/pipeline.py` | grade + shot matching + RIFE; timeline, voice (Kokoro), edit, final; overlay components from `reel.json`; synthesised score; one command after the GPU; realism `depth_pose` uses our rigs' exact skeletons (`passes.write_pose` → `depth_rigpose`) |
| shipping | `scripts/make_bundle.py` | the `bundle` section of `job.json` (licence filter, private files) |
| cloud GPU runs | `scripts/cloud.py`, `scripts/cloud_boot.sh`, `docker/` | `cloud.py launch job.json --look` rents a Vast.ai GPU, runs the launched commits in the `worldkit-env` image, streams results to R2, self-destroys; `status`, `fetch` (results import), `--provider docker` to try locally (docs/gpu.md "Cloud runs") |
| interiors (rooms dressed like real places) | `worldkit.interiors`, `worldkit.prims` | `Segment` (ring/straight corridor frame, `place`, `shell`, `air`), `wall_run`, `fill_shelves` + `book_variants`, `gallery`, `coffered_ceiling`, `cornice`, `wall_band`, `practical`, `lift` (out of the shelf, under the ceiling) / `flutter`, `vista` (a lit stand-in beyond a doorway for a room built alone), `panel_wall` (cladding + glowing seams), `cable_run`, `dress` (a table of scanned props), `glow` (a scan's emissive glass, own copy to flicker alone, `match=` plain bulbs by name); `vault` (pointed rib vault), `wall_shafts`, `lancet` (window + tracery), `shaft_light` (sun beam), `floor_strip`, `flame` + `loops.waver`, `hang` (fixture by measured bottom + chain, `sway` as pendulum or on its top), `candle` (flame on `top_of`), `practical(N=)` flicker, `cloud_drift` (sun beams), `review_cameras`, `dust_motes` (lit, periodic, `clear` lens tube), `steps` (quays/tiers), `swing_open` (leaf on measured hinge), `spill` (unseen gated light behind an opening; sceneqa `mirrored_light`; sceneqa `light_buried`: a light inside a solid), `afloat`, `room.air(z0, z1)` slab; `water.pool` + `pool_material` (loop-safe mirror, rings); `lookdev.starfield`, `lookdev.lunar` (self-lit moon), `lookdev.night_clouds`; `weather.rain` (lit streaks, up or down, gated drizzle→downpour, dry `lane`) + `weather.puddles` + `pool_material(rain=)` ripples; `span_cables` (across a room, `clear`); `practical(material="bulb")`; `dress` `parts`; gallery: `pilasters`, `stanchions` (rope barrier), `track_spots` (rail + aimed spots, unseen), `prims.pedestal` (plaque), `lookdev.laylight`, `coffered_ceiling(span=, z=)`, `floor_strip(z=)`, `room.local` / `room.clamp(floors=)`; Escher/breathing rooms: `room.surface_matrix` / `place_on`, `on_surface` (set piece on any surface, turns and locks, lifted off a concave wall), `stair` (flight, landing, strings, balustrade), `doorway` (free-standing, panelled leaf; `beyond` pane + `beyond_light`, `sway` draught) + `lookdev.sky_portal` (a door/window onto a photographed sky, turned with its set) + `polyhaven.hdri`, `clock_hands` (whole turns, backwards), `slotted_deck` (slots, pits, glow, slot lights, `at="corners"` round a column) + `piston_field` (columns sliding in a periodic wave), `prims.column` (fluted, base, capital), `shell(omit=)`; `fracture.voronoi` (scans cut from `fracture.solid`: watertight voxel copy, `erode=` opening keeps the core out of thin parts; pieces wear the scan's skin) + `fracture.burst` (loop, `clear` tubes, `limit`, `whole` swap) + `seam_glow`; sceneqa `moving_at_lens`; `polyhaven` `wet=` band; `lookdev.leather`, `lookdev.stained_glass`; `prims.sweep` / `lathe` / `arch_portal`; scanned furniture with `polyhaven.place` (shared meshes, parts keep pivots) |
| neon, LED, light strips | `worldkit.neon`, `loops.flicker` | `ring` (tube + glow sleeve + channel + mounts), `material` (camera strength + spill), `fit_strength` / `saturation` (AgX-safe colour), `pulse(of_fit=)` (chase + peak flash); fluorescent stutter |
| paper, origami | `worldkit.paper` | printed `material`, `sheet`, `crane` (crease pattern: flat facets, sharp folds; shape keys sheet/flap) + `drive_crane` |
| seamless loops | `worldkit.loops` | `ring_camera`, `ring_follower` (a companion in frame), `window` (a room's peak), `driver`, `loop_noise`, `mark` / `check` |
| settings | `worldkit/kits/egypt_ok` | stone, sledge, boat, props, houses, costume, `marks.crew_mark()` |

## 3b. AI-generated 3D models: an asset source to use
The user wants AI 3D models used both to **improve results** (detail where procedural or scanned assets fall short) and to **generate interesting things** (unique hero objects, artefacts, creatures, machines, set pieces). They are a normal, first-class asset source.

**Pipeline (engine):**
1. `python3 -m worldkit.museum "<object>" --source cleveland|chicago --out photos/` downloads CC0 reference photos of real objects, with a sidecar `.json`. Any own image (photo, concept sketch) works too.
2. `bash scripts/gen3d.sh photos/ models/` turns each image into a textured `model.glb` with open-source **TRELLIS (MIT)** on the GPU machine. Run `scripts/gen3d_setup.sh` once there.
3. `worldkit.gen3d.model(name, height=..., max_polys=...)` imports a model into a scene. It is opt-in per project with `WORLDKIT_ALLOW_AI=1`, and models are read from `$WORLDKIT_GEN3D`.

**When to use it:**
- Hero props seen up close.
- Things that are rare or impossible to find as CC0 models (a specific artefact, a historical tool, an invented machine).
- Variety in crowds of props: several AI variants of a jar or a basket.

**Rules:**
- Prefer CC0 / own images as inputs. Never use copyrighted designs or recognisable branded or real-person likenesses.
- Every AI model is listed under "AI-reconstructed" in `OUT/CREDITS.md`, with its source image. Mention it in the honesty label when it is central to a shot.
- Check it as for any asset: correct era, correct scale (`height=`), polygon budget (`max_polys`), no cartoon look. Decimate and instance it like other props.
- AI imagery or video (2D generation, AI video passes) is a separate decision: ask the user first.
- The Tripo API key exists, but its credits are paid (0 left): use local TRELLIS. Hunyuan3D is excluded (its licence bars the EU).
- Keep it generic: new AI-asset helpers go into `worldkit.gen3d` / `worldkit.museum` (e.g. batch prompts, variant sets, auto-scaling by category), not into a project.

## 4. Starting a new video
1. `python3 ~/Documents/blender-worldkit-gpu/scripts/new_video.py <name> --template reel --shots N --seconds S --dir ~/Documents/engineering-reels`. This creates `SCENARIO.md`, `scene.py` (a `worldkit.shot` project), `job.json` (with a bundle section), `reel.json` and `README.md`.
2. Write `SCENARIO.md` first, with the science-documentary-scenario skill; the user approves it before any shot code.
3. List the video's objects in an `ASSETS` table and run the asset stage (`cloud.py launch job.json --assets`), approve
   the sheet's assets, then place them in the shots (`worldkit.modeling.place`).
4. Fill `scene.py`:
   - one function per shot, returning camera keys
   - the `CONFIG` table per shot
   - kits for the setting
   - a new kit if the setting is new, built generically
5. Follow the art-direction skills (space-art-direction, populated-worlds, real-sky, the camera-move skills).

## 5. Checking work (the laptop never renders and never uses a GPU)
- **Builds only:** headless CPU scene builds through the two-slot runner (at most two Blender processes at once, 7 GB cap each; user-approved 2026-12-01):
  ```
  <engine>/scripts/blender_slot.sh env WORLDKIT_ALLOW_CPU=1 <blender> -b --python-exit-code 1 --python <engine>/worldkit/render.py -- build scene.py <out> gpu_preview --seg A
  ```
- **Numbers first:** object counts, the camera `check()`, the hero `finish()` safe-frame counts, frame-change time.
- **Regressions:** any engine change must leave existing projects' fingerprints identical, or the difference must be explained. The pyramid baseline is in `pyramid/gpu/baseline/<seg>.json`.
- **Visual checks:** the GPU preview the user runs (`job.py --preview`) is the visual check.

## 6. Finishing a change (checklist)
- [ ] Generic: no project names in engine/kit code; new knobs documented.
- [ ] **A bug fix closes the bug class, not the instance** (user rule, 2026-12-02):
  - Fix it in the engine or kit, with defaults right for any video. Never patch it per shot.
  - Add a guard that would have caught it: a `worldkit/sceneqa.py` check (it runs after every build and writes `OUT/sceneqa.json`) or a pytest.
  - Trace bugs seen in frames with `scripts/whois.py`, and review whole runs with `scripts/contact_sheet.py`.
- [ ] `docs/modules.md` (and `docs/pipeline.md` for flow changes) updated.
- [ ] Existing projects still build with identical fingerprints, and `new_video.py --template reel` still builds.
- [ ] Commit to both repos, with no AI co-author trailer, and push. Rebuild the bundle for the user.
