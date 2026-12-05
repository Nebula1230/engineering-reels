# Surreal Loop Room: production package

70 s, 24 fps (frames 0–1679, frame 1680 ≡ frame 0), 1080×1920, **Cycles on a rented RTX 4090** through blender-worldkit
(the brief said Eevee; we chose Cycles: same look, our GPU pipeline, loop and smoothness guards). Every 2nd frame is
rendered and RIFE fills the in-betweens across the seam (`post/retime.py retime_loop`).

**Order of work:** 3D design first. Every zone and hero prop goes through the asset modeling stage (built alone, deepened,
checked, reviewed on a GPU turntable/interior sheet) and is approved before the 70 s render.

> ⚠ **Loop fix to the brief:** "frame 1 = frame 1680" would show the same picture twice at every replay (a hitch).
> Here frame 1680 (not rendered) equals frame 0: frames 0..1679 are rendered and the camera's 360° completes one frame
> after the last. `worldkit.loops.check` proves it on every build (sceneqa `loop_break`).

## 1. Shot list
Ring radius 15.3 m (96 m of corridor, 12 m per zone), camera at 1.6 m, 24 mm lens, 1.37 m/s (walking pace). Zone *k* is
centred on frame 210·k, so the reel opens **inside** zone 1 at the peak of its transformation (the hook) and every
zone peaks as the camera passes its centre.

| Time | Frames | Zone | Visual action | Camera move | Blender technique |
|---|---|---|---|---|---|
| 0.0–4.4 s, 65.6–70 s | 1575–1679, 0–104 | 01 Floating Library | Shelves on both walls; hundreds of books lift off, turn and hang in the air at the peak, then settle | Ring dolly, 45°/8.75 s | Geometry Nodes: Instance on Points (book units), offset by `activation × random height`; activation driver |
| 4.4–13.1 s | 105–314 | 02 Upward Rain | Rain falls **up** from puddles on a glass floor; drops part around the lens | same | GN points, height = fract(seed + 6·phase) (6 laps per loop, periodic), stretched drop instances |
| 13.1–21.9 s | 315–524 | 03 Moon Pool | The floor is still water; a huge moon floats in the room; a lone door frame stands in the water | same | Water shader with `loops.loop_noise` bump (the Ocean modifier never loops: replaced) |
| 21.9–30.6 s | 525–734 | 04 Shatter Hall | A marble head breaks into ~60 pieces that drift apart as you pass, then fly back whole | same | Voronoi fracture by bisect planes (Cell Fracture is an extension: our own, baked once), pieces driven by activation |
| 30.6–39.4 s | 735–944 | 05 Pillar Tide | Floor and ceiling pillars rise and fall in a travelling wave | same | GN grid, scale Z = 0.5 + 0.5·sin(k·d − 4·phase) |
| 39.4–48.1 s | 945–1154 | 06 Escher Stairs | Staircases run up the walls and across the ceiling; flights rotate into place as you pass | same | Stair-flight units, rotation = (1 − activation)·angle |
| 48.1–56.9 s | 1155–1364 | 07 Neon Halo Tunnel | You pass through 9 neon rings pulsing in sequence; mirror walls multiply them | same | Emission strength driver cos(p·8 − i); glossy walls (roughness 0.05) |
| 56.9–65.6 s | 1365–1574 | 08 Dust Cathedral | Tall slit windows, light shafts, slow dust; the corridor turns back toward the library | same | Emission light shafts (no volume pass) + GN dust with loop noise drift |

## 2. Blender scene setup
- **Corridor:** 8 segment shells (floor, ceiling, inner and outer wall) as 45° arcs, each with its own material set;
  a stone **portal arch** at every boundary hides the seams. Width 4.4 m, height 5.5 m. (`loop_room.corridor_segment`,
  `loop_room.portal_arch` plug-ins.)
- **Camera rig** (`worldkit.loops.ring_camera`): an empty at the origin turns 0→360° from frame 0 to 1680 (LINEAR keys
  + Cycles modifier, Repeat with Offset); the camera and a look-ahead target 12° further on are its children; Track To
  (−Z, up Y).
- **Activation** of zone *k* (centre angle c = k·45°): `max(0, (cos(p − c) − cos(w)) / (1 − cos(w)))**2`, w = 30°,
  p = loop phase. One plain driver expression per animated value (`worldkit.loops.driver`): runs without Python,
  periodic by construction.
- **Per zone:**
  - 01: Geometry Nodes on a points mesh (one point per book slot): Instance on Points (book collection, Pick Instance
    by random index), Set Position offset Z = Activation × Random(0.3–2.2 m), Rotate Instances by Activation ×
    Random Euler. Modifier input "Activation" carries the driver.
  - 02: GN points in the zone volume, Set Position Z = fract(seed + 6·t)·5.5 m (t = Scene Time / 1680), instance a
    drop (UV sphere scaled 0.02×0.02×0.12), Delete Geometry within 0.4 m of the camera path.
  - 03: water plane: Principled (Transmission 1, Roughness 0.02, IOR 1.33), Bump from `wk_loop_noise_1680`
    (Scale 6, Strength 0.05); moon: emission disc 4 m, strength 6; door frame unit.
  - 04: sculpture unit fractured once (`fracture(ob, 60)`), each piece keeps its rest matrix; driver offset along its
    centroid direction × 1.6 m × activation, rotation × activation.
  - 05: GN Grid (14×5) on floor and ceiling, Instance pillar unit, Scale Instances Z from the wave formula.
  - 06: stair-flight units on both walls and the ceiling, rotation driver (1 − activation)·70°.
  - 07: 9 neon-ring units (torus, emission), one driver each; wall material glossy.
  - 08: sandstone walls, slit windows; beams = emission boxes (strength 3, alpha falloff); dust = GN points drifting
    with loop noise.

**Heavy for Cycles, cheaper alternatives:** volumetric god rays → emission beams; Ocean modifier → loop-noise bump;
rigid-body Cell Fracture → baked fracture + drivers (no simulation at render time).

## 3. Materials and lighting
| Element | Shader | Values |
|---|---|---|
| Corridor walls | Poly Haven `white_rough_plaster`, box-projected 2 m | Roughness +0.1 |
| Library floor / shelves | `brown_planks_03` 1.6 m / `rough_wood` 1 m | – |
| Books | Principled, base colour per instance from a 6-colour cloth palette | Roughness 0.6, Sheen 0.3 |
| Moon pool water | Principled Transmission 1, IOR 1.33, Roughness 0.02 + loop-noise bump 0.05 | – |
| Marble head | procedural marble (Wave + Noise), SSS 0.1 | Roughness 0.25 |
| Pillars, stairs | `granite_wall` 1.2 m / `white_sandstone_blocks_02` 2 m | – |
| Neon rings | Emission strength 25, colours #FF3CAC → #2B86C5 along the tunnel | – |
| Cathedral | `large_sandstone_blocks` 2.5 m, beams Emission 3 warm (#FFD9A0) | – |
| Lights | per zone: 2 area strips along the ceiling edges (mood colour), world 0.05 dark blue | – |

Cycles: `gpu_final` preset (OptiX, 128 spp cap, adaptive 0.02, OIDN), Filmic/AgX "Medium High Contrast". Bloom/halation
and grain in post (`reel.json` finish: halation 0.12, bloom 0.2, grain 4). Motion blur: Cycles 180° (final).

## 4. Loop engineering
1. Range: frames 0–1679 rendered; frame 1680 ≡ 0 (`worldkit.loops.mark(scene, 1680, start=0)`).
2. Camera: rig `rotation_euler.z` keys 0 @0, 2π @1680, LINEAR, Cycles modifier Repeat with Offset. Driver equivalent:
   `rotation_euler[2] = 2*pi*frame/1680`.
3. Every animated value is periodic in 1680: drivers only of `p = 2*pi*frame/1680` (sin/cos), GN time through
   `fract(seed + n·t)` with integer n, noise through `loops.loop_noise(1680)`.
4. No simulation, no Ocean modifier, no particle system with a seed per frame.
5. Proof: `loops.check(scene)` compares every object/instance transform, generated mesh samples, the camera and every
   animated material/world/light value at frame 0 and 1680 (sceneqa `loop_break`); post: `retime_loop` wraps RIFE
   in-betweens and the shutter across the seam; the final encode is checked by comparing frame 1679→0 motion with any
   other pair.

## 5. Python script
`base_scene.py` (standalone, any Blender 4.2+): ring camera rig, 8 empty zone markers, camera path, render settings.
The full build is `scene.py` on blender-worldkit.

## 6. Voiceover (54 words, calm, close mic)
| Time | Zone | Line |
|---|---|---|
| 0.4 s | 01 | "You've been here before." |
| 5.5 s | 02 | "Then the rain changed its mind." |
| 14 s | 03 | "The floor learned to hold the moon." |
| 23 s | 04 | "Stone remembered being sand." |
| 31.5 s | 05 | "The room took a breath." |
| 40.5 s | 06 | "Every way was up." |
| 49 s | 07 | "The light kept count." |
| 58 s | 08 | "And the dust led you… back." |

## 7. Sound design
| Zone | SFX | Search terms (Freesound / Pixabay) |
|---|---|---|
| Bed (all) | low drone, room tone, soft reverb tail | "dark ambient drone", "room tone large hall" |
| 01 | paper flutter, book thuds reversed | "book pages flutter", "book drop", "paper whoosh" |
| 02 | rain reversed, drip | "rain reverse", "water drip echo" |
| 03 | still water lap, deep hum | "lake lapping", "sub hum" |
| 04 | marble crack, debris reversed | "stone crack", "rock debris", "glass shatter reverse" |
| 05 | stone grind, slow pulses | "stone sliding", "heartbeat low" |
| 06 | wood creak, gears | "wood creak", "clockwork mechanism" |
| 07 | neon buzz, synth swells | "neon buzz", "fluorescent hum", "synth riser" |
| 08 | choir pad, wind through slits | "choir pad ambient", "wind howl stone" |
Mix: −14 LUFS, voice ducks the bed 6 dB; the last 0.5 s crossfades into the first 0.5 s (audio loops too).

## 8. Platform variants
| | Instagram Reels | TikTok |
|---|---|---|
| Hook frame | frame 0 (books mid-air) as cover | same, plus on-screen "wait for the loop" at 0.3 s |
| Text style | minimal serif, zone number + name, small, inside 250 px margins | bolder sans, bigger, same margins |
| Audio mix | music forward, voice −2 dB | voice forward (sound-on audience), music −3 dB |
| Caption | poetic, one line + question | hook line + "watch it twice" |
| CTA | "Save it for your next loop" | "Which room would you stay in?" |
| Hashtags | 5–8, art/3D | 3–5, broad + niche |

## 9. Captions and hashtags
**Instagram:** "Eight rooms, one corridor, no exit. Which one would you stay in? 🌀 Made in Blender, rendered frame by frame. #blender3d #surrealart #3danimation #perfectloop #cgi #digitalart #b3d #satisfying"

**TikTok:** "This corridor never ends (watch it twice) 🌀 #blender #3dart #loop #surreal #fyp"

## 10. Pre-flight checklist
- [ ] `loops.check` = [] and sceneqa has no `loop_break` (frame 1680 ≡ 0)
- [ ] Every zone and hero prop approved in `assets.lock.json` (asset sheet reviewed)
- [ ] Frames 0–1679 only; job renders every 2nd frame; `retime_loop` used in post
- [ ] Motion: no driver that uses `frame` outside the phase `p`; no simulation, no Ocean modifier
- [ ] Probe run: s/frame and $ estimate under the $2 budget before the final
- [ ] Text inside 250 px top/bottom margins at 1080×1920 (overlay safe zones)
- [ ] Voice 54 words, lines inside their zones; audio tail crossfades into the head
- [ ] Final encode: frame 1679→0 jump measured like any other pair (no hitch)
- [ ] Loudness −14 LUFS; captions and hashtags pasted per platform
- [ ] CREDITS.md lists Poly Haven textures (CC0)
