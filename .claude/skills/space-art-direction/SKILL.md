---
name: space-art-direction
description: Art direction for 3D space scenes and space videos (Reels/TikTok/Shorts, explainers, cinematics). Use this before building or judging any space visual (planets, stars, the Sun, galaxies, nebulae, black holes, spacecraft, a night sky, the Milky Way), in Blender, a shader or anything else, whenever the user wants it to look stunning, cinematic, realistic or "less boring", or says a render looks flat, washed out, fake or CG. Gives the composition, light, scale, colour and camera principles, the real-vs-stylised rules, and a catalogue of failure modes with fixes, learned from real productions. Pair it with real-sky, celestial-bodies, relativistic-raytracing and space-reel-pipeline.
---

# Space art direction

Space is the hardest subject to make beautiful in CG. There is no air (so no atmospheric perspective), no fill light, almost no colour, and scales that break every camera. Viewers have seen NASA and Hollywood imagery, so "plausible" reads as boring. This skill is the set of decisions that separates a stunning frame from a flat one. Read it before building a shot, and again when reviewing stills.

The house rule: **nothing AI-generated.** Every frame is rendered from real data (catalogues, ephemerides, scanned textures) or real physics (shaders, simulations). That constraint is a strength: real data gives you details no artist would invent (the true Pleiades, the 1.39° Sun–Earth angle in the Pale Blue Dot).

## 0. Preflight: check these before *every* still
The same five mistakes caused most bad renders in past productions, including when the skill was available. They're cheap to check and expensive to discover after a render:
1. **Shadows:** does a foreground object (probe, chunk, particle) cast a parallel-light shadow onto a planet or ring? If it's not intended, set `visible_shadow = False` on it (or disable shadows on the key light when shadows are computed in the materials).
2. **Clip range:** `clip_end / clip_start ≤ ~1e6`, with units chosen per shot.
3. **Orientation:** planet poles along Z; rings in the equatorial plane; galaxy inclination maths (`rotX = 90° − i` with the camera along +y).
4. **Colour mode:** AgX for lit solids; **Standard** for self-luminous heroes (stars, discs, nebulae).
5. **Framing:** compute each subject's angle against the half-FOV. In 9:16 the *horizontal* half-FOV is narrow (about 19° at 30 mm).

## 1. Start from a "truth layer" plan
Before modelling, label every element of the shot:
- **Real:** catalogue stars, ephemeris positions, scanned textures, NASA models, measured numbers.
- **Derived:** computed from real physics (lensing, Doppler colours, ballistic plumes, orbits).
- **Stylised:** exaggerated for readability (probe size next to a moon, glowing heliopause, ring-chunk size).

Stylised is fine; **unlabelled stylised is not**. Put the stylisations in the project's fact sheet, and use on-screen "simulated" labels where a viewer could mistake art for data (for example, a CMB map). This protects credibility in the comments, which is where space content lives or dies.

## 2. Composition for 9:16
- The vertical frame wants **one hero object** and a **vertical story**: a planet's limb low in frame with space above, a jet or plume rising, a tall rocket, a ring arc sweeping diagonally.
- Keep text-safe bands free: nothing important above y≈200 or below y≈1600 (of 1920). Put the hero between about y 450 and 1450.
- **Fill the frame edge to edge with something** (a planet limb cutting the corner, foreground rocks, a starfield with density). A small object in the centre of black reads as "empty".
- Diagonals beat horizontals: tilt ring planes, galaxy discs (Andromeda's real 77° inclination is gorgeous), orbital paths.
- Use **foreground silhouettes** for depth: a probe's boom, a moon's limb, a mountain ridge. In space, parallax and silhouettes replace atmospheric depth.

## 3. Light: darkness is the canvas
- Real space has **one hard key light** (the star) and black shadows. Keep that hardness; it's what makes it feel like space.
- Cheat gently: a **cool rim light** from behind to separate silhouettes, and a very low fill (≤15% of key) only when a hero object would otherwise be a black hole in the frame.
- **Backlight** sells dust, plumes, rings and atmospheres (forward scattering). Put the star behind the subject for the "wow" shot.
- Self-luminous objects (stars, discs, gas) should use **emission-only** materials, so the scene lights don't wash their hue.

## 4. Colour comes from physics
- Stars: use the **blackbody** temperature (Blender's Blackbody node, or a shader approximation). Red dwarf ≈ 2500–3000 K, Betelgeuse ≈ 3500 K, the Sun 5800 K (renders almost white; for a "filtered" orange look say so).
- Star catalogue colour: B−V → temperature with the Ballesteros formula, then blackbody.
- Relativistic colour shifts (Doppler, gravitational) are visible content: show them, and explain them in the voiceover.
- **Physical vs cinematic colour:** measured on real renders, true blackbody colours for 2500–6000 K stars come out pale cream or peach, and boosting saturation clips them towards gold-yellow. For punchy stars, use the calibrated **cinematic ramps** in `celestial-bodies` (and label them as enhanced). Keep physical colours when accuracy is the point.
- **Tone mapping trap:** AgX/Filmic desaturates bright emission towards white. For saturated self-luminous scenes (stars, nebulae, galaxies) switch to **Standard** with exposure about −0.3, or lower the emission so the colour sits in the mid-range. Keep AgX for lit solid objects (metal, rock, planets).

## 5. Scale is the story
- Show a **known-size anchor**: Earth at its true size next to the Sun (1/109), a probe against a moon (labelled stylised), a human figure under the Milky Way.
- Use **exponential** camera pull-backs between scales, never linear ones.
- Stars are points of light: shrink instanced stars as the camera approaches, and brighten them to compensate. Otherwise you see faceted balls.
- Real separations make great shots: Earth only 1.39° from the Sun as seen by Voyager, or Jupiter filling 19° of Io's sky. Compute them; don't guess.

## 6. Camera grammar (for Reels)
| Move | Emotion | Use for |
|---|---|---|
| Slow push-in | awe, mystery | hooks, hero reveals |
| Dolly forward plus a slight orbit | depth, travel | flybys, approaching planets |
| Crane up (low to high) | revelation | landscapes into sky, launch pads |
| Whip pan or fast orbit | energy, transition | cuts between scenes, separations |
| Speed ramp (slow, then fast) | impact | ignition, slingshots, impacts |
| Static locked-off | gravity, finality | endings, "the universe goes quiet" |
Shots of 1.5–4 s for action, 5–7 s for awe. Every shot should **change something** (scale, light, number, reveal) or it reads as boring.

## 7. The review loop (non-negotiable)
1. Render **one still per shot** at the most important moment, then make a **contact sheet** and look at it as a viewer would.
   Then **measure** it: `python scripts/check_still.py still.png [--glowing] [--hue 8-32]`. It reports burnt highlights, an empty frame, and the hero's saturation, brightness and hue. Numbers catch what tired eyes accept (a "brown" star, a 9%-filled frame); your eyes catch what numbers can't (composition, story). Use both.
2. Ask: is there a hero? Is the colour alive? Does it read at phone size? Does the light separate shapes? Is anything accidentally black or white?
3. Fix and repeat until every still earns its place. Only then start the long render.
4. After rendering, sample frames from the final file and grep the render log for real errors (separate harmless warnings from failures).
The `references/failure-modes.md` catalogue lists the specific bugs that make space renders look bad, with causes and fixes. Check it whenever a still looks wrong.

## 8. What "impressive" means to a viewer
In practice, the frames that land are: **a glowing limb or ring against black**; **one blazing colour** (a white-hot disc side, an orange supergiant, a blue Earth) against darkness; **something huge next to something small**; **motion with blur**; and **a real fact you can see**. If a still has none of these, redesign the shot rather than polishing it.

## 9. Craft checklists (also for ground and interior scenes)
Kept from github.com/arjun988/blender-skills (MIT); the rest of that pack was removed as too generic for reels.
- **Composition:** foreground / midground / background depth; avoid tangents (shapes just touching each other or the frame edge); headroom and lead room on purpose; level horizon unless the shot is motivated otherwise; the subject reads as a silhouette.
- **Look-dev loop:** change **one** variable per pass (material *or* light *or* camera), re-render, and keep a gap list; stop after 3–5 passes or when it reads. Check that values read in greyscale and that no area is an unintended pure black or pure white. Don't fix modelling problems with roughness maps.
- **Light:** motivate every source (a visible fixture or a logical one: sun, torch, doorway). Colour temperature: candle ~1800 K, tungsten 3200 K, daylight 5500 K, overcast 6500 K, moonlight 8000 K+ (blue). Warm interior against cool exterior is the classic contrast.
- **Compositing order:** fix exposure first, then the creative grade (colour balance rather than crushed curves), then glare (fog glow, sparingly), then a subtle vignette. Keep effects reversible in the node graph; use the mist pass for depth haze (see failure modes: keep the sky out of it).
- **Ground scenes with a sky:** for a vivid sky, prefer Blender's physical Nishita sky (`sun_rotation` = compass azimuth, verified) set to the real sun position over a hazy HDRI; use the HDRI only when its sky is itself vivid.

## Reference files
- `scripts/check_still.py`: objective still checks (size, clipping, empty frame, hero saturation, brightness and hue, safe zones).
- `references/failure-modes.md`: symptoms, causes and fixes (read when a render looks wrong).
- `references/real-data-sources.md`: catalogues, ephemerides, textures and models with licences, and how to credit them.
