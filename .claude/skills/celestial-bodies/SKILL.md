---
name: celestial-bodies
description: Build planets, moons, rings, stars (the Sun, red dwarfs, red supergiants), galaxies, particle plumes and real orbital geometry in Blender for space scenes and videos: correctly oriented textured planets with atmosphere rims, Saturn-style ring meshes, self-luminous stars with convection cells, prominences and flares, procedural galaxies at real inclinations, Io-style volcanic plumes, and real positions from NASA JPL Horizons. Use it whenever a shot features a planet, moon, star, galaxy or spacecraft trajectory, or when the user wants a scene "at the real position/time" (flybys, the Pale Blue Dot, conjunctions), even if they only name the object.
---

# Celestial bodies

Reusable builders live in `scripts/bodies.py`. Import them from your Blender script and call `set_scene(scene, cam)` first. Each builder encodes a lesson learned; the notes explain *why*, so you can adapt them.

## Scene kit v2 (`scripts/scene_kit.py`): start here
A higher-level API, verified with test renders (`scripts/demo_scene_kit.py` shows every feature):
- `new_scene()` and `render_setup(scene, kind='solid'|'glowing')`: 9:16 Eevee with the right colour mode per subject (AgX for lit solids, Standard for self-luminous ones), motion blur, raytracing, and a compositor chain of **bloom, subtle lens dispersion and vignette**.
- `saturn(sun_dir, tilt_deg)`: real proportions (rings 74.5–140.2 thousand km, oblateness 0.902) with **analytic mutual shadows** computed in the materials. The planet's shadow falls across the rings (verified top-down: it points away from the sun with the correct straight edges), and the rings shade the globe. They are noise-free and immune to stray shadow casters, so lamps run with shadows **off** (`add_sun_lamp`). This is the structural fix for the "probe shadow on the rings" bug.
- `planet(..., atmo_k, night_tex, rings)`: the atmosphere glows **on the day side only** and fades across the terminator; night-side **city lights** come from `night_tex`; the specular level is low (0.05) because gas giants aren't glossy.
- `earth(sun_dir)`: day map, blue day-side atmosphere, a **separate cloud shell**, and city lights along the terminator (Solar System Scope `8k_earth_{daymap,nightmap,clouds}.jpg` in `~/Documents/engineering-reels/assets/`, or set `SPACE_ASSETS`).
- `nebula(center, size, colors, density, emission, seed)`: a volumetric emission nebula with domain-warped noise **filaments** and three colour zones (render with `kind='glowing'`; `set_volume_range` must cover it). Defaults are tuned so the stars still shine through.
- Each planet and ring material exposes a `SunDir` node. Call `update_sun(obj, world_sun_dir)` per frame if the sun or the object rotation changes.
- Note: small bright specks on Saturn come from the source texture itself (tested with and without the shadow maths), not from the shader.

## Planets and moons (low-level builders in `bodies.py`)
`textured_sphere(name, tex_path, radius, loc, rim='#6fb6ff', rim_k=1.0)`
- **Orientation:** a UV sphere's poles are along Z. Keep them there (`rotation=(tilt, 0, spin)`). A 90° X rotation shows the pole and makes Jupiter's bands look radial.
- **Atmosphere rim:** emission × LayerWeight Fresnel. Use rim_k 0.5–1 for Earth, 0.3 for Jupiter/Saturn, 0 for airless bodies. Too high and Earth becomes a flat blue ball.
- **Light:** one SUN lamp. For "beauty", put the terminator (day/night line) in frame: a crescent or gibbous reads as 3D, full phase reads flat.
- Textures: Solar System Scope 8k maps (CC BY 4.0, credit them). Io has none, so use `io_material()` (procedural sulphur yellows and dark volcanic spots, with scale tuned for km units).

## Rings
`ring_mesh(r_in, r_out, ring_texture)` builds an annulus with **radial UVs** (u = 0 inner, 1 outer), matching `8k_saturn_ring_alpha.png` (8192×500, radius along x). Saturn: inner 74,500 km, outer 140,220 km. Parent the planet and the rings to one tilt empty. For a ring-plane dive, add instanced ice chunks near the crossing point, and turn their shadows off.

## Stars (self-luminous)
`star_surface(name, radius, loc, T, cell_scale, cell_contrast, strength, wobble=0, palette='cinematic')`
- **Why there are two palettes.** Physically correct blackbody colours for 2500–6000 K stars render as **pale cream or peach** on screen. Calibration with `check_still.py`: hero saturation was 0.16–0.51 in all 12 physical variants. Boosting saturation doesn't help either: bright emission clips red first, so the hue slides to **gold-yellow** (hue 41–50° for a "red" supergiant).
  - `palette='cinematic'` (default) uses an explicit non-clipping ramp per class (dark lane, then cell body, hot centre, peak): **red** below 4000 K, **sun** 4000–7500 K, **blue** above 7500 K. It is stylised, so say so in captions ("colours enhanced").
  - `palette='physical'` uses the true blackbody colour, for when accuracy matters more than punch.
- **Calibrated settings** (Standard view transform, black background, star filling about 60% of the frame):
  | Class | T | strength | Measured hero (sat / value / hue) |
  |---|---|---|---|
  | Red supergiant or dwarf | 3200 | 0.9 | 0.97 / 0.85 / 18° (red-orange) |
  | Sun, "filtered" look | 5800 | 0.9 | 0.93 / 0.91 / 28° (orange-gold) |
  | Hot blue star | 12000 | 0.9 | 0.58 / 0.92 / 219° (blue; naturally less saturated) |
  Use 0.6 for a moodier star, 1.3 for a blazing one. Above about 1.3, highlights start to clip.
  Re-calibrated at close range (camera 2.2 radii away) and at medium range (4 radii, star partly in frame): strength 0.9 to 1.2 gives hue 18–20°, saturation about 0.97 and brightness 0.82–0.93 in both cases. `limb` (default 0.75) controls limb darkening; 0.4 brightens close-ups slightly (+0.03) without changing the hue.
- **Convection:** Voronoi SMOOTH_F1, bright centres and dark lanes. `cell_scale` = **cells across the disc**: the Sun has about 90 (granulation), Betelgeuse about 7 (a few giant cells, as interferometry shows). The builder divides by the radius, because object units would make cells sub-pixel. `cell_contrast` 1.5–2.6.
- **Limb darkening** is built in: the emission falls towards the edge.
- **Always render self-luminous scenes with the Standard view transform**, then check: `check_still.py --glowing --hue 8-32 still.png` for a red star.
- `prominence(center, radius, height, angle, color, strength, thick)`: a bevelled Bézier arc with noisy emission and transparency. Add 1–3 per star, plus a small bright sphere as a flare. A corona is a larger sphere with emission ∝ (1 − Facing)^4. An atmosphere or dust envelope is a larger sphere with a Principled Volume (low density × noise^3, faint emission).

## Galaxies
`galaxy_points(...)` gives log-spiral arm stars (resample, don't clip, at the edge); `instanced_points(...)` renders them as points; `glow_disc(...)` adds the diffuse spiral glow, the bulge and **dust lanes** on the inner edge of the arms. Parent everything to an empty and set the **real inclination** (the angle between the disc normal and the line of sight; Andromeda ≈ 77°). Companions (M32, M110) are blobs with emission ∝ (1 − Facing)^5.

## Particles driven per frame
`handler_points(name, n, material, radius)` returns `(object, set_points)`. Call `set_points(P)` in a frame handler with numpy positions. Used for ballistic volcanic plumes (`p = vent + v·t − ½g t²`, looping launch phases), RCS puffs, dust streaks and ring chunks.

## Real geometry: `scripts/fetch_horizons.py`
It fetches heliocentric ecliptic vectors (AU) from JPL Horizons for any body (spacecraft ids are negative: Voyager 1 = −31). Use it to **compute** angles and distances for a shot instead of guessing (for example, the Sun–Earth separation seen from Voyager on 14 Feb 1990 = 1.39°). Fetch **hourly** samples around flybys; coarse sampling misses closest approach by days.

## Scale and units
Pick units per shot so that `clip_end / clip_start` stays at or below about 1e6 (km for moons, 10 km for Saturn, metres for spacecraft). Stylise sizes when needed (for example, a probe ×9 next to Titan), and record it in the project's fact sheet.
