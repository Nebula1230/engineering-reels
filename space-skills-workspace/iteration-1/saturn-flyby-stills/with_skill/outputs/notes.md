# Saturn flyby: preview stills

Shot: 5 s, 30 fps, 1080x1920. A chase camera follows a Voyager-class probe on a straight-line flyby past Saturn. The closest approach is about 200,000 km, 15° above the ring plane. The light changes across the shot: Saturn is gibbous with lit rings at the start and a backlit crescent at the end, with the night side cutting a silhouette out of the rings.

- `still_start.png`: t = 0.6 s (frame 19), 281,000 km, phase angle 43°.
- `still_end.png`: t = 4.4 s (frame 133), 281,000 km, phase angle 121.5°.
- `contact_sheet.png`: both stills side by side.
- `saturn_flyby.py`: the scene script. Run it with `blender -b --factory-startup -P saturn_flyby.py -- --out <dir> [--times 0.6,4.4]`. Composition values are command-line arguments.
- `iter/i1..i4`: the four review iterations and their render logs.

## What is real, derived or stylised
- **Real:**
  - Saturn texture and ring texture (Solar System Scope 8k, CC BY 4.0).
  - Saturn's pole (IAU RA 40.589°, Dec 83.537°).
  - Saturn's heliocentric position on 2017-05-24 (JPL Horizons), which sets the sun direction. The script recomputes the sun's elevation above the ring plane and gets **26.73°**, matching the known 26.7° at the 2017 northern solstice.
  - The 1-bar radii (60,268 / 54,364 km, oblate globe).
  - Ring texture span 74,500–140,220 km. The Cassini division falls at about 119,700 km in the texture, which checks out.
  - About 115k Hipparcos stars, rotated into the true Saturn frame (via the skill's `blender_sky.build_sky`).
  - NASA Voyager model.
- **Derived:**
  - Ring shadow on the globe and planet shadow on the rings, both computed analytically in the shaders (ray to the sun intersected with the ring plane and with the oblate globe).
  - The probe's dish points at the Sun, which is roughly Earth's direction from Saturn.
- **Stylised (label it in the caption or fact sheet):**
  - The probe is enormously oversized and placed near the camera as a foreground element.
  - The flyby is time-compressed: a real pass covers this angle in hours, not 5 s.
  - The probe gets a 10 % cool fill light, linked to the probe only.
  - Ring albedo is boosted ×3 over the sRGB texture.
  - The trajectory is invented. It is not a real Voyager or Cassini pass.

## What I checked (4 render iterations)
1. **i1:**
   - Bands parallel to the rings, poles on Z: OK.
   - Saturn too low in frame (pitch sign) and top half empty.
   - White arc in the inner rings: the translucent BSDF ignored the alpha.
   - Rings too dim.
   - Probe covering the globe, and a black blob against the night side at the end.
2. **i2:**
   - Alpha applied after the BSDF mix, ring gain ×3, Saturn centred in y 490–1290 (hero band), probe fill added with light linking.
   - Rings now read correctly: C ring, B ring, Cassini division, A ring, plus the planet's shadow on the rings.
3. **i3:** Moved closer (281k km); probe moved over the ring arc so it reads as a silhouette at the end.
4. **i4:** Split the key light so the probe self-shadows on its own sun. These are the delivered stills.

Also checked:
- Both PNGs are 1080x1920.
- The render log has no errors or tracebacks.
- Text-safe bands: the hero sits between y ≈ 490 and 1290. Only the probe's boom crosses the bottom band, as a foreground element.

## Known issue in these stills
A **small dark oval on the rings**: at about (100, 1270) in the start still and (570, 1105) in the end still. It is the oversized probe's shadow from the key sun; light linking only removed the probe as a *receiver*. The script now sets `use_shadow = False` on the bodies' key sun, because Saturn and the rings are shadowed analytically. This fix is **not re-rendered** because of the 4-iteration budget. Check it on the next run before any full render.

## Before the full 5 s render
- Render with the fixed script and confirm the dots are gone.
- Consider camera motion blur, a slight Saturn spin over the shot, and a compositor glare pass on the crescent.
