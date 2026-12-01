# Saturn flyby: 5 s vertical Reel shot, preview stills

**Deliverables:** `still_start.png` (frame 12 of 150) and `still_end.png` (frame 138 of 150), 1080x1920, plus `saturn_flyby.py` (the full shot is keyframed at 30 fps; nothing beyond these two stills has been rendered).
The final stills are the iteration-3 renders. They were copied here unchanged, and the script reproduces them. The other iterations are kept in `iter1/`, `iter2/`, `iter3/` and `iter4_dim_ringshine/`. `contact_sheet.png` shows the pair side by side.

## The shot
A chase camera rides just behind a Voyager-class probe as it crosses the sunlit north face of the rings.
- **Start:** Saturn in gibbous phase (phase angle about 56°) fills most of the frame width. The rings cut diagonally across the 9:16 frame and the probe sits in the lower-left foreground with its dish catching the sun.
- **End:** we have passed Saturn and look back towards the sun. The planet becomes a crescent (phase about 119°), the planet's shadow lies across the rings, and the probe turns into a backlit silhouette.

The change from day side to night side is what moves the story along. The camera moves at constant velocity with a slight orbit, which is the "dolly forward + slight orbit" grammar for flybys, and the roll eases from −28° to −34°.

Run it with `blender -b --factory-startup -P saturn_flyby.py -- --still <frame> out.png`. For framing numbers without rendering, use `-- --plan`. For the full shot, use `-- --anim out/f_`.

## Truth layer
| Element | Status |
|---|---|
| Saturn texture, radius, oblateness 0.902, ring radii 74.5–140.2 thousand km, ring radial profile | Real (Solar System Scope 8k maps, CC BY 4.0) |
| Background stars: ~115k Hipparcos stars at their real positions and colours (B−V → blackbody), faint Milky Way | Real (ESA Hipparcos) |
| Saturn's pole direction among the stars (IAU RA 40.589°, Dec 83.537°): the sky is rotated so the real stars sit where they would around the real ring plane | Real |
| Sun in Saturn's orbital plane (the ecliptic), at a season with the sun 20° above the ring plane (the obliquity of 26.7° allows it) | Real geometry, season chosen |
| Planet shadow on the rings and ring shadow on the globe (analytic, computed in the materials) | Derived |
| Probe dish pointed at the Sun (Earth is within about 6° of the Sun as seen from Saturn) | Derived |
| Ringshine on the night side (a weak shadowless lamp at about 11% of the key, within the skill's ≤15% fill rule) | Real effect, strength stylised |
| Probe size and distance: a chase-cam foreground element, not to scale | **Stylised** |
| Flyby speed: about 340,000 km travelled in 5 s (time compressed) | **Stylised** |
| Exposure +1.0 EV, AgX Punchy, bloom, vignette and subtle dispersion | Grade |

Suggested on-screen and caption credit: "Stars: ESA Hipparcos · Saturn maps: Solar System Scope (CC BY 4.0) · Voyager model: NASA · speed compressed, probe scale stylised".

## Preflight (space-art-direction §0)
1. **Shadows:** the probe meshes have `visible_shadow = False`, and both lamps cast no shadows. Planet and ring shadows come from the scene-kit materials, so the probe cannot leave a shadow on the rings.
2. **Clip range:** 0.5 to 1e6 (units of 1000 km). The sky radius is 9e5.
3. **Orientation:** Saturn's poles lie along Z, the rings sit in its equatorial plane (both are parented to one system empty), and the cloud bands run parallel to the rings.
4. **Colour mode:** AgX Punchy, because the subjects are lit solids.
5. **Framing:** checked numerically with `--plan` (projected planet centre, diameter and outer ring points against the 9:16 FOV at a 26 mm lens) before every render. The sun stays outside the frame: it is at least 53° off-axis, and the half vertical FOV is 35°.

## Review log (4 render iterations, each rendering both stills; framing solved numerically first)
| Iter | Change | check_still start / end | Verdict |
|---|---|---|---|
| 1 | First pass: start 313 thousand km out, exposure 0 | fill 15.3% / 9.5%, hero value 0.39 / 0.24 | Too dark and too far away, with an empty upper half |
| 2 | Moved about 25% closer, exposure +0.8, lens shift to centre Saturn | 29.3% / 18.6%, value 0.58 / 0.33 | Start good. End crescent too thin, night side a black hole |
| 3 | End phase 130°→119°, ringshine fill, fixed probe attitude so the magnetometer boom clears the planet, exposure +1.0 | **29.4% / 30.3%**, value 0.61 / 0.40, 0% clipped white | **Chosen.** Crescent, ringshine bands and backlit probe all read |
| 4 | Ringshine cut to about 3% | 28.3% / 19.9% | Hardly any visible gain. The end frame falls back below 25% fill, so I rejected it |

Final measurements (`check_still.py`): both stills 1080x1920, 0.0% clipped white, about 65% crushed black, fill 29.4% / 30.3%, hero hue 33° / 24° (Saturn's warm cream), bright detail in the Reels UI bands 0.12 / 0.03 (clean). Render logs have no errors.

## What I checked by eye
- Saturn's bands run parallel to the rings in both stills, and the rings sit in the equatorial plane.
- The planet's shadow falls across the rings behind the planet (top right at the start, right of the crescent at the end), with straight edges pointing away from the sun. There are no stray blotches. The thin dark line with two small knobs crossing the rings near the probe is the probe's real 13 m magnetometer boom seen in silhouette, not a shadow.
- The hero sits between y ≈ 450 and 1450. The rings run corner to corner on a diagonal. The probe is in the lower-left third and clears the bottom UI band, apart from a thin antenna.

## Known issues to address before the full 150-frame render
- **Rings:** a faint fine grid or moiré shows in the rings at full resolution in the end still (ring texture sampling or Eevee blended transparency). It's invisible at phone size, but for the final I'd try 96 samples and check one frame zoomed in.
- **Star streaks:** the stars streak by about 10 px. This is genuine camera-rotation motion blur, which sells the motion. If you want pin-sharp stars, lower `motion_blur_shutter`.
- **Probe on screen:** the probe stays at a near-fixed spot on screen (chase cam) and only drifts slightly. A faster drift would make the parallax stronger.
- **Saturn texture:** the small bright specks on Saturn come from the source texture (per celestial-bodies), not from the shader.
- **Timing:** these stills took about 20–90 s each on the iGPU, depending on load. Expect roughly 1–3 hours for the 150 frames. Render with `--anim` and resume if it's interrupted.
